"""Local, streaming-style ASR adapter for the Voice RAG WebSocket."""

from collections import deque
import os
import queue
import threading
import time
from typing import Callable, Optional

import numpy as np


_MODEL_CACHE: dict[tuple[str, str, str], object] = {}
_MODEL_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()


class StreamingASR:
    """Transcribe 16 kHz mono PCM locally with faster-whisper."""

    SAMPLE_RATE = 16000
    RMS_THRESHOLD = 0.008
    SILENCE_TIMEOUT = 0.8
    MIN_TRANSCRIBE_SEC = 1.0
    PARTIAL_INTERVAL = 1.0
    PRE_ROLL_CHUNKS = 4
    MAX_QUEUED_CHUNKS = 256

    DEFAULT_PROMPT = (
        "Cisco networking manual terminology: Cisco IOS, privileged EXEC mode, "
        "global configuration mode, running configuration, startup configuration, "
        "default gateway, subnet mask, IPv4, IPv6, DHCPv6, SLAAC, VLAN, Ethernet, "
        "MAC address, ARP, DNS, DHCP, NAT, GigabitEthernet, routing table, "
        "Packet Tracer, and troubleshooting. Transcribe the spoken question "
        "verbatim; preserve technical terms, numbers, and command names."
    )

    def __init__(self):
        self.model_size = os.getenv("WHISPER_MODEL_SIZE", "small").strip()
        self.device = os.getenv("WHISPER_DEVICE", "cpu").strip()
        self.compute_type = os.getenv("WHISPER_COMPUTE_TYPE", "int8").strip()
        self.language = os.getenv("WHISPER_LANGUAGE", "en").strip() or None
        self.initial_prompt = os.getenv(
            "WHISPER_INITIAL_PROMPT", self.DEFAULT_PROMPT
        ).strip()

        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "The local speech model is not installed. Run `pip install "
                "faster-whisper` in the project virtual environment."
            ) from exc

        cache_key = (self.model_size, self.device, self.compute_type)
        with _MODEL_LOCK:
            model = _MODEL_CACHE.get(cache_key)
            if model is None:
                print(
                    "Loading local faster-whisper model:",
                    self.model_size,
                    self.device,
                    self.compute_type,
                )
                try:
                    model = WhisperModel(
                        self.model_size,
                        device=self.device,
                        compute_type=self.compute_type,
                    )
                except Exception as exc:
                    raise RuntimeError(
                        f"Could not load the local Whisper '{self.model_size}' model. "
                        "The model downloads the first time it is used; check your "
                        "internet connection or set WHISPER_MODEL_SIZE to 'base'."
                    ) from exc
                _MODEL_CACHE[cache_key] = model

        self.model = model
        self.audio_q: queue.Queue[Optional[bytes]] = queue.Queue(
            maxsize=self.MAX_QUEUED_CHUNKS
        )
        self.running = False
        self.worker_thread: Optional[threading.Thread] = None
        self.on_partial: Optional[Callable[[str], None]] = None
        self.on_final: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None

    def start(
        self,
        on_partial: Callable[[str], None],
        on_final: Callable[[str], None],
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.on_partial = on_partial
        self.on_final = on_final
        self.on_error = on_error
        self.running = True
        self.worker_thread = threading.Thread(
            target=self._worker,
            name="local-whisper-audio-router",
            daemon=True,
        )
        self.worker_thread.start()

    def stop(self) -> None:
        self.running = False
        try:
            self.audio_q.put_nowait(None)
        except queue.Full:
            pass
        if self.worker_thread:
            self.worker_thread.join(timeout=2)

    def feed_audio(self, pcm_bytes: bytes) -> None:
        if not self.running or not pcm_bytes:
            return
        try:
            self.audio_q.put_nowait(pcm_bytes)
        except queue.Full:
            # Prefer the newest microphone audio instead of accumulating a
            # long delay if transcription briefly falls behind.
            try:
                self.audio_q.get_nowait()
            except queue.Empty:
                pass
            try:
                self.audio_q.put_nowait(pcm_bytes)
            except queue.Full:
                pass

    def _worker(self) -> None:
        pre_roll: deque[bytes] = deque(maxlen=self.PRE_ROLL_CHUNKS)
        audio_buffer = bytearray()
        in_speech = False
        last_voice_time = 0.0
        last_transcribe_time = 0.0
        last_partial = ""

        while self.running:
            try:
                data = self.audio_q.get(timeout=0.1)
            except queue.Empty:
                data = None

            now = time.monotonic()
            rms = 0.0
            if data:
                if len(data) < 2:
                    continue
                samples = np.frombuffer(data, dtype=np.int16).astype(np.float32)
                rms = float(np.sqrt(np.mean((samples / 32768.0) ** 2)))

                if not in_speech:
                    pre_roll.append(data)
                    if rms <= self.RMS_THRESHOLD:
                        continue
                    audio_buffer.extend(b"".join(pre_roll))
                    pre_roll.clear()
                    in_speech = True
                    last_voice_time = now
                    last_transcribe_time = 0.0
                    last_partial = ""
                else:
                    audio_buffer.extend(data)
                    if rms > self.RMS_THRESHOLD:
                        last_voice_time = now

            if not in_speech:
                continue

            audio_seconds = len(audio_buffer) / (self.SAMPLE_RATE * 2)
            silence_elapsed = now - last_voice_time

            if silence_elapsed >= self.SILENCE_TIMEOUT:
                final_text = self._transcribe(audio_buffer, beam_size=5)
                if final_text:
                    if final_text != last_partial and self.on_partial:
                        self.on_partial(final_text)
                    if self.on_final:
                        self.on_final(final_text)
                audio_buffer.clear()
                in_speech = False
                last_partial = ""
                pre_roll.clear()
                continue

            if (
                audio_seconds >= self.MIN_TRANSCRIBE_SEC
                and now - last_transcribe_time >= self.PARTIAL_INTERVAL
            ):
                partial_text = self._transcribe(audio_buffer, beam_size=1)
                last_transcribe_time = time.monotonic()
                if partial_text and partial_text != last_partial:
                    last_partial = partial_text
                    if self.on_partial:
                        self.on_partial(partial_text)

    def _transcribe(self, pcm_bytes: bytearray, beam_size: int) -> str:
        audio = np.frombuffer(bytes(pcm_bytes), dtype=np.int16).astype(np.float32)
        audio /= 32768.0
        try:
            with _INFERENCE_LOCK:
                segments, _info = self.model.transcribe(
                    audio,
                    language=self.language,
                    beam_size=beam_size,
                    condition_on_previous_text=False,
                    initial_prompt=self.initial_prompt or None,
                    vad_filter=True,
                )
                return " ".join(
                    segment.text.strip() for segment in segments if segment.text.strip()
                ).strip()
        except Exception as exc:
            self._report_error(f"Local Whisper transcription failed: {exc}")
            return ""

    def _report_error(self, message: str) -> None:
        print("ASR error:", message)
        if self.on_error:
            try:
                self.on_error(message)
            except Exception as exc:
                print("ASR error callback failed:", exc)

