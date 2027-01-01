"""Генерує manifest.json із версіями та SHA-256 для templates/ і snippets/."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def build_manifest(root: Path) -> Path:
    templates_entries = []
    tpl_root = root / "templates"
    if tpl_root.exists():
        for subdir in sorted(tpl_root.iterdir()):
            if not subdir.is_dir():
                continue
            docx = subdir / "template.docx"
            fjson = subdir / "fields.json"
            if not (docx.exists() and fjson.exists()):
                continue
            meta = json.loads(fjson.read_text(encoding="utf-8"))
            templates_entries.append(
                {
                    "id": subdir.name,
                    "name": meta.get("name", subdir.name),
                    "version": meta.get("version", "1.0.0"),
                    "files": [
                        {
                            "path": f"templates/{subdir.name}/template.docx",
                            "sha256": sha256_file(docx),
                        },
                        {
                            "path": f"templates/{subdir.name}/fields.json",
                            "sha256": sha256_file(fjson),
                        },
                    ],
                }
            )

    snippets_entries = []
    snip_root = root / "snippets"
    if snip_root.exists():
        for jf in sorted(snip_root.glob("*.json")):
            meta = json.loads(jf.read_text(encoding="utf-8"))
            snippets_entries.append(
                {
                    "id": jf.stem,
                    "path": f"snippets/{jf.name}",
                    "version": meta.get("version", "1.0.0"),
                    "sha256": sha256_file(jf),
                }
            )

    manifest = {
        "templates": templates_entries,
        "snippets": snippets_entries,
    }
    out = root / "manifest.json"
    out.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Generated {out}: {len(templates_entries)} template(s), {len(snippets_entries)} snippet pack(s)")
    return out


if __name__ == "__main__":
    build_manifest(Path(__file__).resolve().parent.parent)
