"""Шляхи до шаблонів, спільних/особистих заготовок, закладів, налаштувань та бекапів."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """Папка програми: поруч із .exe у зібраному вигляді або корінь проєкту в dev."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def templates_dir() -> Path:
    """Папка шаблонів поза .exe (templates/)."""
    d = app_dir() / "templates"
    d.mkdir(parents=True, exist_ok=True)
    return d


def shared_snippets_dir() -> Path:
    """Папка спільних заготовок текстів поза .exe (snippets/)."""
    d = app_dir() / "snippets"
    d.mkdir(parents=True, exist_ok=True)
    return d


def user_data_dir() -> Path:
    """Локальна папка даних користувача в профілі Windows (%LOCALAPPDATA%\\Protocol013).
    Перевстановлення програми та оновлення не стирають ці файли.
    Дані пацієнтів і чернетки ніколи не потрапляють у GitHub.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data) / "Protocol013"
    else:
        base = Path.home() / ".protocol013"
    base.mkdir(parents=True, exist_ok=True)
    return base


def autosave_dir() -> Path:
    d = user_data_dir() / "autosave"
    d.mkdir(parents=True, exist_ok=True)
    return d


def backups_dir() -> Path:
    d = user_data_dir() / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def settings_file() -> Path:
    return user_data_dir() / "settings.json"


def institutions_file() -> Path:
    return user_data_dir() / "institutions.json"


def personal_snippets_file() -> Path:
    return user_data_dir() / "snippets_personal.json"
