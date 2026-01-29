import threading
import queue
import time
import numpy as np
import whisper


class StreamingASR:
    """
    Streaming Whisper with VAD + silence detection.
    """

    def __init__(self, model_name="base"):

        print("🧠 Loading Whisper model:", model_name)

        self.model = whisper.load_model(model_name)

        self.audio_q = queue.Queue()
        self.running = False

        self.worker_thread = None

        self.buffer = bytearray()

        self.on_partial = None
        self.on_final = None

        # --- VAD / timing
        self.last_voice_time = time.time()
        self.in_speech = False

        self.cooldown_until = 0

    # ----------------------------------

    def start(self, on_partial, on_final):

        self.on_partial = on_partial
        self.on_final = on_final

        self.running = True

        self.worker_thread = threading.Thread(
            target=self._worker,
            daemon=True,
        )
        self.worker_thread.start()

    # ----------------------------------

    def stop(self):

        self.running = False

        if self.worker_thread:
            self.worker_thread.join(timeout=1)

    # ----------------------------------

    def feed_audio(self, pcm_bytes: bytes):

        if not self.running:
            return

        self.audio_q.put(pcm_bytes)

    # ----------------------------------

    def _worker(self):

        SAMPLE_RATE = 16000

        MIN_TRANSCRIBE_SEC = 1.2
        SILENCE_TIMEOUT = 0.9

        MIN_BYTES = int(SAMPLE_RATE * 2 * MIN_TRANSCRIBE_SEC)

        RMS_THRESHOLD = 0.01

        last_partial = ""

        while self.running:

            try:
                data = self.audio_q.get(timeout=0.2)
            except queue.Empty:
                continue

            # cooldown after final
            if time.time() < self.cooldown_until:
                continue

            self.buffer.extend(data)

            pcm = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0

            rms = np.sqrt(np.mean(pcm ** 2))
            print(f"🎚 RMS: {rms:.6f}")

            now = time.time()

            if rms > RMS_THRESHOLD:
                self.last_voice_time = now
                self.in_speech = True

            # not enough yet
            if len(self.buffer) < MIN_BYTES:
                continue

            # transcribe chunk
            full_pcm = (
                np.frombuffer(self.buffer, dtype=np.int16)
                .astype(np.float32)
                / 32768.0
            )

            try:

                result = self.model.transcribe(
                    full_pcm,
                    fp16=False,
                    language="en",
                )

                text = result["text"].strip()

                if not text:
                    continue

                # -------- PARTIAL
                if text != last_partial:
                    last_partial = text
                    self.on_partial(text)

                # -------- FINAL if silence
                if self.in_speech and (now - self.last_voice_time) > SILENCE_TIMEOUT:

                    print("🛑 Speech ended")

                    self.on_final(text)

                    self.buffer.clear()
                    last_partial = ""

                    self.in_speech = False

                    # 1 sec cooldown
                    self.cooldown_until = time.time() + 1.0

            except Exception as e:
                print("ASR error:", e)
                self.buffer.clear()