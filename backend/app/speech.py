"""Audio -> text. Audio is handled in memory and dropped when the request ends."""
import io
import threading
import wave
from dataclasses import dataclass, field

import httpx
import numpy as np

from .config import get_settings

SR = 16000
CHUNK_S = 28                                   # Whisper hears 30 s at a time; Sarvam's direct API is for clips under 30 s


class SpeechError(Exception):
    """Message is safe to show to the teacher."""


@dataclass
class Heard:
    text: str
    words: list[tuple[str, float]] = field(default_factory=list)   # empty if the provider gives no scores
    raw_s: float = 0
    billed_s: float = 0


def decode(data: bytes) -> np.ndarray:
    """Any browser format (webm, mp4, ogg, wav) -> 16 kHz mono."""
    import av
    from faster_whisper import decode_audio
    try:
        return decode_audio(io.BytesIO(data), sampling_rate=SR)
    except (av.error.FFmpegError, IndexError, ValueError) as e:      # damaged file, or no sound track in it
        raise SpeechError("This recording could not be read. Please record it again.") from e


def speech_chunks(wav: np.ndarray) -> list[np.ndarray]:
    """Drop silence, then join speech into pieces short enough for every provider."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    opts = VadOptions(min_silence_duration_ms=400, speech_pad_ms=200, max_speech_duration_s=CHUNK_S - 1)
    chunks, cur = [], np.zeros(0, np.float32)
    for t in get_speech_timestamps(wav, opts):
        seg = wav[t["start"]:t["end"]]
        if len(cur) and len(cur) + len(seg) > CHUNK_S * SR:
            chunks.append(cur)
            cur = np.zeros(0, np.float32)
        cur = np.concatenate([cur, seg])
    return chunks + ([cur] if len(cur) else [])


def to_wav(chunk: np.ndarray) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(chunk, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


_model, _lock = None, threading.Lock()


def _local(chunk, lang):
    global _model
    s = get_settings()
    with _lock:                                # one transcription at a time on a small server
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(s.whisper_model, device=s.whisper_device, compute_type=s.whisper_compute_type)
        segments, _ = _model.transcribe(chunk, language=lang, word_timestamps=True, condition_on_previous_text=False)
        segments = list(segments)
    return " ".join(x.text.strip() for x in segments), [(w.word.strip(), w.probability) for x in segments for w in x.words or []]


def _sarvam(chunk, lang):
    s = get_settings()
    if not s.sarvam_api_key:
        raise SpeechError("Speech is not set up: SARVAM_API_KEY is missing.")
    r = httpx.post("https://api.sarvam.ai/speech-to-text", headers={"api-subscription-key": s.sarvam_api_key}, timeout=60,
                   files={"file": ("q.wav", to_wav(chunk), "audio/wav")},
                   data={"model": s.sarvam_model, "mode": s.sarvam_mode, "language_code": f"{lang}-IN"})
    r.raise_for_status()
    return r.json()["transcript"], []


def _openai(chunk, lang):
    s = get_settings()
    if not s.asr_base_url:
        raise SpeechError("Speech is not set up: ASR_BASE_URL is missing.")
    r = httpx.post(s.asr_base_url.rstrip("/") + "/audio/transcriptions", timeout=60,
                   headers={"Authorization": f"Bearer {s.asr_api_key}"} if s.asr_api_key else {},
                   files={"file": ("q.wav", to_wav(chunk), "audio/wav")}, data={"model": s.asr_model, "language": lang})
    r.raise_for_status()
    return r.json()["text"], []


PROVIDERS = {"local": _local, "sarvam": _sarvam, "openai": _openai}


def transcribe(data: bytes, lang: str) -> Heard:
    s = get_settings()
    wav = decode(data)
    raw_s = len(wav) / SR
    if raw_s > s.max_audio_s:
        raise SpeechError(f"This recording is longer than {s.max_audio_s // 60} minutes. Dictate one question at a time.")
    chunks = speech_chunks(wav)
    if not chunks:
        raise SpeechError("No speech was heard. Move closer to the microphone and try again.")
    try:
        parts = [PROVIDERS[s.provider_for(lang)](c, lang) for c in chunks]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        import logging
        logging.getLogger("uvicorn.error").error("speech provider failed: %s", type(e).__name__ + (f" {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else ""))
        raise SpeechError("The speech service did not answer. Try again, or type the question.") from e
    text = " ".join(t.strip() for t, _ in parts if t and t.strip())
    if not text:
        raise SpeechError("No words were recognised. Please try again.")
    return Heard(text, [w for _, ws in parts for w in ws], raw_s, sum(map(len, chunks)) / SR)
