"""Ebook OS — sistema para crear productos digitales low-ticket.
Ejecutar:  streamlit run app.py
"""
import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from core import images, pipeline, render, storage, validation
from core.config import (COUNTRIES, DIALECTS, MODELS, NICHES, PAGE_SIZES, PRODUCT_TYPES,
                         THEMES, THRESHOLDS, TONES)
from core.llm import LLMError

st.set_page_config(page_title="Ebook OS", page_icon="📘", layout="wide")

# ---------------- contraseña (si APP_PASSWORD está configurada) ----------------
from core.config import key as _key
if _key("APP_PASSWORD") and not st.session_state.get("auth"):
    st.title("📘 Ebook OS")
    pw = st.text_input("Contraseña", type="password")
    if pw:
        if pw == _key("APP_PASSWORD"):
            st.session_state.auth = True
            st.rerun()
        st.error("Contraseña incorrecta.")
    st.stop()

STEPS = ["🏠 Proyectos", "1 · Producto", "2 · Nicho", "3 · Validación", "4 · User persona",
         "5 · Contenido", "6 · Diseño y exportación", "➕ Kit de marketing", "⚡ Piloto automático"]


# ---------------- helpers ----------------
def P() -> dict:
    return st.session_state.get("p")


def save():
    storage.save(P())


def ai_kw():
    return {"model": st.session_state.get("model", "claude-opus-5-5"),
            "effort": st.session_state.get("effort", "medium")}


def run_ai(label, fn, *a, stream=False, **kw):
    """Ejecuta una llamada a Claude mostrando progreso y errores amigables."""
    box = st.empty()
    holder = {"n": 0}

    def on_text(t):
        if len(t) - holder["n"] > 80:
            holder["n"] = len(t)
            box.markdown(t[-1500:] + " ▌")

    try:
        with st.spinner(label):
            if stream:
                kw["on_text"] = on_text
            return fn(*a, **kw, **ai_kw())
    except LLMError as e:
        st.error(str(e))
    finally:
        box.empty()
    return None


def need(cond, msg):
    if not cond:
        st.info(msg)
        st.stop()


# ---------------- sidebar ----------------
with st.sidebar:
    st.title("📘 Ebook OS")
    step = st.radio("Pasos", STEPS, key="step", label_visibility="collapsed")
    st.divider()
    mlabel = st.selectbox("Modelo de IA", list(MODELS))
    st.session_state.model = MODELS[mlabel]
    st.session_state.effort = st.select_slider("Profundidad", ["low", "medium", "high"], value="medium")
    if P():
        st.caption(f"Proyecto: **{P()['name']}**")
        v = P().get("validation", {}).get("verdict")
        if v:
            st.caption(f"Validación: **{v}**")
    st.caption("Fotos: " + (", ".join(images.available()) or "sin clave (opcional)"))
    from core import cloud
    st.caption("Guardado: " + ("☁️ Supabase" if cloud.enabled() else "solo en este servidor"))
    if P():
        st.download_button("💾 Bajar copia del proyecto", json.dumps(P(), ensure_ascii=False, indent=1),
                           f"{P()['slug']}.json", "application/json",
                           help="Copia de seguridad manual (con Supabase configurado, todo se guarda solo en la nube).")

# ---------------- 🏠 Proyectos ----------------
if step == STEPS[0]:
    st.header("Tus proyectos")
    c1, c2 = st.columns([2, 1])
    with c1:
        name = st.text_input("Nombre del nuevo producto", placeholder="Ej: Recetas para bajar de peso en 21 días")
        if st.button("Crear proyecto", type="primary", disabled=not name):
            st.session_state.p = storage.new_project(name)
            st.success("Proyecto creado. Seguí con el paso 1 en la barra lateral.")
    with c2:
        up = st.file_uploader("Subir copia de un proyecto (.json)", type="json")
        if up and st.button("Restaurar copia"):
            data = json.loads(up.read())
            data.get("design", {}).pop("cover", None)  # las fotos se vuelven a descargar
            data.get("design", {}).pop("photos", None)
            storage.save(data)
            st.session_state.p = data
            st.success(f"Proyecto '{data['name']}' restaurado.")
        projs = storage.list_projects()
        if projs:
            sel = st.selectbox("Abrir existente", [x["slug"] for x in projs],
                               format_func=lambda s: next(x["name"] for x in projs if x["slug"] == s))
            if st.button("Abrir"):
                st.session_state.p = storage.load(sel)
                st.success("Proyecto abierto.")
    st.markdown("""
**Flujo:** 1 Producto → 2 Nicho → 3 Validación → 4 User persona → 5 Contenido (índice, investigación con fuentes,
redacción) → 6 Diseño (fotos de stock, imprimibles, HTML/PDF/Word) → Kit de marketing.
¿Apurado? Usá **⚡ Piloto automático** después del paso 3.""")
    st.stop()

need(P(), "Primero creá o abrí un proyecto en 🏠 Proyectos.")
p = P()

# ---------------- 1 · Producto ----------------
if step == STEPS[1]:
    st.header("1 · Elegí el tipo de producto")
    cols = st.columns(3)
    for col, (k, v) in zip(cols, PRODUCT_TYPES.items()):
        with col.container(border=True):
            st.subheader(v["label"])
            st.write(v["desc"])
            st.caption(f"💲 {v['price']}  ·  ⏱ {v['time']}")
            if st.button("Elegir" if p["product_type"] != k else "✓ Elegido", key=f"pt_{k}",
                         type="primary" if p["product_type"] == k else "secondary"):
                p["product_type"] = k
                save()
                st.rerun()
    st.info("Estrategia sugerida (escalera de valor): plantilla de 9 USD como gancho → ebook de 17–27 USD → mini curso de 47+ USD como upsell.")

# ---------------- 2 · Nicho ----------------
elif step == STEPS[2]:
    st.header("2 · Elegí un nicho ganador")
    keys = list(NICHES)
    p["niche"] = st.selectbox("Nicho", keys, index=keys.index(p["niche"]) if p["niche"] in keys else 0,
                              format_func=NICHES.get)
    p["country"] = st.selectbox("País objetivo", list(COUNTRIES.values()),
                                index=list(COUNTRIES.values()).index(p.get("country", "AR")),
                                format_func=lambda c: next(k for k, v in COUNTRIES.items() if v == c))
    save()
    if st.button("🔎 Sugerir 10 sub-nichos con IA (busca en la web)", type="primary"):
        ideas = run_ai("Investigando el mercado…", pipeline.niche_ideas, p)
        if ideas:
            st.session_state.ideas = ideas
    ideas = st.session_state.get("ideas")
    if ideas:
        for i, idea in enumerate(ideas):
            with st.container(border=True):
                a, b = st.columns([4, 1])
                a.markdown(f"**{idea.get('titulo')}** — {idea.get('promesa', '')}\n\n"
                           f"Público: {idea.get('publico', '')} · Precio: {idea.get('precio_sugerido', '')} · "
                           f"Competencia: {idea.get('competencia', '')}\n\n_{idea.get('por_que', '')}_\n\n"
                           f"Keywords: `{'`, `'.join(idea.get('keywords', []))}`")
                if b.button("Usar este", key=f"idea{i}"):
                    p["subniche"] = idea.get("titulo", "")
                    p["keywords"] = idea.get("keywords", [])
                    p["keyword"] = (p["keywords"] or [p["subniche"]])[0]
                    save()
                    st.success("Guardado. Seguí con 3 · Validación.")
    st.subheader("…o definilo a mano")
    p["subniche"] = st.text_input("Sub-nicho / tema", p.get("subniche", ""))
    p["keyword"] = st.text_input("Palabra clave principal", p.get("keyword", ""))
    kws = st.text_input("Palabras clave secundarias (separadas por coma)", ", ".join(p.get("keywords", [])))
    p["keywords"] = [k.strip() for k in kws.split(",") if k.strip()]
    save()

# ---------------- 3 · Validación ----------------
elif step == STEPS[3]:
    st.header("3 · Validá la demanda")
    need(p.get("keyword"), "Definí la palabra clave en el paso 2.")
    v = p.setdefault("validation", {})
    kw, ctry = p["keyword"], p.get("country", "AR")
    st.write(f"Palabra clave: **{kw}** · País: **{ctry}**")
    with st.expander("🔗 Enlaces directos para verificar a mano", expanded=False):
        for name, url in validation.links(kw, ctry).items():
            st.markdown(f"- [{name}]({url})")

    st.subheader("Automático")
    c = st.columns(5)
    if c[0].button("Meta Ad Library (lector)"):
        with st.spinner("Abriendo la Biblioteca de anuncios…"):
            try:
                r = validation.meta_scrape(kw, ctry)
                v.update({k: r[k] for k in ("ads_total", "max_same_creative") if r.get(k) is not None})
                v["meta_detail"] = r
                st.success(f"Anuncios: {r['ads_total']} · máx. mismo creativo: {r['max_same_creative']}")
            except Exception as e:
                st.warning(f"No se pudo leer automáticamente ({type(e).__name__}). Usá el enlace y cargalo abajo.")
    if c[1].button("Meta API oficial"):
        r = validation.meta_api(kw, [ctry if ctry != "ALL" else "ES"])
        if r.get("ok"):
            v.update({"ads_total": r["ads_total"], "max_same_creative": r["max_same_creative"]})
            st.success(f"Anuncios: {r['ads_total']} · máx. mismo creativo: {r['max_same_creative']}")
        else:
            st.warning(r["error"])
    if c[2].button("Google Trends"):
        with st.spinner("Consultando Google Trends…"):
            r = validation.google_trends(kw, ctry)
        if r.get("ok"):
            v["trends_avg"] = r["trends_avg"]
            if r["trends_series"]:
                st.line_chart(r["trends_series"])
        else:
            st.warning(r["error"])
    if c[3].button("Volumen Google"):
        r = validation.google_volume([kw] + p.get("keywords", []), ctry)
        if r.get("ok"):
            v["google_weekly"] = r["google_weekly"]
            st.dataframe(pd.DataFrame(r["volumes_month"].items(), columns=["keyword", "búsquedas/mes"]))
        else:
            st.warning(r["error"] + " — cargalo a mano (Keyword Planner).")
    if c[4].button("Escaneo de mercado IA", type="primary"):
        res = run_ai("Claude está investigando competencia y demanda…", pipeline.market_scan, p, stream=True)
        if res:
            v["market_scan"], v["market_sources"] = res
    save()

    st.subheader("Números (editá o completá a mano)")
    m = st.columns(5)
    labels = [("max_same_creative", "Máx. anuncios mismo creativo"), ("ads_total", "Anuncios activos (keyword)"),
              ("google_weekly", "Búsquedas Google / semana"), ("trends_avg", "Google Trends (0–100)"),
              ("tiktok_weekly", "Búsquedas TikTok / semana")]
    for col, (f, lab) in zip(m, labels):
        cur = v.get(f)
        v[f] = col.number_input(lab, min_value=0, value=None if cur is None else int(cur),
                                placeholder="sin dato", key=f"v_{f}_{cur}")
    sc = validation.score(v)
    v["verdict"] = sc["verdict"]
    save()
    df = pd.DataFrame(sc["rows"])
    df["ok"] = df["ok"].map({True: "✅", False: "❌", None: "—"})
    st.dataframe(df, hide_index=True, width="stretch")
    color = {"VALIDADO": "success", "DUDOSO": "warning"}.get(sc["verdict"], "error")
    getattr(st, color)(f"Veredicto: **{sc['verdict']}** ({sc['passed']}/{sc['known']} criterios). "
                       f"Regla de oro: un creativo con >{THRESHOLDS['ads_same_creative']} anuncios activos = alguien está ganando dinero.")
    if v.get("market_scan"):
        with st.expander("Escaneo de mercado (IA con fuentes)", expanded=True):
            st.markdown(v["market_scan"])
            for i, s in enumerate(v.get("market_sources", []), 1):
                st.caption(f"[{i}] [{s['title']}]({s['url']})")

# ---------------- 4 · Persona ----------------
elif step == STEPS[4]:
    st.header("4 · User persona y pain points")
    need(p.get("keyword"), "Completá el paso 2.")
    if st.button("🧠 Generar user persona (investiga foros, reseñas y redes)", type="primary"):
        res = run_ai("Investigando cómo habla y qué sufre tu cliente…", pipeline.persona, p)
        if res:
            p["persona"], p["persona_sources"] = res
            save()
    per = p.get("persona")
    if per:
        a, b = st.columns([1, 2])
        with a.container(border=True):
            st.subheader(per.get("nombre", ""))
            st.write(f"{per.get('edad', '')} · {per.get('ocupacion', '')}")
            st.write(per.get("situacion", ""))
            st.markdown(f"**Objetivo:** {per.get('objetivo_principal', '')}")
            tr = per.get("transformacion", {})
            st.markdown(f"**Antes:** {tr.get('antes', '')}\n\n**Después:** {tr.get('despues', '')}")
        with b:
            st.markdown("#### Pain points")
            for pp in sorted(per.get("pain_points", []), key=lambda x: -int(x.get("intensidad", 0) or 0)):
                st.markdown(f"{'🔥' * int(pp.get('intensidad', 1) or 1)} **{pp.get('dolor')}** — _“{pp.get('como_lo_dice')}”_")
            st.markdown("#### Objeciones")
            for o in per.get("objeciones_de_compra", []):
                st.markdown(f"- **{o.get('objecion')}** → {o.get('respuesta')}")
            st.markdown("#### Ángulos para anuncios")
            for o in per.get("angulos_publicitarios", []):
                st.markdown(f"- **{o.get('angulo')}**: “{o.get('hook')}”")
        with st.expander("Editar persona (JSON)"):
            txt = st.text_area("JSON", json.dumps(per, ensure_ascii=False, indent=2), height=400)
            if st.button("Guardar cambios"):
                try:
                    p["persona"] = json.loads(txt)
                    save()
                    st.success("Guardado.")
                except json.JSONDecodeError as e:
                    st.error(f"JSON inválido: {e}")
        for i, s in enumerate(p.get("persona_sources", []), 1):
            st.caption(f"[{i}] [{s['title']}]({s['url']})")

# ---------------- 5 · Contenido ----------------
elif step == STEPS[5]:
    st.header("5 · Contenido")
    need(p.get("persona"), "Generá el user persona en el paso 4 (es la base del contenido).")
    s = p.setdefault("settings", {})
    a, b = st.columns(2)
    s["tone"] = a.selectbox("Tono", list(TONES), index=list(TONES).index(s.get("tone", list(TONES)[0])))
    s["dialect"] = b.selectbox("Idioma", list(DIALECTS), index=list(DIALECTS).index(s.get("dialect", list(DIALECTS)[0])))
    save()

    st.subheader("Índice")
    extra = st.text_input("Temas que querés incluir sí o sí (opcional)")
    if st.button("📑 Generar índice" if not p.get("outline") else "📑 Regenerar índice", type="primary"):
        o = run_ai("Diseñando el índice…", pipeline.outline, p, extra)
        if o:
            p["outline"], p["sections"] = o, {}
            save()
    o = p.get("outline")
    need(o, "Generá el índice para continuar.")
    o["titulo"] = st.text_input("Título", o.get("titulo", ""))
    o["subtitulo"] = st.text_input("Subtítulo", o.get("subtitulo", ""))
    o["promesa"] = st.text_input("Promesa", o.get("promesa", ""))
    df = pd.DataFrame([{"titulo": x["titulo"], "objetivo": x.get("objetivo", ""),
                        "temas": "; ".join(x.get("temas", [])), "imprimible": x.get("imprimible", ""),
                        "palabras": x.get("palabras", 1500)} for x in o["secciones"]])
    ed = st.data_editor(df, num_rows="dynamic", width="stretch", key="outline_ed")
    if st.button("Guardar índice"):
        old = o["secciones"]
        o["secciones"] = [{**(old[i] if i < len(old) else {}), "id": f"s{i+1}", "titulo": r.titulo,
                           "objetivo": r.objetivo, "temas": [t.strip() for t in str(r.temas).split(";") if t.strip()],
                           "imprimible": r.imprimible, "palabras": int(r.palabras or 1500)}
                          for i, r in enumerate(ed.itertuples()) if str(r.titulo).strip()]
        save()
        st.success("Índice guardado.")
    save()

    st.subheader("Desarrollo sección por sección")
    secs = p.setdefault("sections", {})
    done = sum(1 for x in o["secciones"] if secs.get(x["id"], {}).get("text"))
    st.progress(done / max(len(o["secciones"]), 1), f"{done}/{len(o['secciones'])} redactadas")
    use_web = st.toggle("Investigar en la web con fuentes antes de redactar", value=True)
    if st.button(f"✍️ Redactar todas las pendientes ({len(o['secciones']) - done})"):
        for x in o["secciones"]:
            d = secs.setdefault(x["id"], {})
            if d.get("text"):
                continue
            if use_web:
                r = run_ai(f"Investigando: {x['titulo']}", pipeline.research, p, x, x.get("temas", []))
                if r:
                    d["notes"], d["sources"] = r
            t = run_ai(f"Redactando: {x['titulo']}", pipeline.write_section, p, x, d.get("notes", ""), d.get("sources"), stream=True)
            if t:
                d["text"] = t
                save()
        st.rerun()

    for x in o["secciones"]:
        d = secs.setdefault(x["id"], {})
        with st.expander(("✅ " if d.get("text") else "⬜ ") + x["titulo"]):
            opts = x.get("temas", [])
            chosen = st.multiselect("Temas a investigar", opts, default=opts, key=f"t_{x['id']}")
            custom = st.text_input("Agregar temas (separados por ;)", key=f"c_{x['id']}")
            topics = chosen + [t.strip() for t in custom.split(";") if t.strip()]
            c1, c2 = st.columns(2)
            if c1.button("🔎 Investigar con fuentes", key=f"r_{x['id']}"):
                r = run_ai("Buscando en la web…", pipeline.research, p, x, topics, stream=True)
                if r:
                    d["notes"], d["sources"] = r
                    save()
            if c2.button("✍️ Redactar", key=f"w_{x['id']}", type="primary"):
                t = run_ai("Redactando…", pipeline.write_section, p, x, d.get("notes", ""), d.get("sources"), stream=True)
                if t:
                    d["text"] = t
                    save()
            if d.get("notes"):
                with st.popover("Ver investigación y fuentes"):
                    st.markdown(d["notes"])
                    for i, s_ in enumerate(d.get("sources", []), 1):
                        st.caption(f"[{i}] [{s_['title']}]({s_['url']})")
            if d.get("text"):
                new = st.text_area("Texto (editable, Markdown)", d["text"], height=420, key=f"x_{x['id']}")
                if new != d["text"]:
                    d["text"] = new
                    save()

# ---------------- 6 · Diseño ----------------
elif step == STEPS[6]:
    st.header("6 · Diseño y exportación")
    need(p.get("outline") and p.get("sections"), "Redactá el contenido en el paso 5.")
    d = p.setdefault("design", {})
    a, b, c = st.columns(3)
    d["theme"] = a.selectbox("Estilo", list(THEMES), format_func=lambda k: THEMES[k]["label"],
                             index=list(THEMES).index(d.get("theme", "fresco")))
    d["page_size"] = b.selectbox("Tamaño", list(PAGE_SIZES.values()),
                                 index=list(PAGE_SIZES.values()).index(d.get("page_size", "A4")))
    d["author"] = c.text_input("Autor / marca", d.get("author", ""))
    d["kicker"] = a.text_input("Etiqueta de portada", d.get("kicker", "Guía práctica"))
    default_disc = ("Este contenido es informativo y no reemplaza la consulta con un profesional de la salud."
                    if p.get("niche") == "salud" else "")
    d["disclaimer"] = b.text_area("Aviso legal", d.get("disclaimer", default_disc), height=80)
    save()

    st.subheader("Fotos de stock")
    if not images.available():
        st.info("Agregá UNSPLASH_ACCESS_KEY o PEXELS_API_KEY (gratis) en .env para fotos automáticas. Sin clave, la portada usa un diseño gráfico.")
    else:
        q = st.text_input("Buscar foto de portada (en inglés funciona mejor)", d.get("cover_query", p.get("keyword", "")))
        if st.button("Buscar"):
            d["cover_query"] = q
            st.session_state.cover_opts = images.search(q, 8, "portrait")
        opts = st.session_state.get("cover_opts", [])
        if opts:
            cols = st.columns(4)
            for i, ph in enumerate(opts):
                cols[i % 4].image(ph["thumb"])
                if cols[i % 4].button("Usar", key=f"cv{i}"):
                    d["cover"] = images.download(ph, storage.project_dir(p) / "img")
                    storage.sync_file(p, d["cover"]["path"])
                    save()
        if st.button("Descargar fotos de los capítulos (bloques :::foto)"):
            with st.spinner("Descargando…"):
                render.resolve_photos(p)
            save()
            st.success(f"{len(d.get('photos', {}))} fotos listas.")

    st.subheader("Exportar")
    e1, e2, e3 = st.columns(3)
    if e1.button("🌐 HTML", type="primary"):
        st.session_state.out_html = str(render.export_html(p))
    if e2.button("📄 PDF"):
        with st.spinner("Generando PDF…"):
            try:
                st.session_state.out_pdf = str(render.export_pdf(p))
            except Exception as ex:
                st.error(f"No se pudo generar el PDF ({ex}). Instalá: pip install playwright && playwright install chromium — o abrí el HTML y usá Imprimir → Guardar como PDF.")
    if e3.button("📝 Word / Google Docs"):
        st.session_state.out_docx = str(render.export_docx(p))
    for k, mime in (("out_html", "text/html"), ("out_pdf", "application/pdf"),
                    ("out_docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")):
        path = st.session_state.get(k)
        if path:
            with open(path, "rb") as fh:
                st.download_button(f"Descargar {path.rsplit('/', 1)[-1]}", fh.read(), path.rsplit("/", 1)[-1], mime, key=f"dl_{k}")
    st.caption("Tip: el .docx se abre en Google Docs (Archivo → Abrir → Subir) para editar en equipo.")
    if st.toggle("Vista previa"):
        components.html(render.build_html(p), height=900, scrolling=True)

# ---------------- Marketing ----------------
elif step == STEPS[7]:
    st.header("Kit de marketing y lanzamiento")
    need(p.get("outline"), "Generá el índice primero.")
    if st.button("🚀 Generar kit (oferta, página de venta, hooks, guiones, emails)", type="primary"):
        t = run_ai("Escribiendo el kit…", pipeline.marketing_kit, p, stream=True)
        if t:
            p["marketing"] = t
            save()
    if p.get("marketing"):
        st.markdown(p["marketing"])
        st.download_button("Descargar .md", p["marketing"], f"{p['slug']}-marketing.md")

# ---------------- Piloto automático ----------------
elif step == STEPS[8]:
    st.header("⚡ Piloto automático")
    st.write("Genera persona → índice → investigación + redacción de cada sección → fotos → HTML, PDF y Word, sin pausas.")
    need(p.get("keyword"), "Definí al menos el nicho y la palabra clave (paso 2). Recomendado: validar antes (paso 3).")
    p.setdefault("settings", {}).setdefault("tone", list(TONES)[0])
    p["settings"].setdefault("dialect", list(DIALECTS)[0])
    web = st.toggle("Investigar cada sección en la web (más lento, con fuentes)", value=True)
    mk = st.toggle("Generar también el kit de marketing", value=True)
    if st.button("Arrancar", type="primary"):
        log = st.status("Trabajando…", expanded=True)
        if not p.get("persona"):
            log.write("🧠 User persona…")
            r = run_ai("Persona", pipeline.persona, p)
            if not r:
                st.stop()
            p["persona"], p["persona_sources"] = r
            save()
        if not p.get("outline"):
            log.write("📑 Índice…")
            o = run_ai("Índice", pipeline.outline, p)
            if not o:
                st.stop()
            p["outline"], p["sections"] = o, {}
            save()
        for x in p["outline"]["secciones"]:
            d = p["sections"].setdefault(x["id"], {})
            if d.get("text"):
                continue
            if web:
                log.write(f"🔎 {x['titulo']}")
                r = run_ai("Investigando", pipeline.research, p, x, x.get("temas", []))
                if r:
                    d["notes"], d["sources"] = r
            log.write(f"✍️ {x['titulo']}")
            t = run_ai("Redactando", pipeline.write_section, p, x, d.get("notes", ""), d.get("sources"))
            if t:
                d["text"] = t
                save()
        if mk and not p.get("marketing"):
            log.write("🚀 Kit de marketing…")
            p["marketing"] = run_ai("Marketing", pipeline.marketing_kit, p) or ""
        log.write("🖼 Fotos y exportación…")
        render.resolve_photos(p)
        save()
        st.session_state.out_html = str(render.export_html(p))
        st.session_state.out_docx = str(render.export_docx(p))
        try:
            st.session_state.out_pdf = str(render.export_pdf(p))
        except Exception as ex:
            log.write(f"PDF no disponible: {ex}")
        log.update(label="¡Listo! Descargalo en 6 · Diseño y exportación", state="complete")
