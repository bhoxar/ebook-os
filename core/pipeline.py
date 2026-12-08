"""Pasos del sistema: ideas de nicho, señales de mercado, user persona, índice,
investigación por capítulo, redacción y kit de marketing."""
import json

from . import llm
from .config import DIALECTS, NICHES, PRODUCT_TYPES, TONES

SYSTEM = (
    "Sos un estratega de productos digitales 'no brainer' de bajo costo (infoproductos) para "
    "Latinoamérica y España, y a la vez un editor experto. Priorizás resultados concretos, "
    "lenguaje simple, honestidad (nunca inventás datos, testimonios ni estadísticas; si algo "
    "no está verificado, lo decís) y contenido accionable que el comprador pueda aplicar hoy."
)


def _ptype(p):
    return PRODUCT_TYPES[p.get("product_type", "ebook")]


def _ctx(p) -> str:
    persona = p.get("persona") or {}
    return (
        f"Producto: {_ptype(p)['label']}. Nicho: {NICHES.get(p.get('niche'), p.get('niche'))}. "
        f"Sub-nicho / tema: {p.get('subniche') or p.get('keyword')}. Palabra clave principal: {p.get('keyword')}. "
        f"País objetivo: {p.get('country')}.\n"
        + (f"User persona (resumen): {json.dumps(persona, ensure_ascii=False)[:3500]}\n" if persona else "")
    )


def _lang(p) -> str:
    s = p.get("settings", {})
    return f"Idioma: {DIALECTS.get(s.get('dialect'), 'español latinoamericano neutro')}."


# ---------- Paso 2: ideas de sub-nichos ----------
def niche_ideas(p, **kw) -> list[dict]:
    prompt = (
        f"Nicho: {NICHES.get(p['niche'], p['niche'])}. Tipo de producto: {_ptype(p)['label']} "
        f"({_ptype(p)['price']}). País: {p.get('country')}.\n"
        "Buscá en la web qué productos digitales de este nicho se están vendiendo y publicitando ahora "
        "(Hotmart, Etsy, Gumroad, anuncios de Meta, TikTok). Proponé 10 sub-nichos/ángulos ganadores, "
        "muy específicos (resultado concreto + público concreto), con potencial de venta impulsiva.\n"
        'Formato: [{"titulo": "...", "promesa": "resultado en X tiempo", "publico": "...", '
        '"keywords": ["kw1","kw2","kw3"], "precio_sugerido": "USD", "por_que": "evidencia breve", '
        '"competencia": "baja|media|alta"}]'
    )
    data, _ = llm.ask_json(prompt, SYSTEM, web=True, max_searches=8, **kw)
    return data if isinstance(data, list) else data.get("ideas", [])


# ---------- Paso 3: señales de mercado (complementa los números) ----------
def market_scan(p, **kw) -> tuple[str, list]:
    prompt = (
        _ctx(p) + "Investigá en la web la demanda y competencia de este producto para la palabra clave "
        f"'{p['keyword']}' y variantes. Reportá en Markdown:\n"
        "1. Productos competidores encontrados (nombre, plataforma, precio, qué prometen).\n"
        "2. Evidencia de demanda (tendencias, comunidades, búsquedas, anuncios activos detectados).\n"
        "3. Huecos del mercado / ángulo diferencial recomendado.\n"
        "4. Veredicto: VALIDADO / DUDOSO / NO VALIDADO, con la razón en 2 líneas.\n"
        "No inventes cifras: si no encontrás un dato, decilo. " + _lang(p)
    )
    return llm.ask(prompt, SYSTEM, web=True, max_searches=10, **kw)


# ---------- Paso 4: user persona ----------
def persona(p, **kw) -> tuple[dict, list]:
    prompt = (
        _ctx(p) + "Investigá en la web cómo habla y qué sufre este público (foros, Reddit, comentarios de "
        "YouTube/TikTok, reseñas de productos similares) y construí el user persona.\n"
        "Formato JSON: {"
        '"nombre": "nombre ficticio", "edad": "", "ocupacion": "", "situacion": "contexto de vida en 2 líneas", '
        '"objetivo_principal": "", "pain_points": [{"dolor": "", "como_lo_dice": "frase textual típica", "intensidad": 1}], '
        '"deseos": [""], "miedos": [""], "objeciones_de_compra": [{"objecion": "", "respuesta": ""}], '
        '"intentos_fallidos": [""], "donde_esta": ["redes, grupos, canales"], "disparadores_de_compra": [""], '
        '"palabras_que_usa": [""], "transformacion": {"antes": "", "despues": ""}, '
        '"angulos_publicitarios": [{"angulo": "", "hook": "primera frase del anuncio"}]'
        "} — al menos 6 pain points (intensidad 1-5) y 6 ángulos. " + _lang(p)
    )
    return llm.ask_json(prompt, SYSTEM, web=True, max_searches=8, **kw)


# ---------- Paso 5a: índice ----------
def outline(p, extra_topics: str = "", **kw) -> dict:
    pt = _ptype(p)
    lo, hi = pt["n_units"]
    s = p.get("settings", {})
    prompt = (
        _ctx(p) + f"Diseñá el índice del producto: entre {lo} y {hi} {pt['units']}. "
        f"Cada {pt['unit']} debe resolver un pain point del persona y acercarlo a la transformación. "
        "Ordená de victoria rápida a dominio. Incluí al menos 3 imprimibles/plantillas útiles distribuidos.\n"
        + (f"Temas que el autor quiere sí o sí: {extra_topics}\n" if extra_topics else "")
        + f"Tono: {TONES.get(s.get('tone'), '')}. " + _lang(p) + "\n"
        "Formato JSON: {"
        '"titulo": "título vendedor (beneficio claro)", "subtitulo": "", "promesa": "una línea", '
        '"bonus": ["ideas de bonus"], '
        '"secciones": [{"id": "s1", "titulo": "", "objetivo": "qué logra el lector", '
        '"pain_point": "dolor que resuelve", "temas": ["subtema 1", "subtema 2", "subtema 3", "subtema 4"], '
        '"imprimible": "nombre del imprimible o vacío", "palabras": 1500}]}'
    )
    data, _ = llm.ask_json(prompt, SYSTEM, **kw)
    for i, sec in enumerate(data.get("secciones", []), 1):
        sec["id"] = f"s{i}"
    return data


# ---------- Paso 5b: investigación con fuentes ----------
def research(p, sec: dict, topics: list[str], **kw) -> tuple[str, list]:
    prompt = (
        _ctx(p) + f"Investigá en la web, con fuentes confiables (organismos oficiales, estudios, medios "
        f"especializados, expertos reconocidos), los siguientes temas para la sección '{sec['titulo']}':\n- "
        + "\n- ".join(topics)
        + "\nDevolvé notas de investigación en Markdown: datos clave, pasos/técnicas recomendadas, cifras con "
        "su contexto, errores comunes y advertencias. Sé fiel a las fuentes. " + _lang(p)
    )
    return llm.ask(prompt, SYSTEM, web=True, max_searches=8, cite_inline=True, **kw)


# ---------- Paso 5c: redacción ----------
BLOCKS_HELP = """Podés (y debés cuando aporte valor) usar estos bloques especiales, cada uno abre con
':::tipo Título' en su propia línea y cierra con ':::' en su propia línea:
:::checklist Título      → una tarea por línea (se imprime con casillas)
:::worksheet Título      → una pregunta por línea (se imprime con renglones para escribir)
:::tracker Título | Col1 | Col2 | Col3   → sin contenido; se imprime como tabla vacía de seguimiento (7–14 filas)
:::tip Título            → consejo destacado
:::alerta Título         → advertencia importante
:::receta Título         → primera línea 'Porciones: X | Tiempo: Y', luego '## Ingredientes' y '## Pasos'
:::foto palabra clave en inglés    → (sin contenido) inserta una foto de stock sobre ese tema
"""


def write_section(p, sec: dict, notes: str = "", sources: list | None = None, **kw) -> str:
    pt = _ptype(p)
    s = p.get("settings", {})
    kind_rules = {
        "ebook": "Escribí el capítulo completo, listo para publicar.",
        "plantillas": "Escribí la plantilla: para qué sirve, cómo usarla (3 pasos) y la plantilla en sí con bloques imprimibles.",
        "minicurso": "Escribí el guion del video (gancho de 10 s, desarrollo con indicaciones [EN PANTALLA: ...], cierre con tarea) "
                     "y al final una hoja de trabajo imprimible para ese video.",
    }[p.get("product_type", "ebook")]
    src_list = "\n".join(f"[{i}] {x['title']} — {x['url']}" for i, x in enumerate(sources or [], 1))
    prompt = (
        _ctx(p) + f"Sección: {sec['titulo']}\nObjetivo: {sec.get('objetivo')}\nDolor que resuelve: {sec.get('pain_point')}\n"
        f"Subtemas: {', '.join(sec.get('temas', []))}\nImprimible sugerido: {sec.get('imprimible') or 'ninguno'}\n"
        f"Extensión aproximada: {sec.get('palabras', 1500)} palabras.\n\n"
        + (f"NOTAS DE INVESTIGACIÓN (con citas [n]):\n{notes}\n\nFUENTES:\n{src_list}\n\n" if notes else "")
        + f"{kind_rules}\nTono: {TONES.get(s.get('tone'), '')}. " + _lang(p) + "\n"
        "Reglas: Markdown con ## y ### (no uses # de nivel 1; el título lo pongo yo). Empezá con un gancho que "
        "nombre el dolor con las palabras del persona. Párrafos cortos. Ejemplos concretos. Cerrá con "
        "'Acción de hoy'. Si usás datos de las notas, conservá la marca [n] de la fuente. No inventes datos ni "
        "testimonios. Incluí 1 bloque :::foto como máximo.\n\n" + BLOCKS_HELP
    )
    text, _ = llm.ask(prompt, SYSTEM, **kw)
    return text


# ---------- Extra: kit de marketing ----------
def marketing_kit(p, **kw) -> str:
    o = p.get("outline") or {}
    prompt = (
        _ctx(p) + f"Producto terminado: '{o.get('titulo')}' — {o.get('promesa')}\n"
        f"Índice: {[x['titulo'] for x in o.get('secciones', [])]}\nBonus: {o.get('bonus')}\n"
        "Creá el kit de lanzamiento en Markdown:\n"
        "## Precio y oferta (precio ancla, precio final, order bump, upsell al siguiente producto de la escalera: plantilla → ebook → mini curso)\n"
        "## Página de venta (titular, subtitular, bullets de beneficios, para quién es / no es, qué incluye, garantía, FAQ con las objeciones del persona, CTA)\n"
        "## 10 hooks de anuncios (uno por pain point, con las palabras del persona)\n"
        "## 3 guiones de anuncio UGC/Reels de 30 s (gancho, problema, solución, prueba, CTA)\n"
        "## Textos para Meta Ads (3 textos principales, 5 titulares)\n"
        "## Descripción para Hotmart/Gumroad/Etsy (corta y larga) + 15 etiquetas\n"
        "## Secuencia de 3 emails post-compra\n"
        "## Prompts para la portada y los mockups (para Canva/IA)\n"
        "Nunca inventes testimonios ni resultados. " + _lang(p)
    )
    text, _ = llm.ask(prompt, SYSTEM, **kw)
    return text
