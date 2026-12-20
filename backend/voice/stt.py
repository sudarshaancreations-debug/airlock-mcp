"""STT, TTS (off by default), and Realtime duplex (`Preview`) voice modules."""

from __future__ import annotations

from dataclasses import dataclass

from backend.voice.audio_input import transcribe_whisper_local, validate_whisper_local_url

OPT_IN_STT_MODELS = ("whisper-local", "parakeet:v3", "multilingual")


@dataclass(slots=True)
class TranscriptChunk:
    """Partial or final streaming speech-to-text transcript."""

    text: str
    is_final: bool = True
    language: str = "en"
    model: str = "whisper-local"


async def transcribe_stream(
    pcm_bytes: bytes,
    *,
    model: str = "whisper-local",
    language: str = "en",
    whisper_url: str = "http://127.0.0.1:8080/inference",
    offline: bool = False,
) -> list[TranscriptChunk]:
    """Return partial + final transcript chunks (`whisper-local` enforces loopback)."""
    if offline or model == "mock":
        return [
            TranscriptChunk(text="open", is_final=False, language=language, model=model),
            TranscriptChunk(text="open Notes", is_final=True, language=language, model=model),
        ]
    if model == "whisper-local":
        validate_whisper_local_url(whisper_url)
        text = await transcribe_whisper_local(pcm_bytes, url=whisper_url)
        return [TranscriptChunk(text=text, is_final=True, language=language, model=model)]
    return [TranscriptChunk(text="", is_final=True, language=language, model=model)]


@dataclass(slots=True)
class TTSConfig:
    """Spoken replies configuration (strictly OFF by default)."""

    enabled: bool = False
    voice: str = "system"


def synthesize_reply(text: str, config: TTSConfig | None = None) -> bool:
    """No-op unless `config.enabled` is explicitly True."""
    cfg = config or TTSConfig(enabled=False)
    if not cfg.enabled or not text.strip():
        return False
    return True


def build_realtime_frame(
    *,
    provider: str = "gemini-live-duplex-1",
    pcm_b64: str = "",
) -> dict[str, object]:
    """Build a mock-testable Realtime duplex audio frame (`Preview`)."""
    return {
        "type": "input_audio_buffer.append",
        "provider": provider,
        "preview": True,
        "audio": pcm_b64,
    }
