"""Proyectos guardados como JSON en ./proyectos/<slug>/proyecto.json"""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from . import cloud
from .config import PROJECTS_DIR


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "proyecto"


def new_project(name: str) -> dict:
    base = slugify(name)
    slug, i = base, 2
    taken = set(cloud.list_slugs())
    while (PROJECTS_DIR / slug).exists() or slug in taken:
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


_last: dict[str, str] = {}


def save(p: dict) -> None:
    body = json.dumps({k: v for k, v in p.items() if k != "updated"}, ensure_ascii=False, sort_keys=True)
    if _last.get(p["slug"]) == body:
        return  # sin cambios
    _last[p["slug"]] = body
    p["updated"] = datetime.now().isoformat(timespec="seconds")
    data = json.dumps(p, ensure_ascii=False, indent=2)
    path = project_dir(p) / "proyecto.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)
    cloud.upload(f"{p['slug']}/proyecto.json", data.encode("utf-8"), "application/json")


def sync_file(p: dict, path: Path) -> None:
    """Sube a la nube una imagen o archivo final del proyecto."""
    path = Path(path)
    try:
        rel = path.resolve().relative_to(project_dir(p).resolve())
    except ValueError:
        return
    cloud.upload_file(f"{p['slug']}/{rel.as_posix()}", path)


def _restore_images(p: dict) -> None:
    """Re-descarga desde la nube las fotos que no están en este servidor."""
    d = p.get("design", {})
    for ph in [d.get("cover")] + list(d.get("photos", {}).values()):
        if not ph or not ph.get("path"):
            continue
        local = project_dir(p) / "img" / Path(ph["path"]).name
        if not local.exists():
            data = cloud.download(f"{p['slug']}/img/{local.name}")
            if data:
                local.parent.mkdir(parents=True, exist_ok=True)
                local.write_bytes(data)
        ph["path"] = str(local)


def load(slug: str) -> dict:
    f = PROJECTS_DIR / slug / "proyecto.json"
    if f.exists():
        p = json.loads(f.read_text(encoding="utf-8"))
    else:
        data = cloud.download(f"{slug}/proyecto.json")
        if not data:
            raise FileNotFoundError(slug)
        p = json.loads(data)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    _restore_images(p)
    return p


def list_projects() -> list[dict]:
    out, seen = [], set()
    for f in sorted(PROJECTS_DIR.glob("*/proyecto.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            out.append({"slug": d["slug"], "name": d["name"], "updated": d.get("updated", "")})
            seen.add(d["slug"])
        except Exception:
            continue
    for slug in cloud.list_slugs():
        if slug not in seen:
            out.append({"slug": slug, "name": f"{slug} (nube)", "updated": ""})
    return out
