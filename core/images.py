"""Fotos de stock gratuitas (Unsplash o Pexels). Se descargan y se guardan en el proyecto
para que el HTML/PDF final sea autónomo. Se registra la atribución de cada foto."""
import hashlib
from pathlib import Path

import requests

from .config import key


def available() -> list[str]:
    return [n for n, k in (("unsplash", "UNSPLASH_ACCESS_KEY"), ("pexels", "PEXELS_API_KEY")) if key(k)]


def search(query: str, n: int = 6, orientation: str = "landscape") -> list[dict]:
    if key("UNSPLASH_ACCESS_KEY"):
        r = requests.get("https://api.unsplash.com/search/photos", timeout=20, params={
            "query": query, "per_page": n, "orientation": orientation, "content_filter": "high"},
            headers={"Authorization": f"Client-ID {key('UNSPLASH_ACCESS_KEY')}"})
        r.raise_for_status()
        return [{
            "id": f"u-{x['id']}", "thumb": x["urls"]["small"], "url": x["urls"]["regular"],
            "download_location": x["links"]["download_location"],
            "credit": f"Foto de {x['user']['name']} en Unsplash", "credit_url": x["links"]["html"],
            "alt": x.get("alt_description") or query,
        } for x in r.json().get("results", [])]
    if key("PEXELS_API_KEY"):
        r = requests.get("https://api.pexels.com/v1/search", timeout=20, params={
            "query": query, "per_page": n, "orientation": orientation},
            headers={"Authorization": key("PEXELS_API_KEY")})
        r.raise_for_status()
        return [{
            "id": f"p-{x['id']}", "thumb": x["src"]["medium"], "url": x["src"]["large2x"],
            "credit": f"Foto de {x['photographer']} en Pexels", "credit_url": x["url"],
            "alt": x.get("alt") or query,
        } for x in r.json().get("photos", [])]
    return []


def download(photo: dict, folder: Path) -> dict:
    """Descarga la foto al proyecto y devuelve el registro con 'path'."""
    folder.mkdir(parents=True, exist_ok=True)
    name = hashlib.md5(photo["url"].encode()).hexdigest()[:12] + ".jpg"
    path = folder / name
    if not path.exists():
        if photo.get("download_location"):  # requisito de la API de Unsplash
            try:
                requests.get(photo["download_location"], timeout=10,
                             headers={"Authorization": f"Client-ID {key('UNSPLASH_ACCESS_KEY')}"})
            except requests.RequestException:
                pass
        r = requests.get(photo["url"], timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    return {**photo, "path": str(path)}


def first(query: str, folder: Path, orientation: str = "landscape") -> dict | None:
    try:
        res = search(query, 1, orientation)
        return download(res[0], folder) if res else None
    except requests.RequestException:
        return None
