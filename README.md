# 🎙️ Zero-Latency Voice RAG System

A real-time Voice AI assistant that answers technical questions from large manuals using:

* Streaming ASR (Whisper)
* Parallel / speculative RAG execution
* Hybrid retrieval (Vector + BM25)
* Cross-encoder reranking
* Spoken-English post-processing
* Streaming Piper TTS

Designed to achieve **sub-second Time-to-First-Audio (TTFB)** for complex multi-document queries.

---

## 🚀 Features

### ✅ Streaming Speech-to-Text

* Live microphone capture
* Partial + final transcripts
* Silence-based utterance detection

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

### 🔊 Streaming TTS

* Piper neural speech synthesis
* Audio streamed back over WebSocket
* Filler responses while heavy reranking runs

---

## 📁 Project Structure

```
voice_rag_zero_latency/
│
├── backend/
│   ├── main.py              # WebSocket server + orchestration
│   ├── asr.py               # Streaming Whisper ASR
│   ├── rag.py               # Hybrid retrieval + reranking
│   ├── rewrite.py           # Query rewriting
│   ├── speculative.py       # Parallel speculative RAG
│   ├── spokenizer.py        # Voice-friendly post-processing
│   ├── tts.py               # Piper wrapper
│   ├── test_ws.py           # CLI mic client (no frontend)
│   └── tmp_audio/
│
├── ingestion/
│   ├── extract_text.py
│   ├── chunk_docs.py
│   └── embed_store.py
│
├── data/
│   └── manuals/
│       ├── chunks.txt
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

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
```

### 2️⃣ Install Dependencies

```bash
pip install -r requirements.txt
```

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

```bash
cd backend
uvicorn main:app
```

Server runs at:

```
ws://localhost:8000/ws
```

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
✔ Streaming ASR + TTS
✔ WebSocket audio pipeline

---

## 🧠 Future Work

* Web frontend UI
* Audio chunk streaming TTS
* Multi-turn memory store
* GPU acceleration
* Model swapping (Groq / Baseten)

---

## 👩‍💻 Author

Built by **Jasleen** as part of a technical evaluation task.

---