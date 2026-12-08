"""Paso 3: validación de demanda.

Fuentes y nivel de automatización:
- Meta Ad Library: (a) lector automático de la página pública con Playwright (best-effort),
  (b) API oficial ads_archive si hay META_ACCESS_TOKEN (Meta solo expone anuncios comerciales
  entregados en la UE/Reino Unido), (c) carga manual con enlace directo.
- Google: volumen absoluto vía DataForSEO (opcional), interés relativo vía Google Trends (pytrends).
- TikTok: no existe API pública de volumen de búsqueda -> enlace a Creative Center + carga manual.
"""
import re
import urllib.parse
from collections import Counter

import requests

from .config import THRESHOLDS, key


# ---------------- enlaces directos ----------------
def links(keyword: str, country: str) -> dict:
    q = urllib.parse.quote(keyword)
    geo = "" if country == "ALL" else country
    return {
        "Meta Ad Library": (
            "https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
            f"&country={country}&q={q}&search_type=keyword_unordered&media_type=all"
        ),
        "Google Trends (7 días)": f"https://trends.google.com/trends/explore?date=now%207-d&geo={geo}&q={q}",
        "TikTok Creative Center (keywords)": "https://ads.tiktok.com/business/creativecenter/keyword-insights/pc/es",
        "Búsqueda en TikTok": f"https://www.tiktok.com/search?q={q}",
        "Google Keyword Planner": "https://ads.google.com/aw/keywordplanner/home",
    }


# ---------------- Meta Ad Library: lector de la página pública ----------------
_RES_RE = re.compile(r"~?\s*([\d.,]+)\s*(?:mil\s*)?(?:resultados|results)", re.I)
_CREATIVE_RE = re.compile(
    r"(\d+)\s+(?:anuncios usan este contenido|ads use this creative|anuncios utilizan este contenido)", re.I)


def _to_int(s: str) -> int:
    return int(re.sub(r"[^\d]", "", s) or 0)


def meta_scrape(keyword: str, country: str, scrolls: int = 6) -> dict:
    """Abre la Biblioteca de anuncios pública y lee: total de resultados y cuántos anuncios
    comparten un mismo creativo. Depende del HTML de Meta: si cambia, usá la carga manual."""
    from playwright.sync_api import sync_playwright
    url = links(keyword, country)["Meta Ad Library"]
    with sync_playwright() as pw:
        exe = key("CHROMIUM_PATH") or None
        browser = pw.chromium.launch(headless=True, executable_path=exe)
        page = browser.new_page(locale="es-ES", viewport={"width": 1280, "height": 2000})
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(6000)
        for _ in range(scrolls):
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1500)
        text = page.inner_text("body")
        browser.close()
    m = _RES_RE.search(text)
    total = _to_int(m.group(1)) if m else None
    if m and "mil" in m.group(0).lower():
        total = (total or 0) * 1000
    groups = sorted((int(x) for x in _CREATIVE_RE.findall(text)), reverse=True)
    return {
        "source": "Biblioteca pública (lector automático)",
        "ads_total": total,
        "max_same_creative": groups[0] if groups else 0,
        "creatives_over_threshold": sum(g > THRESHOLDS["ads_same_creative"] for g in groups),
        "sample_groups": groups[:15],
        "ok": total is not None,
    }


# ---------------- Meta Ad Library: API oficial ----------------
def meta_api(keyword: str, countries: list[str]) -> dict:
    token = key("META_ACCESS_TOKEN")
    if not token:
        return {"ok": False, "error": "Falta META_ACCESS_TOKEN"}
    params = {
        "search_terms": keyword, "ad_type": "ALL", "ad_active_status": "ACTIVE",
        "ad_reached_countries": str(countries).replace("'", '"'),
        "fields": "id,page_name,ad_creative_bodies,ad_snapshot_url",
        "limit": 200, "access_token": token,
    }
    ads, url = [], "https://graph.facebook.com/v21.0/ads_archive"
    for _ in range(5):
        r = requests.get(url, params=params, timeout=30)
        if r.status_code != 200:
            return {"ok": False, "error": r.json().get("error", {}).get("message", r.text[:200])}
        js = r.json()
        ads += js.get("data", [])
        url, params = js.get("paging", {}).get("next"), None
        if not url:
            break
    # mismo creativo ≈ misma página + mismo texto principal
    groups = Counter((a.get("page_name"), (a.get("ad_creative_bodies") or [""])[0][:120]) for a in ads)
    counts = sorted(groups.values(), reverse=True)
    return {
        "source": "API oficial Meta", "ok": True, "ads_total": len(ads),
        "max_same_creative": counts[0] if counts else 0,
        "creatives_over_threshold": sum(c > THRESHOLDS["ads_same_creative"] for c in counts),
        "sample_groups": counts[:15],
    }


# ---------------- Google ----------------
def google_trends(keyword: str, country: str) -> dict:
    try:
        from pytrends.request import TrendReq
        tr = TrendReq(hl="es-419", tz=180)
        tr.build_payload([keyword], timeframe="now 7-d", geo="" if country == "ALL" else country)
        df = tr.interest_over_time()
        if df.empty:
            return {"ok": True, "trends_avg": 0, "trends_series": []}
        s = df[keyword]
        return {"ok": True, "trends_avg": round(float(s.mean()), 1),
                "trends_series": [int(v) for v in s.tolist()][-56:]}
    except Exception as e:  # Google limita mucho a pytrends (429)
        return {"ok": False, "error": f"Google Trends no respondió ({type(e).__name__}). Cargalo a mano."}


_DFS_LOC = {"AR": 2032, "MX": 2484, "CO": 2170, "CL": 2152, "PE": 2604, "ES": 2724, "US": 2840, "UY": 2858, "EC": 2218}


def google_volume(keywords: list[str], country: str) -> dict:
    """Volumen absoluto mensual vía DataForSEO (de pago, centavos por consulta)."""
    login, pwd = key("DATAFORSEO_LOGIN"), key("DATAFORSEO_PASSWORD")
    if not (login and pwd):
        return {"ok": False, "error": "Sin credenciales de DataForSEO"}
    task = {"keywords": keywords[:20], "language_code": "es"}
    if country in _DFS_LOC:
        task["location_code"] = _DFS_LOC[country]
    r = requests.post("https://api.dataforseo.com/v3/keywords_data/google_ads/search_volume/live",
                      auth=(login, pwd), json=[task], timeout=60)
    try:
        items = r.json()["tasks"][0]["result"] or []
    except Exception:
        return {"ok": False, "error": r.text[:200]}
    vols = {i["keyword"]: i.get("search_volume") or 0 for i in items}
    best = max(vols.values()) if vols else 0
    return {"ok": True, "volumes_month": vols, "google_weekly": round(best / 4.33)}


# ---------------- puntaje ----------------
CRITERIA = [
    ("max_same_creative", "ads_same_creative", "Anuncios activos de un mismo creativo (Meta)"),
    ("ads_total", "ads_per_keyword", "Anuncios activos por palabra clave (Meta)"),
    ("google_weekly", "google_weekly", "Búsquedas semanales en Google"),
    ("trends_avg", "trends_avg", "Interés Google Trends 7 días (0–100)"),
    ("tiktok_weekly", "tiktok_weekly", "Búsquedas semanales en TikTok"),
]


def score(v: dict) -> dict:
    rows, passed, known = [], 0, 0
    for field, th_key, label in CRITERIA:
        val, th = v.get(field), THRESHOLDS[th_key]
        ok = None if val in (None, "") else float(val) > th
        if ok is not None:
            known += 1
            passed += ok
        rows.append({"criterio": label, "valor": val, "umbral": f"> {th}", "ok": ok})
    meta_ok = (v.get("max_same_creative") or 0) > THRESHOLDS["ads_same_creative"]
    if known < 3:
        verdict = "FALTAN DATOS"
    elif passed == known or (meta_ok and passed >= known - 1):
        verdict = "VALIDADO"
    elif passed >= known / 2:
        verdict = "DUDOSO"
    else:
        verdict = "NO VALIDADO"
    return {"rows": rows, "passed": passed, "known": known, "verdict": verdict}
