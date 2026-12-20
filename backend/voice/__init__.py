"""Cross-platform audio input and whisper-local loopback client."""

from backend.voice.audio_input import (
    AudioInputAdapter,
    MockPCMStream,
    transcribe_whisper_local,
    validate_whisper_local_url,
)

__all__ = [
    "AudioInputAdapter",
    "MockPCMStream",
    "transcribe_whisper_local",
    "validate_whisper_local_url",
]
