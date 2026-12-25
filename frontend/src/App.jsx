import { useCallback, useEffect, useRef, useState } from "react";

const LOCAL_HOSTS = ["localhost", "127.0.0.1"];
const FALLBACK_ENDPOINT = LOCAL_HOSTS.includes(window.location.hostname)
  ? "ws://" + window.location.hostname + ":8000/ws"
  : (window.location.protocol === "https:" ? "wss://" : "ws://") + window.location.host + "/ws";
const INITIAL_ENDPOINT = import.meta.env.VITE_WS_URL || localStorage.getItem("voice-rag-ws-url") || FALLBACK_ENDPOINT;

function Icon({ name, size = 20, className = "" }) {
  const props = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    className,
    "aria-hidden": true,
    focusable: "false",
  };

  if (name === "mic") {
    return <svg {...props}><rect x="9" y="3" width="6" height="12" rx="3" /><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3m-4 0h8" /></svg>;
  }
  if (name === "stop") {
    return <svg {...props}><rect x="6" y="6" width="12" height="12" rx="2" /></svg>;
  }
  if (name === "settings") {
    return <svg {...props}><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.1.9-1.1 1.9-1.4-.5a7.8 7.8 0 0 1-1.6.9l-.3 1.5h-2.2l-.3-1.5a7.8 7.8 0 0 1-1.6-.9l-1.4.5-1.1-1.9 1.1-.9a7.7 7.7 0 0 1 0-1.8l-1.1-.9 1.1-1.9 1.4.5a7.8 7.8 0 0 1 1.6-.9l.3-1.5h2.2l.3 1.5a7.8 7.8 0 0 1 1.6.9l1.4-.5 1.1 1.9-1.1.9a7.7 7.7 0 0 1-.1 1.7Z" /></svg>;
  }
  if (name === "book") {
    return <svg {...props}><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z" /><path d="M4 5.5v16M8 7h8m-8 4h8" /></svg>;
  }
  if (name === "speaker") {
    return <svg {...props}><path d="M4 10v4h4l5 4V6l-5 4H4Z" /><path d="M16 9a4 4 0 0 1 0 6m2.5-8.5a7.5 7.5 0 0 1 0 11" /></svg>;
  }
  if (name === "arrow") {
    return <svg {...props}><path d="M4 12h15m-6-6 6 6-6 6" /></svg>;
  }
  if (name === "check") {
    return <svg {...props}><path d="m5 12 4 4L19 6" /></svg>;
  }
  if (name === "close") {
    return <svg {...props}><path d="m6 6 12 12M18 6 6 18" /></svg>;
  }
  if (name === "signal") {
    return <svg {...props}><path d="M4 17.5a11.5 11.5 0 0 1 16 0M7.5 14a6.5 6.5 0 0 1 9 0M11 10.5a1.5 1.5 0 0 1 2 0" /><circle cx="12" cy="20" r="1" fill="currentColor" stroke="none" /></svg>;
  }
  return null;
}

function getStatusCopy(status) {
  if (status === "connecting") return "Connecting";
  if (status === "listening") return "Listening";
  if (status === "searching") return "Checking the manual";
  if (status === "answering") return "Answer ready";
  if (status === "error") return "Needs attention";
  return "Ready";
}

function getActiveStep(status) {
  if (status === "listening") return 0;
  if (status === "searching") return 1;
  if (status === "answering") return 2;
  return -1;
}

function AudioMeter({ level, active }) {
  const bars = Array.from({ length: 21 }, (_, index) => index);
  return (
    <div className={"audio-meter" + (active ? " audio-meter--active" : "")} aria-hidden="true">
      {bars.map((bar) => {
        const position = Math.abs(bar - 10);
        const gain = Math.max(0.08, 1 - position * 0.075);
        const scale = active ? Math.min(1, Math.max(0.12, level * 18 * gain)) : 0.1;
        return <span key={bar} style={{ transform: "scaleY(" + scale + ")" }} />;
      })}
    </div>
  );
}

function App() {
  const [endpoint, setEndpoint] = useState(INITIAL_ENDPOINT);
  const [endpointDraft, setEndpointDraft] = useState(INITIAL_ENDPOINT);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [sessionState, setSessionState] = useState("idle");
  const [errorMessage, setErrorMessage] = useState("");
  const [audioError, setAudioError] = useState("");
  const [liveTranscript, setLiveTranscript] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [answerAudioUrl, setAnswerAudioUrl] = useState("");
  const [level, setLevel] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  const socketRef = useRef(null);
  const contextRef = useRef(null);
  const streamRef = useRef(null);
  const sourceRef = useRef(null);
  const workletRef = useRef(null);
  const gainRef = useRef(null);
  const currentQuestionRef = useRef("");
  const phaseRef = useRef("idle");
  const microphoneSuppressedRef = useRef(false);
  const stoppingRef = useRef(false);
  const queueRef = useRef([]);
  const currentAudioRef = useRef(null);
  const currentAudioIsAnswerRef = useRef(false);
  const isPlayingRef = useRef(false);
  const latestAudioUrlRef = useRef("");
  const answerTimeoutRef = useRef(null);
  const playNextRef = useRef(() => {});

  const cleanupCapture = useCallback(() => {
    if (workletRef.current) {
      workletRef.current.port.onmessage = null;
      try { workletRef.current.disconnect(); } catch {}
      workletRef.current = null;
    }
    if (sourceRef.current) {
      try { sourceRef.current.disconnect(); } catch {}
      sourceRef.current = null;
    }
    if (gainRef.current) {
      try { gainRef.current.disconnect(); } catch {}
      gainRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (contextRef.current) {
      const context = contextRef.current;
      contextRef.current = null;
      context.close().catch(() => {});
    }
  }, []);

  const finishAudioItem = useCallback((item) => {
    if (item.revoke) URL.revokeObjectURL(item.url);
    isPlayingRef.current = false;
    currentAudioRef.current = null;
    currentAudioIsAnswerRef.current = false;
    setIsPlaying(false);

    if (queueRef.current.length > 0) {
      playNextRef.current();
      return;
    }

    if (item.isAnswer) {
      if (answerTimeoutRef.current) clearTimeout(answerTimeoutRef.current);
      answerTimeoutRef.current = null;
      phaseRef.current = "idle";
      microphoneSuppressedRef.current = false;
      setSessionState((current) => current === "idle" || current === "error" ? current : "listening");
    }
  }, []);

  const playNextAudio = useCallback(() => {
    if (isPlayingRef.current || queueRef.current.length === 0) return;

    const item = queueRef.current.shift();
    const audio = new Audio(item.url);
    currentAudioRef.current = audio;
    currentAudioIsAnswerRef.current = item.isAnswer;
    isPlayingRef.current = true;
    setIsPlaying(true);
    setAudioError("");

    let settled = false;
    const settle = () => {
      if (settled) return;
      settled = true;
      finishAudioItem(item);
    };
    audio.onended = settle;
    audio.onerror = settle;
    audio.play().catch(() => {
      if (item.isAnswer) setAudioError("Autoplay was blocked. Use Replay answer to hear it.");
      settle();
    });
  }, [finishAudioItem]);
  playNextRef.current = playNextAudio;

  const stopSession = useCallback(() => {
    stoppingRef.current = true;
    microphoneSuppressedRef.current = true;
    phaseRef.current = "idle";
    if (answerTimeoutRef.current) clearTimeout(answerTimeoutRef.current);
    answerTimeoutRef.current = null;

    const socket = socketRef.current;
    socketRef.current = null;
    if (socket) {
      socket.onclose = null;
      socket.onerror = null;
      try { socket.close(1000, "Session ended"); } catch {}
    }

    if (currentAudioRef.current) {
      currentAudioRef.current.onended = null;
      currentAudioRef.current.onerror = null;
      currentAudioRef.current.pause();
      currentAudioRef.current = null;
    }
    queueRef.current.forEach((item) => {
      if (item.revoke) URL.revokeObjectURL(item.url);
    });
    queueRef.current = [];
    isPlayingRef.current = false;
    currentAudioIsAnswerRef.current = false;
    setIsPlaying(false);
    cleanupCapture();
    setLevel(0);
    setSessionState("idle");
  }, [cleanupCapture]);

  useEffect(() => () => {
    const socket = socketRef.current;
    if (socket) {
      socket.onclose = null;
      try { socket.close(1000, "Page closed"); } catch {}
    }
    cleanupCapture();
    if (currentAudioRef.current) currentAudioRef.current.pause();
    if (latestAudioUrlRef.current) URL.revokeObjectURL(latestAudioUrlRef.current);
    queueRef.current.forEach((item) => {
      if (item.revoke) URL.revokeObjectURL(item.url);
    });
    if (answerTimeoutRef.current) clearTimeout(answerTimeoutRef.current);
  }, [cleanupCapture]);

  const startSession = useCallback(async () => {
    if (["connecting", "listening", "searching", "answering"].includes(sessionState)) return;

    setErrorMessage("");
    setAudioError("");
    setLiveTranscript("");
    currentQuestionRef.current = "";
    setQuestion("");
    setAnswer("");
    if (latestAudioUrlRef.current) URL.revokeObjectURL(latestAudioUrlRef.current);
    latestAudioUrlRef.current = "";
    setAnswerAudioUrl("");
    setSessionState("connecting");
    stoppingRef.current = false;
    microphoneSuppressedRef.current = false;
    phaseRef.current = "idle";

    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error("Microphone access needs a secure browser page. Open this app on localhost or HTTPS.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;

      const AudioContextType = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextType) throw new Error("This browser does not support live audio capture.");
      const context = new AudioContextType();
      contextRef.current = context;
      await context.resume();
      await context.audioWorklet.addModule(new URL("./audio-processor.js", import.meta.url));

      const source = context.createMediaStreamSource(stream);
      const worklet = new AudioWorkletNode(context, "pcm16-capture", {
        numberOfInputs: 1,
        numberOfOutputs: 1,
        outputChannelCount: [1],
      });
      const silentGain = context.createGain();
      silentGain.gain.value = 0;
      source.connect(worklet);
      worklet.connect(silentGain);
      silentGain.connect(context.destination);
      sourceRef.current = source;
      workletRef.current = worklet;
      gainRef.current = silentGain;

      worklet.port.onmessage = (event) => {
        const message = event.data || {};
        if (message.type === "level") {
          setLevel(message.level || 0);
          return;
        }
        if (message.type !== "audio") return;
        const socket = socketRef.current;
        if (
          socket &&
          socket.readyState === WebSocket.OPEN &&
          !microphoneSuppressedRef.current &&
          socket.bufferedAmount < 262144
        ) {
          socket.send(message.buffer);
        }
      };

      const socket = new WebSocket(endpoint);
      socket.binaryType = "arraybuffer";
      socketRef.current = socket;

      socket.onopen = () => {
        if (socketRef.current !== socket) return;
        setSessionState("listening");
      };

      socket.onmessage = (event) => {
        if (typeof event.data !== "string") {
          const isAnswerAudio = phaseRef.current === "answer";
          const url = URL.createObjectURL(new Blob([event.data], { type: "audio/wav" }));
          if (isAnswerAudio) {
            if (answerTimeoutRef.current) clearTimeout(answerTimeoutRef.current);
            answerTimeoutRef.current = null;
            if (latestAudioUrlRef.current) URL.revokeObjectURL(latestAudioUrlRef.current);
            latestAudioUrlRef.current = url;
            setAnswerAudioUrl(url);
          }
          queueRef.current.push({ url, isAnswer: isAnswerAudio, revoke: !isAnswerAudio });
          playNextRef.current();
          return;
        }

        let payload;
        try {
          payload = JSON.parse(event.data);
        } catch {
          return;
        }

        if (payload.type === "partial") {
          const transcript = (payload.text || "").trim();
          setLiveTranscript(transcript);
          currentQuestionRef.current = transcript;
        } else if (payload.type === "final") {
          const finalQuestion = currentQuestionRef.current.trim();
          if (finalQuestion) setQuestion(finalQuestion);
          setLiveTranscript("");
          microphoneSuppressedRef.current = true;
          phaseRef.current = "filler";
          setSessionState("searching");
        } else if (payload.type === "answer") {
          setAnswer((payload.text || "").trim());
          microphoneSuppressedRef.current = true;
          phaseRef.current = "answer";
          setSessionState("answering");
          answerTimeoutRef.current = setTimeout(() => {
            if (phaseRef.current === "answer" && !isPlayingRef.current) {
              phaseRef.current = "idle";
              microphoneSuppressedRef.current = false;
              setSessionState((current) => current === "idle" ? current : "listening");
            }
          }, 25000);
        } else if (payload.type === "error") {
          setErrorMessage(payload.message || "The server returned an error.");
          setSessionState("error");
        }
      };

      socket.onerror = () => {
        if (socketRef.current !== socket) return;
        setErrorMessage("Could not reach the voice server. Check the WebSocket URL and try again.");
        microphoneSuppressedRef.current = true;
        cleanupCapture();
        socketRef.current = null;
        try { socket.close(); } catch {}
        setSessionState("error");
      };

      socket.onclose = () => {
        if (socketRef.current !== socket) return;
        socketRef.current = null;
        cleanupCapture();
        microphoneSuppressedRef.current = true;
        if (!stoppingRef.current) {
          setErrorMessage("The server connection closed. Start a new session to reconnect.");
          setSessionState("error");
        }
      };
    } catch (error) {
      cleanupCapture();
      const name = error && error.name;
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        setErrorMessage("Microphone access was blocked. Allow microphone access in your browser, then try again.");
      } else if (name === "NotFoundError") {
        setErrorMessage("No microphone was found. Connect a microphone and try again.");
      } else {
        setErrorMessage(error && error.message ? error.message : "Could not start the voice session.");
      }
      setSessionState("error");
    }
  }, [cleanupCapture, endpoint, sessionState]);

  const saveEndpoint = (event) => {
    event.preventDefault();
    let parsed;
    try {
      parsed = new URL(endpointDraft.trim());
    } catch {
      setErrorMessage("Enter a complete WebSocket address, such as ws://localhost:8000/ws.");
      return;
    }
    if (parsed.protocol !== "ws:" && parsed.protocol !== "wss:") {
      setErrorMessage("The server address must start with ws:// or wss://.");
      return;
    }
    stopSession();
    const nextEndpoint = endpointDraft.trim();
    setEndpoint(nextEndpoint);
    setEndpointDraft(nextEndpoint);
    localStorage.setItem("voice-rag-ws-url", nextEndpoint);
    setErrorMessage("");
    setSettingsOpen(false);
  };

  const handleMainAction = () => {
    if (["connecting", "listening", "searching", "answering"].includes(sessionState)) {
      stopSession();
    } else {
      startSession();
    }
  };

  const replayAnswer = () => {
    if (!answerAudioUrl) return;
    if (currentAudioRef.current && currentAudioIsAnswerRef.current && isPlayingRef.current) {
      currentAudioRef.current.pause();
      setIsPlaying(false);
      isPlayingRef.current = false;
      return;
    }
    microphoneSuppressedRef.current = true;
    phaseRef.current = "answer";
    queueRef.current.push({ url: answerAudioUrl, isAnswer: true, revoke: false });
    playNextRef.current();
  };

  const active = ["connecting", "listening", "searching", "answering"].includes(sessionState);
  const connected = ["listening", "searching", "answering"].includes(sessionState);
  const activeStep = getActiveStep(sessionState);
  const statusCopy = getStatusCopy(sessionState);
  const currentTranscript = liveTranscript || question;
  const isListening = sessionState === "listening";
  const buttonLabel = active ? "Stop listening" : sessionState === "error" ? "Try again" : "Start listening";

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Voice Desk home">
          <span className="brand-mark"><Icon name="signal" size={21} /></span>
          <span className="brand-name">voice<span>desk</span></span>
        </a>

        <div className={"connection-pill" + (connected ? " connection-pill--connected" : "")} role="status" aria-live="polite">
          <span className="connection-dot" />
          <span>{connected ? "Server connected" : statusCopy}</span>
        </div>

        <div className="header-settings">
          <button
            className="settings-button"
            type="button"
            aria-label="Voice server settings"
            aria-expanded={settingsOpen}
            aria-controls="connection-settings"
            onClick={() => {
              setEndpointDraft(endpoint);
              setSettingsOpen((open) => !open);
            }}
          >
            <Icon name="settings" size={19} />
            <span>Connection</span>
          </button>
          {settingsOpen && (
            <form id="connection-settings" className="settings-popover" onSubmit={saveEndpoint}>
              <div className="settings-popover__heading">
                <div>
                  <h2>Voice server</h2>
                  <p>Set the WebSocket address for this session.</p>
                </div>
                <button className="icon-button" type="button" aria-label="Close settings" onClick={() => setSettingsOpen(false)}>
                  <Icon name="close" size={17} />
                </button>
              </div>
              <label htmlFor="endpoint-input">WebSocket URL</label>
              <input
                id="endpoint-input"
                autoFocus
                value={endpointDraft}
                onChange={(event) => setEndpointDraft(event.target.value)}
                spellCheck="false"
                autoComplete="url"
              />
              <div className="settings-popover__footer">
                <span>Use wss:// when the frontend is hosted over HTTPS.</span>
                <button className="save-button" type="submit">Save address</button>
              </div>
            </form>
          )}
        </div>
      </header>

      <main className="page-content">
        <section className="intro">
          <div>
            <h1>Ask the manual.</h1>
            <p>Speak naturally. Read the answer here, or listen as it comes back.</p>
          </div>
          <div className="manual-chip">
            <span className="manual-chip__icon"><Icon name="book" size={19} /></span>
            <span className="manual-chip__copy">
              <strong>Router manual</strong>
              <small>Selected knowledge base</small>
            </span>
            <span className="manual-chip__state"><Icon name="check" size={15} /> Ready</span>
          </div>
        </section>

        <section className="workspace" aria-label="Voice question workspace">
          <section className="voice-panel" aria-labelledby="voice-title">
            <div className="panel-heading">
              <div>
                <h2 id="voice-title">Voice question</h2>
                <p>Start a session, then ask aloud.</p>
              </div>
              <span className={"session-state" + (isListening ? " session-state--live" : "")}>
                <span />
                {statusCopy}
              </span>
            </div>

            <div className="voice-center">
              <div className="mic-wrap">
                {isListening && <span className="mic-ripple mic-ripple--one" />}
                {isListening && <span className="mic-ripple mic-ripple--two" />}
                <button
                  className={"mic-button" + (isListening ? " mic-button--active" : "")}
                  type="button"
                  onClick={handleMainAction}
                  disabled={sessionState === "connecting"}
                  aria-label={buttonLabel}
                  title={buttonLabel}
                >
                  {active ? <Icon name="stop" size={27} /> : <Icon name="mic" size={30} />}
                </button>
              </div>
              <div className="voice-instruction" aria-live="polite">
                {sessionState === "connecting" ? "Opening your microphone…" :
                  isListening ? "Go ahead. I’m listening." :
                    sessionState === "searching" ? "Checking the router manual…" :
                      sessionState === "answering" ? "Preparing your answer…" :
                        sessionState === "error" ? "The session could not start." :
                          "Tap to start listening"}
              </div>
              <AudioMeter level={level} active={isListening} />
              <button
                className={"text-action" + (active ? " text-action--active" : "")}
                type="button"
                onClick={handleMainAction}
                disabled={sessionState === "connecting"}
              >
                {active ? "End voice session" : "Start voice session"}
                <Icon name="arrow" size={17} />
              </button>
            </div>

            <div className="transcript-block">
              <div className="transcript-heading">
                <span>Your words</span>
                {liveTranscript && <span className="transcript-live">Live transcript</span>}
              </div>
              <p className={currentTranscript ? "transcript-copy" : "transcript-copy transcript-copy--empty"}>
                {currentTranscript || "Your question will appear here as you speak."}
              </p>
            </div>
          </section>

          <section className="answer-panel" aria-labelledby="answer-title">
            <div className="panel-heading panel-heading--answer">
              <div>
                <h2 id="answer-title">Answer</h2>
                <p>Grounded in the router manual.</p>
              </div>
              {answer && (
                <button className="replay-button" type="button" onClick={replayAnswer} disabled={!answerAudioUrl}>
                  <Icon name="speaker" size={17} />
                  {isPlaying && currentAudioIsAnswerRef.current ? "Pause answer" : "Replay answer"}
                </button>
              )}
            </div>

            <div className={"answer-content" + (answer ? " answer-content--filled" : "")} aria-live="polite">
              {answer ? (
                <>
                  <div className="answer-source">
                    <span className="answer-source__mark"><Icon name="book" size={16} /></span>
                    <span>Router manual</span>
                    <span className="answer-source__line" />
                    <span className="answer-source__status">Response</span>
                  </div>
                  <p className="answer-copy">{answer}</p>
                  {audioError && <p className="audio-error">{audioError}</p>}
                </>
              ) : sessionState === "searching" || sessionState === "answering" ? (
                <div className="answer-waiting">
                  <span className="loading-mark"><span /><span /><span /></span>
                  <p>{sessionState === "searching" ? "Finding the relevant section…" : "Putting the answer together…"}</p>
                </div>
              ) : (
                <div className="answer-empty">
                  <div className="answer-empty__mark"><Icon name="arrow" size={22} /></div>
                  <p className="answer-empty__title">Your answer will land here.</p>
                  <p className="answer-empty__copy">Ask a question out loud and keep the steps in view while you work.</p>
                </div>
              )}
            </div>

            {errorMessage && (
              <div className="error-message" role="alert">
                <span className="error-message__mark">!</span>
                <p>{errorMessage}</p>
                {sessionState === "error" && <button type="button" onClick={startSession}>Try again</button>}
              </div>
            )}
          </section>
        </section>

        <section className="route-strip" aria-label="Voice answer progress">
          <div className="route-strip__intro">
            <span>Answer route</span>
            <small>{sessionState === "searching" ? "Searching your manual" : sessionState === "answering" ? "Answer in progress" : connected ? "Session in progress" : "Ready for a question"}</small>
          </div>
          <ol className="route-steps">
            {["Listen", "Find", "Answer"].map((step, index) => {
              const reached = activeStep > index;
              const current = activeStep === index;
              return (
                <li key={step} className={current ? "route-step route-step--active" : reached ? "route-step route-step--done" : "route-step"}>
                  <span className="route-step__dot">{reached ? <Icon name="check" size={13} /> : null}</span>
                  <span>{step}</span>
                  {index < 2 && <span className="route-step__line" aria-hidden="true" />}
                </li>
              );
            })}
          </ol>
          <span className="route-strip__status"><span className={connected ? "route-strip__status-dot route-strip__status-dot--on" : "route-strip__status-dot"} />{statusCopy}</span>
        </section>

        <footer className="page-footer">
          <span>Answers are based on the router manual included with this project.</span>
          <span className="footer-note">Check the manual before carrying out a repair.</span>
        </footer>
      </main>
    </div>
  );
}

export default App;


