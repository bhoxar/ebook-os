"""Proyectos guardados como JSON en ./proyectos/<slug>/proyecto.json"""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from .config import PROJECTS_DIR


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "proyecto"


def new_project(name: str) -> dict:
    base = slugify(name)
    slug, i = base, 2
    while (PROJECTS_DIR / slug).exists():
        slug, i = f"{base}-{i}", i + 1
    p = {
        "slug": slug, "name": name, "created": datetime.now().isoformat(timespec="seconds"),
        "product_type": "ebook", "niche": "", "subniche": "", "keyword": "", "keywords": [],
        "country": "AR", "validation": {}, "persona": None, "settings": {},
        "outline": None, "sections": {}, "marketing": "", "design": {},
    }
    save(p)
    return p


def project_dir(p: dict) -> Path:
    d = PROJECTS_DIR / p["slug"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(p: dict) -> None:
    p["updated"] = datetime.now().isoformat(timespec="seconds")
    path = project_dir(p) / "proyecto.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load(slug: str) -> dict:
    return json.loads((PROJECTS_DIR / slug / "proyecto.json").read_text(encoding="utf-8"))


def list_projects() -> list[dict]:
    out = []
    for f in sorted(PROJECTS_DIR.glob("*/proyecto.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            out.append({"slug": d["slug"], "name": d["name"], "updated": d.get("updated", "")})
        except Exception:
            continue
    return out
