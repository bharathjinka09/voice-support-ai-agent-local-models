import { useEffect, useRef, useState } from "react";

const SESSION_ID = "support-" + Math.random().toString(36).slice(2, 9);

export default function App() {
  const [connected, setConnected] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [agentState, setAgentState] = useState("idle");
  const [messages, setMessages] = useState([
    { role: "agent", text: "Hi, I'm Ava. Ask about our return policy or an order like 1042." },
  ]);

  const wsRef = useRef(null);
  const audioRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);

  const stopAgentAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
  };

  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${protocol}://${window.location.host}/ws/voice/${SESSION_ID}`);
    ws.binaryType = "arraybuffer";
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === "status") {
        setAgentState(data.state);
      }
      if (data.type === "user_text") {
        setMessages((prev) => [...prev, { role: "user", text: data.text }]);
      }
      if (data.type === "agent_text") {
        setMessages((prev) => [...prev, { role: "agent", text: data.text }]);
      }
      if (data.type === "agent_audio") {
        stopAgentAudio();
        const audio = new Audio(`data:audio/mp3;base64,${data.audio}`);
        audioRef.current = audio;
        audio.onended = () => setAgentState("idle");
        audio.play().catch((err) => console.error("Audio playback error:", err));
      }
    };

    return () => {
      stopAgentAudio();
      ws.close();
    };
  }, []);

  const startRecording = async () => {
    stopAgentAudio();
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const recorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
    chunksRef.current = [];

    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data);
    };

    recorder.onstop = async () => {
      const blob = new Blob(chunksRef.current, { type: "audio/webm" });
      const buffer = await blob.arrayBuffer();
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(buffer);
      }
      stream.getTracks().forEach((track) => track.stop());
    };

    mediaRecorderRef.current = recorder;
    recorder.start();
    setIsRecording(true);
    setAgentState("listening");
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    setIsRecording(false);
  };

  return (
    <div style={styles.container}>
      <div style={styles.card}>
        <header style={styles.header}>
          <div>
            <h2 style={{ margin: 0 }}>Customer Support Voice AI</h2>
            <small style={{ color: "#666" }}>
              Whisper STT · LangGraph · Chroma RAG · Qwen (Ollama) ·{" "}
              {connected ? "Connected" : "Disconnected"}
            </small>
          </div>
          <span style={{ ...styles.badge, ...stateColors[agentState] }}>
            {agentState.toUpperCase()}
          </span>
        </header>

        <div style={styles.chatBox}>
          {messages.map((m, idx) => (
            <div
              key={idx}
              style={{
                ...styles.bubble,
                alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                backgroundColor: m.role === "user" ? "#2563eb" : "#f1f5f9",
                color: m.role === "user" ? "#fff" : "#0f172a",
              }}
            >
              <strong>{m.role === "user" ? "You" : "Ava"}: </strong>
              {m.text}
            </div>
          ))}
        </div>

        <div style={styles.controls}>
          {!isRecording ? (
            <button onClick={startRecording} disabled={!connected} style={styles.startBtn}>
              Start Speaking
            </button>
          ) : (
            <button onClick={stopRecording} style={styles.stopBtn}>
              Stop & Send Audio
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

const stateColors = {
  idle: { background: "#e2e8f0", color: "#334155" },
  listening: { background: "#dcfce7", color: "#166534" },
  transcribing: { background: "#f3e8ff", color: "#6b21a8" },
  thinking: { background: "#fef9c3", color: "#854d0e" },
  speaking: { background: "#dbeafe", color: "#1e40af" },
};

const styles = {
  container: { minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#f8fafc", fontFamily: "system-ui, sans-serif", padding: 16 },
  card: { width: "100%", maxWidth: 640, background: "#fff", borderRadius: 16, boxShadow: "0 10px 30px rgba(0,0,0,0.08)", display: "flex", flexDirection: "column", overflow: "hidden" },
  header: { padding: "16px 20px", borderBottom: "1px solid #e2e8f0", display: "flex", justifyContent: "space-between", alignItems: "center" },
  badge: { fontSize: 12, fontWeight: 700, padding: "4px 10px", borderRadius: 999 },
  chatBox: { height: 380, overflowY: "auto", padding: 20, display: "flex", flexDirection: "column", gap: 12 },
  bubble: { maxWidth: "80%", padding: "10px 14px", borderRadius: 12, lineHeight: 1.4, fontSize: 15 },
  controls: { padding: 16, borderTop: "1px solid #e2e8f0", display: "flex", justifyContent: "center" },
  startBtn: { padding: "12px 24px", borderRadius: 10, border: "none", background: "#16a34a", color: "#fff", fontSize: 15, fontWeight: 600, cursor: "pointer" },
  stopBtn: { padding: "12px 24px", borderRadius: 10, border: "none", background: "#dc2626", color: "#fff", fontSize: 15, fontWeight: 600, cursor: "pointer" },
};
