"""Paso 6: diseño y exportación -> HTML autónomo, PDF (Chromium) y DOCX (Word / Google Docs)."""
import base64
import html
import re
from pathlib import Path

import markdown as md
from jinja2 import Environment, FileSystemLoader

from . import images
from .config import ROOT, THEMES
from .storage import project_dir, sync_file

BLOCK_RE = re.compile(r"^:::(\w+)[ \t]*(.*?)[ \t]*\n(.*?)^:::[ \t]*$", re.M | re.S)
FOTO_RE = re.compile(r"^:::foto[ \t]+(.+?)[ \t]*$", re.M)
CITE_RE = re.compile(r"\[(\d+)\]")


# ---------------- utilidades ----------------
def _data_uri(path: str | None) -> str:
    if not path or not Path(path).exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(Path(path).read_bytes()).decode()


def _md(text: str) -> str:
    return md.markdown(text, extensions=["extra", "sane_lists"])


def resolve_photos(p: dict, with_cover: bool = True) -> None:
    """Busca y descarga las fotos pedidas en los bloques :::foto y la portada."""
    d = p.setdefault("design", {})
    photos = d.setdefault("photos", {})
    folder = project_dir(p) / "img"
    if not images.available():
        return
    queries = set()
    for sec in p.get("sections", {}).values():
        queries.update(q.strip() for q in FOTO_RE.findall(sec.get("text", "")))
    for q in queries - set(photos):
        ph = images.first(q, folder)
        if ph:
            photos[q] = ph
            sync_file(p, Path(ph["path"]))
    if with_cover and not d.get("cover"):
        q = d.get("cover_query") or p.get("keyword") or p.get("subniche") or "book"
        d["cover"] = images.first(q, folder, orientation="portrait")
        if d["cover"]:
            sync_file(p, Path(d["cover"]["path"]))


def global_sources(p: dict) -> tuple[list[dict], dict]:
    """Une las fuentes de todas las secciones en una lista global y devuelve el mapeo."""
    allsrc, mapping = [], {}
    for sid, sec in p.get("sections", {}).items():
        m = {}
        for i, s in enumerate(sec.get("sources", []), 1):
            idx = next((k for k, g in enumerate(allsrc) if g["url"] == s["url"]), None)
            if idx is None:
                allsrc.append(s)
                idx = len(allsrc) - 1
            m[i] = idx + 1
        mapping[sid] = m
    return allsrc, mapping


# ---------------- bloques especiales -> HTML ----------------
def _block_html(kind: str, title: str, body: str, photos: dict) -> str:
    t = html.escape(title)
    lines = [re.sub(r"^\s*(?:[-*]|\d+[.)]|\[ ?\])\s*", "", l).strip() for l in body.strip().splitlines()]
    lines = [l for l in lines if l]
    if kind == "checklist":
        items = "".join(f"<li><span class='box'></span>{_inline(l)}</li>" for l in lines)
        return f"<div class='printable checklist'><h4>{t}</h4><ul>{items}</ul></div>"
    if kind == "worksheet":
        items = "".join(f"<div class='q'><p>{_inline(l)}</p><div class='lines'><i></i><i></i><i></i></div></div>" for l in lines)
        return f"<div class='printable worksheet'><h4>{t}</h4>{items}</div>"
    if kind == "tracker":
        parts = [x.strip() for x in title.split("|")]
        name, cols = parts[0], [c for c in parts[1:] if c] or ["Día", "Hecho", "Notas"]
        n = 10
        head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
        rows = "".join("<tr>" + "".join("<td></td>" for _ in cols) + "</tr>" for _ in range(n))
        return f"<div class='printable tracker'><h4>{html.escape(name)}</h4><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>"
    if kind in ("tip", "alerta", "nota"):
        return f"<aside class='callout {kind}'><strong>{t}</strong>{_md(body)}</aside>"
    if kind == "receta":
        return f"<div class='recipe'><h4>{t}</h4>{_md(body)}</div>"
    return _md(body)


def _inline(s: str) -> str:
    return md.markdown(s).removeprefix("<p>").removesuffix("</p>")


def section_html(text: str, photos: dict, cite_map: dict) -> str:
    def foto(m):
        ph = photos.get(m.group(1).strip())
        if not ph:
            return ""
        credit = html.escape(ph.get("credit", ""))
        return (f"\n\n<figure class='photo'><img src='{_data_uri(ph.get('path'))}' alt='{html.escape(ph.get('alt',''))}'>"
                f"<figcaption>{credit}</figcaption></figure>\n\n")

    text = FOTO_RE.sub(foto, text)
    text = BLOCK_RE.sub(lambda m: "\n\n" + _block_html(m.group(1).lower(), m.group(2), m.group(3), photos) + "\n\n", text)
    out = _md(text)
    return CITE_RE.sub(lambda m: f"<sup class='cite'>[{cite_map.get(int(m.group(1)), m.group(1))}]</sup>", out)


# ---------------- HTML completo ----------------
def build_html(p: dict) -> str:
    d = p.get("design", {})
    theme = THEMES.get(d.get("theme", "fresco"), THEMES["fresco"])
    o = p.get("outline") or {}
    allsrc, cmap = global_sources(p)
    photos = d.get("photos", {})
    secs = []
    for i, s in enumerate(o.get("secciones", []), 1):
        data = p.get("sections", {}).get(s["id"], {})
        if not data.get("text"):
            continue
        secs.append({"n": i, "title": s["titulo"], "objetivo": s.get("objetivo", ""),
                     "body": section_html(data["text"], photos, cmap.get(s["id"], {}))})
    credits = [ph for ph in [d.get("cover")] + list(photos.values()) if ph]
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    return env.get_template("ebook.html.j2").render(
        p=p, o=o, t=theme, d=d, secs=secs, sources=allsrc, credits=credits,
        cover=_data_uri((d.get("cover") or {}).get("path")),
        page_size=d.get("page_size", "A4"),
        unit_label={"ebook": "Capítulo", "plantillas": "Plantilla", "minicurso": "Video"}[p.get("product_type", "ebook")],
    )


def export_html(p: dict) -> Path:
    out = project_dir(p) / "salida" / f"{p['slug']}.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(build_html(p), encoding="utf-8")
    sync_file(p, out)
    return out


def export_pdf(p: dict) -> Path:
    from playwright.sync_api import sync_playwright
    from .config import key
    src = export_html(p)
    out = src.with_suffix(".pdf")
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=key("CHROMIUM_PATH") or None)
        page = b.new_page()
        page.goto(src.resolve().as_uri(), wait_until="networkidle", timeout=120000)
        page.evaluate("document.fonts.ready")
        page.pdf(path=str(out), print_background=True, prefer_css_page_size=True)
        b.close()
    sync_file(p, out)
    return out


# ---------------- DOCX (Word / Google Docs) ----------------
def export_docx(p: dict) -> Path:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    d = p.get("design", {})
    theme = THEMES.get(d.get("theme", "fresco"), THEMES["fresco"])
    color = RGBColor.from_string(theme["primary"].lstrip("#").upper())
    o = p.get("outline") or {}
    allsrc, cmap = global_sources(p)
    photos = d.get("photos", {})
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11.5)
    for lvl in (1, 2, 3):
        doc.styles[f"Heading {lvl}"].font.color.rgb = color

    def runs(par, text):
        for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
            if part.startswith("**") and part.endswith("**"):
                par.add_run(part[2:-2]).bold = True
            elif part.startswith("*") and part.endswith("*") and len(part) > 2:
                par.add_run(part[1:-1]).italic = True
            elif part:
                par.add_run(part)

    # portada
    cover = (d.get("cover") or {}).get("path")
    if cover and Path(cover).exists():
        doc.add_picture(cover, width=Cm(15))
    h = doc.add_heading(o.get("titulo", p["name"]), 0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if o.get("subtitulo"):
        doc.add_paragraph(o["subtitulo"]).alignment = WD_ALIGN_PARAGRAPH.CENTER
    if d.get("author"):
        doc.add_paragraph(d["author"]).alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()
    doc.add_heading("Índice", 1)
    for i, s in enumerate(o.get("secciones", []), 1):
        doc.add_paragraph(f"{i}. {s['titulo']}")
    doc.add_page_break()

    for i, s in enumerate(o.get("secciones", []), 1):
        text = p.get("sections", {}).get(s["id"], {}).get("text")
        if not text:
            continue
        m = cmap.get(s["id"], {})
        text = CITE_RE.sub(lambda x: f"[{m.get(int(x.group(1)), x.group(1))}]", text)
        doc.add_heading(f"{i}. {s['titulo']}", 1)
        block, table_rows = None, []
        for line in text.splitlines() + [""]:
            if table_rows and not line.strip().startswith("|"):
                rows = [r for r in table_rows if not re.match(r"^\|?\s*:?-{2,}", r.strip())]
                cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
                tb = doc.add_table(rows=len(cells), cols=max(len(c) for c in cells))
                tb.style = "Table Grid"
                for ri, r in enumerate(cells):
                    for ci, c in enumerate(r):
                        tb.cell(ri, ci).text = c.replace("**", "")
                table_rows = []
            fm = FOTO_RE.match(line)
            if fm:
                ph = photos.get(fm.group(1).strip())
                if ph and Path(ph["path"]).exists():
                    doc.add_picture(ph["path"], width=Cm(14))
                    doc.add_paragraph(ph.get("credit", "")).runs[0].font.size = Pt(8)
                continue
            bm = re.match(r"^:::(\w+)\s*(.*)$", line)
            if bm:
                block = bm.group(1).lower()
                title = bm.group(2)
                if block == "tracker":
                    parts = [x.strip() for x in title.split("|")]
                    doc.add_heading(parts[0], 3)
                    cols = [c for c in parts[1:] if c] or ["Día", "Hecho", "Notas"]
                    tb = doc.add_table(rows=11, cols=len(cols))
                    tb.style = "Table Grid"
                    for ci, c in enumerate(cols):
                        tb.cell(0, ci).text = c
                else:
                    doc.add_heading(("💡 " if block == "tip" else "⚠️ " if block == "alerta" else "") + title, 3)
                continue
            if line.strip() == ":::":
                block = None
                continue
            raw = line.strip()
            if not raw:
                continue
            if raw.startswith("|"):
                table_rows.append(raw)
                continue
            item = re.sub(r"^(?:[-*]|\d+[.)])\s+", "", raw)
            if block == "checklist":
                runs(doc.add_paragraph(), "☐  " + item)
            elif block == "worksheet":
                runs(doc.add_paragraph(), item)
                for _ in range(3):
                    doc.add_paragraph("_" * 80)
            elif raw.startswith("### "):
                doc.add_heading(raw[4:], 3)
            elif raw.startswith("## ") or raw.startswith("# "):
                doc.add_heading(raw.lstrip("# "), 2)
            elif re.match(r"^[-*]\s+", raw):
                runs(doc.add_paragraph(style="List Bullet"), item)
            elif re.match(r"^\d+[.)]\s+", raw):
                runs(doc.add_paragraph(style="List Number"), item)
            else:
                par = doc.add_paragraph()
                runs(par, raw)
                if block in ("tip", "alerta", "nota"):
                    par.paragraph_format.left_indent = Cm(0.8)
        doc.add_page_break()

    if allsrc:
        doc.add_heading("Fuentes", 1)
        for i, s in enumerate(allsrc, 1):
            doc.add_paragraph(f"[{i}] {s['title']} — {s['url']}")
    if d.get("disclaimer"):
        doc.add_heading("Aviso", 2)
        doc.add_paragraph(d["disclaimer"])
    out = project_dir(p) / "salida" / f"{p['slug']}.docx"
    out.parent.mkdir(exist_ok=True)
    doc.save(out)
    sync_file(p, out)
    return out
