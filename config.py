import os
from pathlib import Path
from dotenv import load_dotenv
from pathlib import Path



BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_PATH = BASE_DIR / "data" / "root.db"

# API & Servis URL'leri
API_KEY = os.getenv("ANYTHINGLLM_API_KEY", "")
ANYTHINGLLM_URL = os.getenv("ANYTHINGLLM_URL", "http://localhost:3001/api/v1/workspace/rag/chat")
ANYTHINGLLM_STREAM_URL = os.getenv("ANYTHINGLLM_STREAM_URL", "http://localhost:3001/api/v1/workspace/rag/stream-chat")
LLAMA_CHAT_URL = os.getenv("LLAMA_CHAT_URL", "http://127.0.0.1:8080/v1/chat/completions")

# Ses Modelleri
WHISPER_SIZE = os.getenv("WHISPER_SIZE", "medium")
WHISPER_THREADS = int(os.getenv("WHISPER_THREADS", "8"))
PIPER_MODEL_FILE = os.getenv("PIPER_MODEL_FILE", "tr_TR-dfki-medium.onnx")
PIPER_MODEL_PATH = str(BASE_DIR / "models" / PIPER_MODEL_FILE)

# Mikrofon & Sessizlik Algılama
SAMPLE_RATE = int(os.getenv("SAMPLE_RATE", "16000"))
BLOCK_DURATION = float(os.getenv("BLOCK_DURATION", "0.2"))
SILENCE_THRESHOLD = float(os.getenv("SILENCE_THRESHOLD", "0.015"))
SILENCE_DURATION = float(os.getenv("SILENCE_DURATION", "1.2"))
MIN_RECORD_SECONDS = float(os.getenv("MIN_RECORD_SECONDS", "0.8"))

# Promptlar
WHISPER_INITIAL_PROMPT = os.getenv("WHISPER_INITIAL_PROMPT", "")
SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "Sen Root adında Türkçe konuşan yardımcı bir yapay zeka asistanısın.")

# E-posta (IMAP - Salt Okunur)
IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
EMAIL_USER = os.getenv("EMAIL_USER", "")
EMAIL_PASS = os.getenv("EMAIL_PASS", "")
