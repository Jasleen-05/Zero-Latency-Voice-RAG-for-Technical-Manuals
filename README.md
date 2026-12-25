# 🎙️ Zero-Latency Voice RAG System

A real-time Voice AI assistant that answers technical questions from large manuals using:

* Local speech recognition with faster-whisper
* Parallel / speculative RAG execution
* Hybrid retrieval (Vector + BM25)
* Cross-encoder reranking
* Spoken-English post-processing
* Piper text-to-speech

Designed to achieve **sub-second Time-to-First-Audio (TTFB)** for complex multi-document queries.

---

## 🚀 Features

### ✅ Local Speech-to-Text

* Live microphone capture
* Partial and final transcripts
* Silence-based utterance detection
* Local multilingual Whisper `small` model, CPU int8 by default
* Cisco networking terms supplied as an initial transcription prompt

### ⚡ Speculative Parallel RAG

* Starts retrieval as soon as partial ASR appears
* Cancels / finalizes when query stabilizes
* Reduces perceived latency

### 🔍 Hybrid Search + Reranking

* Dense vector embeddings (Sentence Transformers)
* Sparse BM25 search
* Cross-encoder reranker for precision

### 🧠 Query Rewriting

* Uses conversation history
* Resolves follow-ups like:

  > “What about the second one?”

### 🗣 Voice-Optimized Output

* Converts dense technical text into spoken English
* Shorter sentences
* Simpler wording

### 🔊 Speech Output

* Piper neural speech synthesis
* WAV audio returned over the WebSocket
* A short filler response while retrieval finishes

---

## 📁 Project Structure

```
voice_rag_zero_latency/
│
├── frontend/
│   ├── src/                  # React voice assistant interface
│   ├── public/fonts/         # Self-hosted Source Sans 3 fonts
│   └── README.md             # Frontend setup
│
├── backend/
│   ├── main.py              # WebSocket server + orchestration
│   ├── asr.py               # Local faster-whisper ASR
│   ├── rag.py               # Hybrid retrieval + reranking
│   ├── rewrite.py           # Query rewriting
│   ├── speculative.py       # Parallel speculative RAG
│   ├── spokenizer.py        # Voice-friendly post-processing
│   ├── tts.py               # Piper wrapper
│   ├── test_ws.py           # CLI mic client (no frontend)
│
├── ingestion/
│   ├── extract_text.py
│   ├── chunk_docs.py
│   └── embed_store.py
│
├── data/
│   └── manuals/
│       ├── chunks.txt
│       ├── full_text.txt
│       └── router_manual.pdf
│
├── indexes/
│   └── qdrant/
│
├── models/
│   └── tts/
│
├── piper/
│   └── piper.exe
│
├── requirements.txt
└── README.md
```

---

## 🛠 Installation

### 1️⃣ Create Environment

```powershell
python -m venv venv
# PowerShell:
.\venv\Scripts\Activate.ps1
# Command Prompt:
.\venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The speech model runs locally. Its weights download the first time the backend
loads it; the RAG embedding and reranking models may also download on first use.
This setup does not require Google Cloud billing.

---

## 🖥️ Configure local speech recognition

The backend uses `faster-whisper` with the multilingual `small` model by
default. It runs on your computer and uses an initial prompt with Cisco
networking terms from the included manual. There is no per-minute cloud fee.
The model weights download the first time the backend starts, so that first
startup needs an internet connection.

You can change the defaults in the same PowerShell window where the backend is
started:

```powershell
$env:WHISPER_MODEL_SIZE = "small"
$env:WHISPER_DEVICE = "cpu"
$env:WHISPER_COMPUTE_TYPE = "int8"
$env:WHISPER_LANGUAGE = "en"
```

Use `base` if the laptop struggles with `small`; use `medium` if you have enough
memory and want to try a larger, potentially more accurate model. Set
`WHISPER_LANGUAGE` to the spoken language code, or leave it empty for automatic
language detection.

## 🔊 Text-to-Speech Setup

The backend uses the cross-platform Python package `piper-tts` to synthesize
speech from the included voice model in `models/tts/`. Keep the
`en_US-lessac-medium.onnx` model and its matching `.onnx.json` configuration
file together. The application no longer launches the Windows-only
`piper/piper.exe`, so this TTS path can run on Linux hosting as well as
Windows.

---

## 📚 Build the Knowledge Base

Put your manual PDF in:

```
data/manuals/
```

Run ingestion:

```bash
cd ingestion
python extract_text.py
python chunk_docs.py
python embed_store.py
```

This creates:

* text chunks
* embeddings
* Qdrant index

---

## ▶️ Run Backend

```powershell
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

Server runs at:

```
ws://localhost:8000/ws
```

## 🖥️ Run the Frontend

Open a second terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The frontend connects to
the backend at `ws://localhost:8000/ws` by default. Keep both terminals open.

---

## 🎤 Test Without Frontend (CLI Voice Client)

Open another terminal:

```bash
cd backend
python test_ws.py
```

Speak into your mic — you should see:

* partial ASR
* filler response
* spoken final answer
* audio playback

---

## ⏱ What “Zero-Latency” Means Here

The system reduces perceived delay by:

* Starting retrieval during partial ASR
* Playing filler TTS immediately
* Finishing reranking while audio plays
* Speaking final answer right after

---

## 📊 Evaluation Goals

* TTFB under **800ms**
* Accurate retrieval from 1000+ page manuals
* Smooth voice interaction
* Spoken-friendly answers

---

## 🧪 Expected Console Output

```
ASR partial: How do I reset...
FINAL: How do I reset a Cisco router?
TTFB: 0.14

Running Piper TTS...
WAV size: 1440200
```

Client:

```
TEXT: {'type': 'partial', 'text': 'How do I reset...'}
TEXT: {'type': 'final', 'text': 'Let me check the manual.'}
Playing audio...
TEXT: {'type': 'answer', 'text': 'Power cycle the router...'}
```

---

## 📌 Technical Tasks Implemented

✔ Parallel speculative RAG   
✔ Hybrid retrieval + reranking   
✔ Query rewriting with history   
✔ Spoken-English transformation   
✔ Local faster-whisper ASR + Piper TTS   
✔ WebSocket audio pipeline   

---

## 👩‍💻 Author

Built by **Jasleen** as part of a technical evaluation task.

---

## ☁️ Deploy on Oracle Cloud Always Free

The repository includes a Docker Compose deployment for an Ubuntu ARM64 Oracle Cloud VM, with the frontend, API, and WebSocket route behind a temporary Cloudflare HTTPS tunnel.

Follow the complete step-by-step instructions in [deploy/ORACLE.md](deploy/ORACLE.md). The guide uses Oracle's Always Free A1 allowance and Cloudflare Quick Tunnel; the tunnel URL can change after a restart, and Oracle may reclaim idle Always Free VMs.
