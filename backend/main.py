import asyncio
import json
import time
import subprocess
import uuid
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from asr import StreamingASR
from rewrite import rewrite_query
from speculative import SpeculativeRAG
from spokenizer import spokenize

# -------------------------------------------------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
TMP_DIR = BASE_DIR / "backend" / "tmp_audio"
TMP_DIR.mkdir(exist_ok=True)

# -------------------------------------------------
# PIPER
# -------------------------------------------------

PIPER_EXE = BASE_DIR / "piper" / "piper.exe"
VOICE_PATH = BASE_DIR / "models" / "tts" / "en_US-lessac-medium.onnx"

# -------------------------------------------------

tts_lock = asyncio.Lock()
tts_active = False

# -------------------------------------------------
# TTS
# -------------------------------------------------

async def run_tts(text: str) -> bytes:

    global tts_active

    async with tts_lock:

        tts_active = True

        uid = uuid.uuid4().hex
        wav_file = TMP_DIR / f"{uid}.wav"

        cmd = [
            str(PIPER_EXE),
            "--model",
            str(VOICE_PATH),
            "--output_file",
            str(wav_file),
        ]

        result = subprocess.run(
            cmd,
            input=text.encode(),
            capture_output=True,
            timeout=15,
        )

        if result.stderr:
            print(result.stderr.decode(errors="ignore"))

        data = wav_file.read_bytes()
        wav_file.unlink(missing_ok=True)

        tts_active = False

        return data


# -------------------------------------------------
# WEBSOCKET
# -------------------------------------------------

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):

    global tts_active

    await ws.accept()
    print("🎙 WebSocket connected")

    loop = asyncio.get_running_loop()

    try:
        asr = StreamingASR()
    except Exception as exc:
        await ws.send_text(
            json.dumps({"type": "error", "message": str(exc)})
        )
        await ws.close(code=1011)
        return

    speculative = SpeculativeRAG()

    history: list[str] = []

    # ---------------------------------------------
    # ASR CALLBACKS
    # ---------------------------------------------

    def on_partial(text: str):

        if tts_active:
            return

        asyncio.run_coroutine_threadsafe(
            ws.send_text(json.dumps({"type": "partial", "text": text})),
            loop,
        )

        asyncio.run_coroutine_threadsafe(
            speculative.start(text),
            loop,
        )

    def on_error(message: str):
        asyncio.run_coroutine_threadsafe(
            ws.send_text(json.dumps({"type": "error", "message": message})),
            loop,
        )

    # ---------------------------------------------

    def on_final(text: str):

        async def handle():

            nonlocal history
            global tts_active

            print("FINAL:", text)

            rewritten = await rewrite_query(history, text)

            # ---------------- FILLER ----------------
            filler = "Let me check the manual."

            await ws.send_text(
                json.dumps({"type": "final", "text": filler})
            )

            wav = await run_tts(filler)
            await ws.send_bytes(wav)

            # ---------------- REAL ANSWER ----------------

            t0 = time.time()

            docs = await speculative.finalize(rewritten)

            spoken = spokenize(docs[0]) if docs else "I couldn't find that."

            history.append(text)

            print("TTFB:", round(time.time() - t0, 3))

            await ws.send_text(
                json.dumps({"type": "answer", "text": spoken})
            )

            wav = await run_tts(spoken)
            await ws.send_bytes(wav)

        asyncio.run_coroutine_threadsafe(handle(), loop)

    # ---------------------------------------------

    asr.start(on_partial, on_final, on_error)

    # ---------------------------------------------

    try:

        while True:

            msg = await ws.receive()

            if msg["type"] == "websocket.receive" and msg.get("bytes"):
                if not tts_active:
                    asr.feed_audio(msg["bytes"])

    except WebSocketDisconnect:
        print("⚠ Client disconnected")

    finally:
        asr.stop()
        print("❌ WebSocket closed")

