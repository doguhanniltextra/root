import base64
import collections
import os
import re
import tempfile
import threading
import wave

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from piper_tts.voice import PiperVoice
from scipy.io.wavfile import write

import config

stop_event = threading.Event()

print(f"[1/2] Whisper ({config.WHISPER_SIZE}) CPU'ya yükleniyor...")
whisper_model = WhisperModel(
    config.WHISPER_SIZE,
    device="cpu",
    compute_type="int8",
    cpu_threads=config.WHISPER_THREADS,
    local_files_only=True,
)

print("[2/2] Piper TTS (Türkçe) yükleniyor...")
piper_voice = PiperVoice.load(config.PIPER_MODEL_PATH)


def clean_for_tts(text: str) -> str:
    text = re.sub(r"[*#`>_~]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def record_until_silence() -> str | None:
    block_size = int(config.SAMPLE_RATE * config.BLOCK_DURATION)
    audio_chunks = []
    pre_buffer = collections.deque(maxlen=5)
    speaking = False
    silence_blocks = 0
    max_silence_blocks = int(config.SILENCE_DURATION / config.BLOCK_DURATION)

    with sd.InputStream(
        samplerate=config.SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=block_size,
    ) as stream:
        while not stop_event.is_set():
            data, _ = stream.read(block_size)
            rms = np.sqrt(np.mean(data ** 2))
            if rms > config.SILENCE_THRESHOLD:
                if not speaking:
                    speaking = True
                    audio_chunks.extend(pre_buffer)
                silence_blocks = 0
                audio_chunks.append(data.copy())
            elif speaking:
                audio_chunks.append(data.copy())
                silence_blocks += 1
                if silence_blocks >= max_silence_blocks:
                    break
            else:
                pre_buffer.append(data.copy())

    if stop_event.is_set() or not audio_chunks:
        return None

    total_seconds = (len(audio_chunks) * block_size) / config.SAMPLE_RATE
    if total_seconds < config.MIN_RECORD_SECONDS:
        return None

    audio = np.concatenate(audio_chunks, axis=0)
    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = (audio / max_val) * 0.9

    audio_int16 = np.int16(np.clip(audio, -1.0, 1.0) * 32767)
    tmp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    write(tmp_wav.name, config.SAMPLE_RATE, audio_int16)
    tmp_wav.close()
    return tmp_wav.name


def transcribe(wav_path: str) -> str:
    segments, _ = whisper_model.transcribe(
        wav_path,
        language="tr",
        beam_size=5,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=300),
        initial_prompt=config.WHISPER_INITIAL_PROMPT,
    )
    return " ".join(seg.text.strip() for seg in segments).strip()


def synthesize_wav_b64(text: str) -> str:
    cleaned = clean_for_tts(text)
    if not cleaned:
        return ""
    tmp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    tmp_wav.close()
    try:
        with wave.open(tmp_wav.name, "wb") as wf:
            piper_voice.synthesize_wav(cleaned, wf)
        with open(tmp_wav.name, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    finally:
        if os.path.exists(tmp_wav.name):
            os.remove(tmp_wav.name)
