"""Respaldo en Supabase Storage (opcional). Si SUPABASE_URL y SUPABASE_KEY están definidas,
cada proyecto (JSON, fotos y archivos finales) se guarda en el bucket privado 'ebook-os',
que se crea solo la primera vez. Sin esas claves, todo queda solo en disco local."""
import hashlib
import mimetypes
from pathlib import Path

import requests

from .config import key

BUCKET = "ebook-os"
_ready = None
_last_hash: dict[str, str] = {}


def enabled() -> bool:
    return bool(key("SUPABASE_URL") and key("SUPABASE_KEY"))


def _h() -> dict:
    k = key("SUPABASE_KEY")
    if k.startswith("sb_"):  # claves nuevas (sb_secret_...): solo van en el encabezado apikey
        return {"apikey": k}
    return {"Authorization": f"Bearer {k}", "apikey": k}  # clave clásica service_role (JWT)


def _base() -> str:
    url = key("SUPABASE_URL").strip().rstrip("/")
    for suffix in ("/rest/v1", "/storage/v1", "/auth/v1"):  # acepta la URL copiada con sufijo
        url = url.removesuffix(suffix)
    return url + "/storage/v1"


def ensure_bucket() -> bool:
    global _ready
    if _ready is not None:
        return _ready
    try:
        r = requests.get(f"{_base()}/bucket/{BUCKET}", headers=_h(), timeout=15)
        if r.status_code != 200:
            r = requests.post(f"{_base()}/bucket", headers=_h(), timeout=15,
                              json={"id": BUCKET, "name": BUCKET, "public": False})
        _ready = r.status_code in (200, 201) or "already exists" in r.text.lower()
        if not _ready:
            print("Supabase:", r.status_code, r.text[:200])
    except requests.RequestException as e:
        print("Supabase:", e)
        _ready = False
    return _ready


def upload(remote: str, data: bytes, content_type: str | None = None) -> bool:
    if not (enabled() and ensure_bucket()):
        return False
    digest = hashlib.md5(data).hexdigest()
    if _last_hash.get(remote) == digest:
        return True  # sin cambios
    ct = content_type or mimetypes.guess_type(remote)[0] or "application/octet-stream"
    try:
        r = requests.post(f"{_base()}/object/{BUCKET}/{remote}", data=data, timeout=60,
                          headers={**_h(), "Content-Type": ct, "x-upsert": "true"})
        if r.status_code in (200, 201):
            _last_hash[remote] = digest
            return True
        print("Supabase upload:", r.status_code, r.text[:200])
    except requests.RequestException as e:
        print("Supabase upload:", e)
    return False


def upload_file(remote: str, path: Path) -> bool:
    return path.exists() and upload(remote, path.read_bytes())


def download(remote: str) -> bytes | None:
    if not (enabled() and ensure_bucket()):
        return None
    try:
        r = requests.get(f"{_base()}/object/{BUCKET}/{remote}", headers=_h(), timeout=60)
        return r.content if r.status_code == 200 else None
    except requests.RequestException:
        return None


def list_slugs() -> list[str]:
    if not (enabled() and ensure_bucket()):
        return []
    try:
        r = requests.post(f"{_base()}/object/list/{BUCKET}", headers=_h(), timeout=20,
                          json={"prefix": "", "limit": 1000, "sortBy": {"column": "name", "order": "asc"}})
        return [x["name"] for x in r.json() if x.get("id") is None] if r.status_code == 200 else []
    except (requests.RequestException, ValueError):
        return []
