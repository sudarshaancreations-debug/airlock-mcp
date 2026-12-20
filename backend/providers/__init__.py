"""Provider registry covering all 9+ `vendor:model` adapters + `codex-cli`."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    """Descriptor for a supported LLM / local / CLI provider."""

    id: str
    vendor: str
    model: str
    local: bool
    badge: str | None = None


SUPPORTED_PROVIDERS: tuple[ProviderSpec, ...] = (
    ProviderSpec("ollama:local", "ollama", "local", local=True),
    ProviderSpec("lmstudio:local", "lmstudio", "local", local=True),
    ProviderSpec("vllm:local", "vllm", "local", local=True),
    ProviderSpec("openai:gpt-4o", "openai", "gpt-4o", local=False),
    ProviderSpec("anthropic:claude-3-7-sonnet", "anthropic", "claude-3-7-sonnet", local=False),
    ProviderSpec("gemini:live", "gemini", "live", local=False),
    ProviderSpec("openrouter:auto", "openrouter", "auto", local=False),
    ProviderSpec("deepseek:chat", "deepseek", "chat", local=False),
    ProviderSpec("codex-cli", "codex", "cli", local=True, badge="CLI"),
    ProviderSpec("fake:demo", "fake", "demo", local=True, badge="Test"),
)


def parse_provider_id(provider_id: str) -> ProviderSpec:
    """Parse `vendor:model` (or `codex-cli`) into a `ProviderSpec`."""
    for spec in SUPPORTED_PROVIDERS:
        if spec.id == provider_id:
            return spec
    if ":" in provider_id:
        vendor, model = provider_id.split(":", 1)
        return ProviderSpec(
            id=provider_id,
            vendor=vendor,
            model=model,
            local=vendor in {"ollama", "lmstudio", "vllm", "fake"},
        )
    return ProviderSpec(id=provider_id, vendor=provider_id, model="default", local=True)


def check_codex_cli_available() -> bool:
    """Return True iff `codex` binary is installed on PATH (graceful check)."""
    import shutil

    return shutil.which("codex") is not None
