import io
import numpy as np
import soundfile as sf

from piper.voice import PiperVoice


class TTS:
    def __init__(self, model_path: str, config_path: str):

        self.voice = PiperVoice.load(
            model_path,
            config_path=config_path,
        )

    def synthesize(self, text: str) -> bytes:

        wav_io = io.BytesIO()

        audio = self.voice.synthesize(text)

        sf.write(
            wav_io,
            audio,
            samplerate=22050,
            format="WAV",
        )

        return wav_io.getvalue()