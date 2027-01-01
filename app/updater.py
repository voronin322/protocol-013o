"""Оновлення шаблонів і спільних заготовок по HTTPS за manifest.json,
а також перевірка нових версій програми в GitHub Releases.

Без токенів усередині exe. Без інтернету програма запускається одразу локально.
Особисті заготовки, налаштування, заклади й чернетки ніколи не змінюються й не надсилаються.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import backups_dir, shared_snippets_dir, templates_dir


@dataclass
class RemoteTemplateEntry:
    template_id: str
    name: str
    version: str
    files: list[dict[str, str]]


@dataclass
class RemoteSnippetPack:
    pack_id: str
    filename: str
    version: str
    url: str
    sha256: str


@dataclass
class UpdateResult:
    updated: list[str]
    skipped: list[str]
    errors: list[str]


@dataclass
class ReleaseInfo:
    version: str
    tag_name: str
    html_url: str
    download_url: str
    notes: str


def _validate_https_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValueError(f"Дозволено лише HTTPS-адреси (отримано: {url!r}).")
    return url.strip()


def _http_get_bytes(url: str, timeout: int = 12, bust_cache: bool = False) -> bytes:
    safe_url = _validate_https_url(url)
    if bust_cache:
        import time

        sep = "&" if "?" in safe_url else "?"
        safe_url = f"{safe_url}{sep}t={int(time.time())}"
    req = urllib.request.Request(
        safe_url,
        headers={
            "User-Agent": "Protocol013-Updater/2.5",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def parse_version(v: str) -> tuple[int, ...]:
    cleaned = v.strip().lstrip("vV")
    parts = []
    for token in cleaned.split("."):
        num = ""
        for ch in token:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    return tuple(parts)


def _get_local_template_version(template_id: str) -> str | None:
    fjson = templates_dir() / template_id / "fields.json"
    if not fjson.exists():
        return None
    try:
        data = json.loads(fjson.read_text(encoding="utf-8"))
        return str(data.get("version", "0.0.0"))
    except Exception:
        return None


def _get_local_snippet_version(filename: str) -> str | None:
    fpath = shared_snippets_dir() / filename
    if not fpath.exists():
        return None
    try:
        data = json.loads(fpath.read_text(encoding="utf-8"))
        return str(data.get("version", "0.0.0"))
    except Exception:
        return None


def _backup_path(src: Path, label: str) -> Path | None:
    if not src.exists():
        return None
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backups_dir() / f"{label}_{ts}"
    if src.is_dir():
        shutil.copytree(src, dst)
    else:
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst / src.name)
    return dst


def _parse_manifest(
    manifest_url: str, raw: dict[str, Any]
) -> tuple[list[RemoteTemplateEntry], list[RemoteSnippetPack]]:
    base_url = manifest_url.rsplit("/", 1)[0] + "/"
    templates: list[RemoteTemplateEntry] = []
    snippets: list[RemoteSnippetPack] = []

    for item in raw.get("templates", []):
        tid = str(item.get("id") or item.get("name", "")).strip()
        if not tid:
            continue
        name = str(item.get("name", tid))
        version = str(item.get("version", "1.0.0"))
        files_list: list[dict[str, str]] = []
        if "files" in item and isinstance(item["files"], list):
            for f in item["files"]:
                rel = str(f["path"]).lstrip("/")
                url = f.get("url") or urllib.parse.urljoin(base_url, rel)
                files_list.append(
                    {
                        "path": Path(rel).name,
                        "url": str(url),
                        "sha256": str(f.get("sha256", "")).strip().lower(),
                    }
                )
        templates.append(
            RemoteTemplateEntry(template_id=tid, name=name, version=version, files=files_list)
        )

    for item in raw.get("snippets", []):
        rel = str(item.get("path", "")).lstrip("/")
        if not rel:
            continue
        url = str(item.get("url") or urllib.parse.urljoin(base_url, rel))
        snippets.append(
            RemoteSnippetPack(
                pack_id=str(item.get("id") or Path(rel).stem),
                filename=Path(rel).name,
                version=str(item.get("version", "1.0.0")),
                url=url,
                sha256=str(item.get("sha256", "")).strip().lower(),
            )
        )

    return templates, snippets


def update_templates_from_manifest(
    manifest_url: str,
    force: bool = False,
    timeout: int = 12,
) -> UpdateResult:
    """Оновлює шаблони та спільні заготовки по HTTPS за manifest.json (з SHA-256 і бекапом)."""
    updated: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []

    try:
        data = _http_get_bytes(manifest_url, timeout=timeout, bust_cache=True)
        raw = json.loads(data.decode("utf-8"))
        entries, snippet_packs = _parse_manifest(manifest_url, raw)
    except urllib.error.URLError as exc:
        return UpdateResult([], [], [f"Немає з’єднання з сервером: {exc.reason}"])
    except Exception as exc:
        return UpdateResult([], [], [f"Помилка завантаження manifest.json: {exc}"])

    # 1. Шаблони
    for entry in entries:
        local_ver = _get_local_template_version(entry.template_id)
        if (
            not force
            and local_ver is not None
            and parse_version(entry.version) <= parse_version(local_ver)
        ):
            skipped.append(f"Шаблон «{entry.name}» (актуальна v{local_ver})")
            continue

        downloaded: dict[str, bytes] = {}
        ok = True
        for fmeta in entry.files:
            fname = fmeta["path"]
            if fname not in ("template.docx", "fields.json"):
                continue
            expected_sha = fmeta["sha256"]
            if not expected_sha:
                errors.append(f"{entry.name} ({fname}): відсутня сума SHA-256.")
                ok = False
                break
            try:
                content = _http_get_bytes(fmeta["url"], timeout=timeout, bust_cache=True)
            except Exception as exc:
                errors.append(f"{entry.name} ({fname}): помилка завантаження ({exc}).")
                ok = False
                break
            if sha256_bytes(content) != expected_sha:
                errors.append(f"{entry.name} ({fname}): SHA-256 не збігається.")
                ok = False
                break
            downloaded[fname] = content

        if not ok or "template.docx" not in downloaded or "fields.json" not in downloaded:
            if ok:
                errors.append(f"{entry.name}: бракує template.docx або fields.json.")
            continue

        dest_dir = templates_dir() / entry.template_id
        _backup_path(dest_dir, f"tpl_{entry.template_id}")
        dest_dir.mkdir(parents=True, exist_ok=True)
        for fname, content in downloaded.items():
            (dest_dir / fname).write_bytes(content)
        updated.append(f"Шаблон «{entry.name}» → v{entry.version}")

    # 2. Спільні заготовки текстів (особисті НЕ чіпаємо!)
    for pack in snippet_packs:
        local_ver = _get_local_snippet_version(pack.filename)
        if (
            not force
            and local_ver is not None
            and parse_version(pack.version) <= parse_version(local_ver)
        ):
            skipped.append(f"Спільні заготовки {pack.filename} (актуальна v{local_ver})")
            continue
        if not pack.sha256:
            errors.append(f"Заготовки {pack.filename}: відсутня сума SHA-256.")
            continue
        try:
            content = _http_get_bytes(pack.url, timeout=timeout, bust_cache=True)
        except Exception as exc:
            errors.append(f"Заготовки {pack.filename}: помилка завантаження ({exc}).")
            continue
        if sha256_bytes(content) != pack.sha256:
            errors.append(f"Заготовки {pack.filename}: SHA-256 не збігається.")
            continue

        dest_file = shared_snippets_dir() / pack.filename
        _backup_path(dest_file, f"snip_{pack.pack_id}")
        dest_file.write_bytes(content)
        updated.append(f"Спільні заготовки ({pack.filename}) → v{pack.version}")

    return UpdateResult(updated=updated, skipped=skipped, errors=errors)


def check_app_release(
    github_repo: str,
    current_version: str,
    timeout: int = 8,
) -> ReleaseInfo | None:
    """Перевіряє GitHub Releases API (публічний GET без токенів) на новішу версію програми.
    Повертає ReleaseInfo, якщо є новіша версія, або None (зокрема без інтернету).
    """
    repo = github_repo.strip().strip("/")
    if not repo or "/" not in repo:
        return None
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        raw = json.loads(_http_get_bytes(url, timeout=timeout).decode("utf-8"))
    except Exception:
        return None

    tag_name = str(raw.get("tag_name", "")).strip()
    if not tag_name:
        return None
    if parse_version(tag_name) <= parse_version(current_version):
        return None

    html_url = str(raw.get("html_url", ""))
    download_url = html_url
    for asset in raw.get("assets", []):
        name = str(asset.get("name", "")).lower()
        if name.endswith(".exe"):
            download_url = str(asset.get("browser_download_url", html_url))
            break

    return ReleaseInfo(
        version=tag_name.lstrip("vV"),
        tag_name=tag_name,
        html_url=html_url,
        download_url=download_url,
        notes=str(raw.get("body", "") or ""),
    )


def download_installer(
    download_url: str,
    progress_callback=None,
    timeout: int = 30,
) -> Path:
    """Завантажує Setup.exe з GitHub Releases по HTTPS у тимчасову папку."""
    import tempfile

    safe_url = _validate_https_url(download_url)
    req = urllib.request.Request(
        safe_url,
        headers={"User-Agent": "Protocol013-Updater/2.2"},
        method="GET",
    )
    fname = Path(urllib.parse.urlparse(safe_url).path).name or "Protocol013_Setup.exe"
    dest = Path(tempfile.gettempdir()) / fname

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        with dest.open("wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress_callback is not None:
                    progress_callback(done, total)
    return dest


def launch_silent_self_update(installer_path: Path) -> None:
    """Запускає завантажений Inno Setup у тихому режимі оновлення на місці
    (закриває поточну програму, оновлює файли без вікон майстра й запускає нову версію).
    """
    import subprocess

    subprocess.Popen(
        [
            str(installer_path),
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            "/CLOSEAPPLICATIONS",
            "/RESTARTAPPLICATIONS",
        ],
        close_fds=True,
    )
