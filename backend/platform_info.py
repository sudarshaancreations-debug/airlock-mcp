"""Centralized OS detection, hotkey labels, and platform defaults for Airlock."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Literal

PlatformKind = Literal["darwin", "win32", "linux"]

MACOS_EXCLUDED_APPS: tuple[str, ...] = (
    "1Password",
    "Keychain Access",
    "Bitwarden",
    "Dashlane",
    "LastPass",
    "System Settings",
    "Apple Wallet",
)

WINDOWS_EXCLUDED_APPS: tuple[str, ...] = (
    "1Password.exe",
    "Bitwarden.exe",
    "KeePass.exe",
    "KeePassXC.exe",
    "CredentialUIBroker.exe",
    "WindowsSecurity.exe",
    "SystemSettings.exe",
    "mmc.exe",
    "Taskmgr.exe",
)


@dataclass(frozen=True, slots=True)
class PlatformInfo:
    """Resolved runtime metadata for the host operating system."""

    platform: PlatformKind
    display_name: str
    stop_hotkey_label: str
    ptt_hotkey_label: str
    default_excluded_apps: tuple[str, ...]


def normalize_platform(raw_platform: str | None = None) -> PlatformKind:
    plat = (raw_platform or sys.platform).lower()
    if plat.startswith("darwin"):
        return "darwin"
    if plat.startswith("win"):
        return "win32"
    return "linux"


def get_platform_info(raw_platform: str | None = None) -> PlatformInfo:
    """Return platform-appropriate labels and default excluded apps."""
    plat = normalize_platform(raw_platform)
    if plat == "darwin":
        return PlatformInfo(
            platform="darwin",
            display_name="macOS",
            stop_hotkey_label="⌘⇧X",
            ptt_hotkey_label="⌃Space",
            default_excluded_apps=MACOS_EXCLUDED_APPS,
        )
    if plat == "win32":
        return PlatformInfo(
            platform="win32",
            display_name="Windows",
            stop_hotkey_label="Ctrl+Shift+X",
            ptt_hotkey_label="Ctrl+Space",
            default_excluded_apps=WINDOWS_EXCLUDED_APPS,
        )
    return PlatformInfo(
        platform="linux",
        display_name="Linux",
        stop_hotkey_label="Ctrl+Shift+X",
        ptt_hotkey_label="Ctrl+Space",
        default_excluded_apps=MACOS_EXCLUDED_APPS,
    )
