import asyncio
import json
import time
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from asr import StreamingASR
from rewrite import rewrite_query
from speculative import SpeculativeRAG
from spokenizer import spokenize
from tts import TTS

# -------------------------------------------------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
# -------------------------------------------------
# PIPER
# -------------------------------------------------

VOICE_PATH = BASE_DIR / "models" / "tts" / "en_US-lessac-medium.onnx"
VOICE_CONFIG_PATH = Path(str(VOICE_PATH) + ".json")
tts_engine = TTS(str(VOICE_PATH), str(VOICE_CONFIG_PATH))

# -------------------------------------------------

tts_lock = asyncio.Lock()
tts_active = False

# -------------------------------------------------
# TTS
# -------------------------------------------------

async def run_tts(text: str) -> bytes:
    """Synthesize a WAV response with Piper without blocking the event loop."""

    global tts_active

    async with tts_lock:
        tts_active = True
        try:
            return await asyncio.to_thread(tts_engine.synthesize, text)
        finally:
            tts_active = False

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

