# Root

![Root Demo](assets/demo.gif)


Root is a local, open-source voice and text AI assistant designed primarily for Turkish, built to run comfortably on modest hardware (8 GB VRAM). It combines local LLM inference, document-based RAG, speech-to-text/text-to-speech, and a small set of practical read-only tools in a modular FastAPI backend.

## What It Does

* **Local Chat & RAG:** Routes direct conversations to `llama-server` and document-grounded questions to AnythingLLM, saving chat sessions and cleaned source citations in SQLite.
* **Voice Interface:** Uses `faster-whisper` for speech recognition and `piper-tts` for local Turkish voice output, with configurable silence detection.
* **Read-Only Tool Calling:** Uses OpenAI-compatible function calling so the assistant can fetch live context when needed:
  * **Email (`tools/email_tool.py`):** Searches Gmail's Primary inbox via IMAP in read-only mode (never marks messages as read or sends emails).
  * **News (`tools/rss_tool.py`):** Pulls and sorts recent headlines from RSS feeds (finance, tech, world) or searches Google News RSS by topic.
  * **Markets (`tools/market_tool.py`):** Retrieves price, daily change, and 52-week range for currencies, indices, crypto, and stocks via `yfinance`.
* Local Chat & Optional RAG: Routes direct conversations (with tool calling) to llama-server and optional document-based RAG queries to AnythingLLM, saving sessions and cleaned sources in SQLite.

## Project Structure

```text
Root/
├── audio_engine.py   # Faster-Whisper & Piper TTS pipeline
├── config.py         # Loads settings and prompts from .env
├── db.py             # SQLite session/message storage
├── llm_client.py     # llama-server streaming & tool-calling loop
├── settings.py       # Runtime settings management
├── voice_rag.py      # FastAPI entry point
├── index.html        # Web UI
├── routes/           # Modular API routers
├── static/           # Frontend assets
└── tools/
    ├── registry.py       # Tool schemas and dispatcher
    ├── email_tool.py     # Read-only IMAP search
    ├── rss_tool.py       # RSS & Google News fetcher
    └── market_tool.py    # Yahoo Finance data fetcher
```

## How It Works

1. The user sends a text or voice message through the web interface.
2. Audio input (if used) is transcribed locally via `faster-whisper` and passed to the FastAPI backend.
3. For direct chat, `llm_client.py` sends the conversation along with the tool schemas in `tools/registry.py` to `llama-server`.
   * If the model decides a tool is needed, the backend runs the corresponding Python function locally, appends the JSON result as a `tool` message, and streams the final Turkish response back to the user.
   * Otherwise, it returns the response directly.
4. For RAG queries, the request is forwarded to AnythingLLM, and the resulting text and top cleaned sources are persisted in `data/root.db`.

## Setup

### 1. Prerequisites
* Python 3.10+
* A running `llama-server` instance (e.g., `bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M`)
* An AnythingLLM instance (optional, for RAG mode)
* Piper Turkish ONNX voice model placed under `models/` (e.g., `tr_TR-dfki-medium.onnx`)
* AnythingLLM (optional, only if you use document RAG mode)

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
Copy `.env.example` to `.env` and fill in your local endpoints, API key, and prompts:
```bash
cp .env.example .env
```

For Gmail IMAP access, enable 2-Step Verification on your Google account, generate an App Password, and set `EMAIL_USER` and `EMAIL_PASS` in `.env`.

### 4. Run
Start the FastAPI server using your usual startup command (e.g., `uvicorn voice_rag:app --reload`) and open the web interface in your browser.
