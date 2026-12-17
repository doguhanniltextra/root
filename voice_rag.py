from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

import audio_engine
import db
from routes import chat, sessions, ws
from settings import router as settings_router

db.init_db()

app = FastAPI(title="Root Assistant")
app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(settings_router)
app.include_router(sessions.router)
app.include_router(chat.router)
app.include_router(ws.router)


@app.on_event("shutdown")
def on_shutdown():
    audio_engine.stop_event.set()


@app.get("/")
async def index():
    html_path = Path(__file__).parent / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


print("Hazır! Tarayıcıda http://localhost:8000 adresini açabilirsin.")
