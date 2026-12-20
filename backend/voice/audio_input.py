"""Cross-platform PortAudio (`sounddevice`), WAV, and offline mock PCM input."""

from __future__ import annotations

import wave
from pathlib import Path
from urllib.parse import urlparse

import httpx

ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "::1"}


def validate_whisper_local_url(url: str) -> str:
    """Enforce strict loopback (`127.0.0.1` or `::1`) for `whisper-local`."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"whisper-local URL must target loopback (127.0.0.1 or ::1), got '{url}'"
        )
    return url


async def transcribe_whisper_local(
    pcm_bytes: bytes,
    url: str = "http://127.0.0.1:8080/inference",
) -> str:
    """Post audio to `whisper-local` with `trust_env=False` and no redirects."""
    target = validate_whisper_local_url(url)
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=10.0) as client:
        resp = await client.post(target, files={"file": ("audio.wav", pcm_bytes, "audio/wav")})
        resp.raise_for_status()
        data = resp.json()
        return str(data.get("text", ""))


class MockPCMStream:
    """Deterministic offline PCM generator (16 kHz mono silence)."""

    def read_frames(self, duration_ms: int = 200, sample_rate: int = 16000) -> bytes:
        num_samples = int(sample_rate * (duration_ms / 1000.0))
        return b"\x00\x00" * num_samples


class AudioInputAdapter:
    """Cross-platform mic input via `sounddevice` (CoreAudio on macOS, WASAPI on Windows)."""

    def __init__(self, sample_rate: int = 16000, channels: int = 1) -> None:
        self.sample_rate = sample_rate
        self.channels = channels

    def read_wav(self, wav_path: str | Path) -> bytes:
        with wave.open(str(wav_path), "rb") as wf:
            return wf.readframes(wf.getnframes())

    def record_seconds(self, seconds: float = 1.0, offline: bool = False) -> bytes:
        if offline:
            return MockPCMStream().read_frames(
                duration_ms=int(seconds * 1000), sample_rate=self.sample_rate
            )
        import sounddevice as sd

        frames = int(seconds * self.sample_rate)
        audio = sd.rec(
            frames,
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="int16",
        )
        sd.wait()
        return audio.tobytes()
