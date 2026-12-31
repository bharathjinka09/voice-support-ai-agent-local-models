# Customer Support Voice AI Agent (Two-Way, Offline Whisper STT, RAG, Docker Compose)

A two-way customer support voice AI agent built with:
- **LangChain + LangGraph** (`StateGraph` with tool calling and `MemorySaver`)
- **Qwen via Ollama** (`qwen2.5:3b` for chat/tools, `nomic-embed-text` for RAG embeddings)
- **Offline Whisper STT** (`faster-whisper`)
- **RAG Knowledge Base** (ChromaDB + PDF/TXT ingestion)
- **TTS** (`edge-tts`)
- **React.js + Vite + Nginx** UI with barge-in audio interruption

## Quick Start

```bash
docker compose up --build
```

- **UI:** http://localhost:3000
- **API Docs:** http://localhost:8000/docs
- **Chroma DB:** http://localhost:8001

## Re-indexing Knowledge Base

Drop `.pdf` or `.txt` files into `backend/docs/` and run:

```bash
curl -X POST http://localhost:8000/api/reindex-kb
```
