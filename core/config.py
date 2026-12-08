"""Configuración central: catálogos, umbrales y claves (leídas de .env)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

# En Streamlit Cloud las claves van en "Secrets": las copiamos al entorno.
try:
    import streamlit as _st
    for _k, _v in dict(_st.secrets).items():
        if isinstance(_v, (str, int, float)):
            os.environ.setdefault(_k, str(_v))
except Exception:
    pass

# Chromium del sistema (Streamlit Cloud lo instala vía packages.txt)
for _c in ("/usr/bin/chromium", "/usr/bin/chromium-browser"):
    if not os.getenv("CHROMIUM_PATH") and Path(_c).exists():
        os.environ["CHROMIUM_PATH"] = _c

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "proyectos"
PROJECTS_DIR.mkdir(exist_ok=True)


def key(name: str) -> str:
    return os.getenv(name, "").strip()


MODELS = {
    "Claude Opus 5.5 (máxima calidad)": "claude-opus-5-5",
    "Claude Sonnet 5.5 (rápido, más barato)": "claude-sonnet-5-5",
    "Claude Haiku 5.5 (borradores, muy barato)": "claude-haiku-5-5",
}
DEFAULT_MODEL = "claude-opus-5-5"

# ---------- Paso 1: tipo de producto ----------
PRODUCT_TYPES = {
    "ebook": {
        "label": "Ebook / guía PDF",
        "price": "17–47 USD", "time": "3–7 días",
        "unit": "capítulo", "units": "capítulos", "n_units": (6, 10),
        "desc": "Documento con un método, una receta o un sistema paso a paso.",
    },
    "plantillas": {
        "label": "Pack de plantillas / imprimibles",
        "price": "9–27 USD", "time": "1–3 días",
        "unit": "plantilla", "units": "plantillas", "n_units": (8, 15),
        "desc": "Archivos editables o imprimibles que resuelven una tarea concreta.",
    },
    "minicurso": {
        "label": "Mini curso en video",
        "price": "47–197 USD", "time": "7–14 días",
        "unit": "video", "units": "videos", "n_units": (5, 15),
        "desc": "5 a 15 videos cortos con un resultado específico + cuaderno de trabajo PDF.",
    },
}

# ---------- Paso 2: nichos ----------
NICHES = {
    "salud": "Salud y bienestar (ej: bajar de peso)",
    "oficios": "Oficios (ej: carpintería)",
    "gastronomia": "Gastronomía (ej: recetas)",
    "manualidades": "Manualidades (ej: adornos navideños)",
    "ingresos": "Ingresos online y finanzas (ej: cómo ahorrar)",
    "ninos": "Niños y crianza (ej: actividades sin pantallas)",
    "docencia": "Docencia (ej: planificaciones, recursos para el aula)",
    "juegos": "Juegos didácticos (ej: juegos para aprender a leer)",
}

# ---------- Paso 3: umbrales de validación ----------
THRESHOLDS = {
    "ads_same_creative": 6,     # >6 anuncios activos de un mismo creativo
    "ads_per_keyword": 50,      # >50 anuncios activos por palabra clave
    "google_weekly": 100,       # >100 búsquedas/semana en Google
    "trends_avg": 20,           # interés medio Google Trends (0–100) últimos 7 días
    "tiktok_weekly": 100,       # >100 búsquedas/semana en TikTok
}

COUNTRIES = {
    "Argentina": "AR", "México": "MX", "Colombia": "CO", "Chile": "CL", "Perú": "PE",
    "España": "ES", "Estados Unidos": "US", "Uruguay": "UY", "Ecuador": "EC",
    "Todos (ALL)": "ALL",
}

# ---------- Paso 5: tono ----------
TONES = {
    "Cercano y cálido": "cercano, cálido, como una amiga experta que te acompaña; frases cortas, tuteo",
    "Profesional y claro": "profesional, claro y directo; sin jerga innecesaria; tuteo respetuoso",
    "Motivador": "enérgico y motivador, orientado a la acción, con micro-desafíos y celebraciones de logros",
    "Didáctico paso a paso": "didáctico, muy estructurado, con pasos numerados, ejemplos concretos y errores comunes",
    "Divertido": "divertido y desenfadado, con humor ligero y analogías cotidianas, sin perder precisión",
}
DIALECTS = {
    "Español neutro (LatAm)": "español latinoamericano neutro",
    "Rioplatense (voseo)": "español rioplatense con voseo (vos tenés, hacé)",
    "España": "español de España (tú, vosotros)",
    "Inglés": "English (US)",
}

# ---------- Paso 6: diseño ----------
THEMES = {
    "fresco": {"label": "Fresco (verde salvia)", "primary": "#2f6b4f", "accent": "#e9a23b", "bg": "#fbfaf6", "ink": "#1d2420", "font_h": "Fraunces", "font_b": "Nunito Sans"},
    "calido": {"label": "Cálido (terracota)", "primary": "#b5532e", "accent": "#2c6e7f", "bg": "#fffaf4", "ink": "#2a1d17", "font_h": "DM Serif Display", "font_b": "Karla"},
    "infantil": {"label": "Infantil (colores vivos)", "primary": "#3b5bdb", "accent": "#f59f00", "bg": "#ffffff", "ink": "#1b1f3b", "font_h": "Baloo 2", "font_b": "Nunito"},
    "elegante": {"label": "Elegante (negro y oro)", "primary": "#1f1f1f", "accent": "#b8913a", "bg": "#ffffff", "ink": "#1f1f1f", "font_h": "Playfair Display", "font_b": "Source Sans 3"},
    "navidad": {"label": "Festivo (rojo y verde)", "primary": "#a61e22", "accent": "#1f6b3a", "bg": "#fffdf8", "ink": "#2b1a1a", "font_h": "Merriweather", "font_b": "Lato"},
    "salud": {"label": "Bienestar (azul agua)", "primary": "#127a86", "accent": "#f07167", "bg": "#f8fcfc", "ink": "#12303a", "font_h": "Poppins", "font_b": "Inter"},
}
PAGE_SIZES = {"A4": "A4", "Carta (US Letter)": "Letter"}
