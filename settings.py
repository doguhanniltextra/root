import os
import shutil
import subprocess
from pathlib import Path

import httpx
import sounddevice as sd
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["settings"])

BASE_DIR = Path(__file__).parent
WHISPER_SIZE = "medium"


def find_local_models():
    """Bilgisayarda indirili GGUF ve HuggingFace modellerini tarar."""
    found = []
    home = Path.home()

    # 1. Yaygın klasörlerdeki .gguf dosyaları
    search_dirs = [BASE_DIR, home / "Downloads", home / "models"]
    for d in search_dirs:
        if d.exists():
            for f in d.rglob("*.gguf"):
                size_gb = round(f.stat().st_size / (1024 ** 3), 2)
                found.append(f"{f.name} ({size_gb} GB)")

    # 2. HuggingFace Hub cache (~/.cache/huggingface/hub)
    hf_cache = home / ".cache" / "huggingface" / "hub"
    if hf_cache.exists():
        for d in hf_cache.iterdir():
            if d.is_dir() and d.name.startswith("models--"):
                name = d.name.replace("models--", "").replace("--", "/")
                if any(k in name.lower() for k in ["gguf", "qwen", "llama", "deepseek", "mistral", "gemma"]):
                    found.append(f"HF: {name}")

    return sorted(set(found))


@router.get("/system-check")
async def system_check():
    checks = []

    # 1. Piper Model Dosyaları
    onnx_ok = (BASE_DIR / "tr_TR-dfki-medium.onnx").exists()
    json_ok = (BASE_DIR / "tr_TR-dfki-medium.onnx.json").exists()
    checks.append({
        "id": "piper_model",
        "name": "Piper TTS Modeli (Türkçe)",
        "ok": onnx_ok and json_ok,
        "detail": "Hazır (tr_TR-dfki-medium.onnx)" if (onnx_ok and json_ok) else "tr_TR-dfki-medium.onnx(.json) eksik",
        "can_start": False,
    })

    # 2. Whisper Modeli
    try:
        import faster_whisper  # noqa: F401
        whisper_ok = True
        whisper_detail = f"faster-whisper kurulu ({WHISPER_SIZE})"
    except Exception:
        whisper_ok = False
        whisper_detail = "faster-whisper kurulu değil"
    checks.append({
        "id": "whisper",
        "name": f"Whisper STT ({WHISPER_SIZE})",
        "ok": whisper_ok,
        "detail": whisper_detail,
        "can_start": False,
    })

    # 3. Mikrofon Kontrolü
    try:
        devs = sd.query_devices()
        mic_ok = any(d["max_input_channels"] > 0 for d in devs)
        mic_detail = "Giriş cihazı bulundu" if mic_ok else "Mikrofon bulunamadı"
    except Exception as e:
        mic_ok = False
        mic_detail = f"Hata: {e}"
    checks.append({
        "id": "mic",
        "name": "Mikrofon (Ses Girişi)",
        "ok": mic_ok,
        "detail": mic_detail,
        "can_start": False,
    })

    # 4. llama-server Binary + Port 8080 + Aktif Model Adı
    llama_bin = shutil.which("llama-server")
    llama_running = False
    active_model = None

    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get("http://127.0.0.1:8080/health")
            llama_running = r.status_code == 200
            if llama_running:
                mr = await client.get("http://127.0.0.1:8080/v1/models")
                if mr.status_code == 200:
                    data = mr.json().get("data", [])
                    if data:
                        active_model = data[0].get("id")
    except Exception:
        pass

    if llama_running:
        llama_detail = f"Çalışıyor • Aktif model: {active_model}" if active_model else "Çalışıyor (model adı alınamadı)"
    else:
        llama_detail = "Kurulu ama kapalı" if llama_bin else "llama-server PATH'te yok"

    checks.append({
        "id": "llama_server",
        "name": "llama-server (Port 8080)",
        "ok": llama_running,
        "detail": llama_detail,
        "can_start": bool(llama_bin and not llama_running),
        "start_target": "llama",
    })

    # 5. Bilgisayarda Bulunan Diğer Modeller
    local_models = find_local_models()
    checks.append({
        "id": "local_models",
        "name": f"Yerel Modeller ({len(local_models)})",
        "ok": len(local_models) > 0,
        "detail": " | ".join(local_models) if local_models else "Klasörlerde/HF cache'te model bulunamadı",
        "can_start": False,
    })

    # 6. AnythingLLM Port 3001 Durumu
    anything_running = False
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get("http://localhost:3001/api/ping")
            anything_running = r.status_code == 200
    except Exception:
        pass

    checks.append({
        "id": "anythingllm",
        "name": "AnythingLLM (Port 3001)",
        "ok": anything_running,
        "detail": "Çalışıyor" if anything_running else "Kapalı (Uygulamayı başlat)",
        "can_start": False,
    })

    return {"checks": checks}


@router.post("/start-service/{target}")
async def start_service(target: str):
    if target == "llama":
        if not shutil.which("llama-server"):
            return {"ok": False, "message": "llama-server bulunamadı."}
        try:
            cmd = [
                "llama-server",
                "-hf", "bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M",
                "-ngl", "99",
                "-c", "8192",
                "--port", "8080",
            ]
            creationflags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
            subprocess.Popen(cmd, creationflags=creationflags)
            return {"ok": True, "message": "llama-server yeni pencerede başlatılıyor... (5-10 sn sonra tekrar tara)"}
        except Exception as e:
            return {"ok": False, "message": f"Başlatma hatası: {e}"}

    return {"ok": False, "message": "Desteklenmeyen servis."}
