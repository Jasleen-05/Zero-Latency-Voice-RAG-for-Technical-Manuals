import asyncio
import websockets
import sounddevice as sd
import numpy as np
import json
import soundfile as sf
import io
import time

WS_URL = "ws://localhost:8000/ws"

mic_enabled = True
last_play_time = 0


# ----------------------------------------

async def play_wav_bytes(wav_bytes):
    global mic_enabled, last_play_time

    mic_enabled = False

    data, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")

    print("🔊 Playing audio...")

    sd.play(data, sr)
    sd.wait()

    # wait extra 0.5s so echo fades
    await asyncio.sleep(0.5)

    mic_enabled = True
    last_play_time = time.time()


# ----------------------------------------

async def mic_stream(ws):

    global mic_enabled

    print("🎤 Speak now...")

    loop = asyncio.get_running_loop()

    def callback(indata, frames, time_info, status):

        if not mic_enabled:
            return

        pcm16 = (indata[:, 0] * 32767).astype(np.int16)

        asyncio.run_coroutine_threadsafe(
            ws.send(pcm16.tobytes()),
            loop,
        )

    with sd.InputStream(
        samplerate=16000,
        channels=1,
        blocksize=4096,
        callback=callback,
    ):
        await asyncio.Future()


# ----------------------------------------

async def listen():

    async with websockets.connect(
        WS_URL,
        max_size=50_000_000,
    ) as ws:

        mic_task = asyncio.create_task(mic_stream(ws))

        while True:

            try:
                msg = await ws.recv()

                if isinstance(msg, bytes):
                    await play_wav_bytes(msg)
                    continue

                data = json.loads(msg)

                print("TEXT:", data)

            except Exception as e:
                print("⚠ WS closed:", e)

# ----------------------------------------

if __name__ == "__main__":
    asyncio.run(listen())