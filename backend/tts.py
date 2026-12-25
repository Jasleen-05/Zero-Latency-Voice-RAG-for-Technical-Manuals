"""Cross-platform local Piper text-to-speech wrapper."""

from io import BytesIO
from threading import Lock
from typing import Optional
import wave

from piper_tts import PiperVoice


class TTS:
    """Load one Piper voice and return synthesized speech as WAV bytes."""

    def __init__(self, model_path: str, config_path: Optional[str] = None):
        self.model_path = model_path
        self.config_path = config_path
        self.voice: Optional[PiperVoice] = None
        self._lock = Lock()

    def synthesize(self, text: str) -> bytes:
        with self._lock:
            if self.voice is None:
                self.voice = PiperVoice.load(
                    self.model_path,
                    config_path=self.config_path,
                )

            wav_io = BytesIO()
            with wave.open(wav_io, "wb") as wav_file:
                self.voice.synthesize_wav(text, wav_file)

            return wav_io.getvalue()
