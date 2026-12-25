# Voice Desk frontend

A browser client for the existing FastAPI voice WebSocket at /ws. The UI sends mono 16 kHz PCM16 microphone audio and displays the backend's JSON transcript/answer events and WAV replies.

## Run locally

From the project root, start the backend in one terminal:

```powershell
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

Open a second terminal at the project root and start the frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and select Start listening. Allow microphone access when the browser asks. The backend uses a local faster-whisper model; its weights download on first use.

## Configure the voice server

The local default is ws://localhost:8000/ws. For another server, copy .env.example to .env.local and set VITE_WS_URL. Public HTTPS sites need a secure wss:// address. You can also change the address from the Connection control in the app; that value is saved in this browser.

The frontend keeps the existing backend WebSocket protocol. The backend runs
speech recognition locally with `faster-whisper`; see the project-level README
for model size and language settings.

