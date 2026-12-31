import asyncio
import base64
import json
import os
import tempfile
import edge_tts
from faster_whisper import WhisperModel
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage
from agent import support_graph
from rag import build_vectorstore

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WHISPER_MODEL_NAME = os.getenv("WHISPER_MODEL", "base")
VOICE = os.getenv("TTS_VOICE", "en-IN-NeerjaNeural")

whisper_model = WhisperModel(WHISPER_MODEL_NAME, device="cpu", compute_type="int8")

def transcribe_audio_bytes(audio_bytes: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        segments, _ = whisper_model.transcribe(
            tmp_path,
            beam_size=1,
            vad_filter=True,
            language="en",
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

async def synthesize_speech_b64(text: str) -> str:
    communicate = edge_tts.Communicate(text, VOICE)
    audio_bytes = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes.extend(chunk["data"])
    return base64.b64encode(bytes(audio_bytes)).decode("utf-8")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/reindex-kb")
def reindex_kb():
    build_vectorstore()
    return {"status": "reindexed"}

@app.websocket("/ws/voice/{session_id}")
async def voice_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()
    config = {"configurable": {"thread_id": session_id}}

    try:
        while True:
            message = await websocket.receive()
            user_text = ""

            if "bytes" in message and message["bytes"]:
                await websocket.send_json({"type": "status", "state": "transcribing"})
                user_text = await asyncio.to_thread(transcribe_audio_bytes, message["bytes"])
                if not user_text:
                    await websocket.send_json({"type": "status", "state": "idle"})
                    continue
                await websocket.send_json({"type": "user_text", "text": user_text})

            elif "text" in message and message["text"]:
                payload = json.loads(message["text"])
                if payload.get("type") == "user_message":
                    user_text = payload.get("text", "").strip()

            if not user_text:
                continue

            await websocket.send_json({"type": "status", "state": "thinking"})

            result = await asyncio.to_thread(
                support_graph.invoke,
                {"messages": [HumanMessage(content=user_text)]},
                config,
            )

            reply_text = result["messages"][-1].content
            await websocket.send_json({"type": "agent_text", "text": reply_text})

            await websocket.send_json({"type": "status", "state": "speaking"})
            audio_b64 = await synthesize_speech_b64(reply_text)
            await websocket.send_json({"type": "agent_audio", "audio": audio_b64})

    except WebSocketDisconnect:
        print(f"Session {session_id} disconnected.")
