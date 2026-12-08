# 📘 Ebook OS

Sistema para crear productos digitales low-ticket (ebooks, packs de plantillas y mini cursos)
de punta a punta: idea → validación → user persona → contenido investigado con fuentes →
diseño con fotos e imprimibles → PDF / HTML / Word → kit de marketing.

## Instalación (una sola vez)

Necesitás Python 3.10+.

```bash
cd ebook-os
pip install -r requirements.txt
playwright install chromium        # para PDF y para leer la Biblioteca de anuncios
cp .env.example .env               # completá las claves que quieras usar
```

Credencial de Claude (obligatoria): ejecutá `ant auth login` (inicio de sesión en el navegador, sin clave),
o pegá una `ANTHROPIC_API_KEY` de console.anthropic.com en `.env`.

## Uso

```bash
streamlit run app.py
```

Se abre en el navegador. Los proyectos se guardan solos en `proyectos/<nombre>/`
(`proyecto.json`, imágenes en `img/`, archivos finales en `salida/`).

## Los pasos

| Paso | Qué hace | Automatización |
|---|---|---|
| 1 · Producto | Ebook (17–47 USD), plantillas (9–27 USD) o mini curso (47–197 USD). Cambia la estructura: capítulos, plantillas o guiones de video + cuaderno. | — |
| 2 · Nicho | 8 nichos base. La IA busca en la web qué se está vendiendo y propone 10 sub-nichos con promesa, público, precio y keywords. | IA + web |
| 3 · Validación | Puntaje con tus reglas: >6 anuncios de un mismo creativo, >50 anuncios por keyword, >100 búsquedas/semana en Google, Google Trends y TikTok. Veredicto VALIDADO / DUDOSO / NO VALIDADO + escaneo de competencia con fuentes. | Ver abajo |
| 4 · User persona | Investiga foros, reseñas y redes: pain points con las frases textuales del cliente, objeciones, deseos, transformación y ángulos de anuncios. | IA + web |
| 5 · Contenido | Elegís tono e idioma (neutro, rioplatense, España, inglés). Índice editable → por cada sección elegís los temas a investigar → la IA investiga en la web con **citas [n]** → redacta. Todo editable. | IA + web |
| 6 · Diseño | 6 estilos, A4 o Carta, portada con foto de stock, fotos por capítulo, imprimibles (checklists, hojas de trabajo, trackers, recetas, consejos), página de fuentes y créditos. Exporta **HTML, PDF y Word** (el .docx se abre en Google Docs). | Automático |
| ➕ Marketing | Precio y oferta, order bump, upsell, página de venta, 10 hooks, 3 guiones UGC, textos de Meta Ads, descripción para Hotmart/Gumroad/Etsy, emails, prompts de portada. | IA |
| ⚡ Piloto automático | Después del paso 2–3: persona → índice → investigación y redacción de todo → fotos → exportación, con un clic. | Total |

### Sobre la validación (honestidad técnica)

- **Meta Ad Library**: botón "lector" abre la biblioteca pública y lee el total de anuncios y los grupos
  "N anuncios usan este contenido" (= mismo creativo). Depende del HTML de Meta, puede romperse si lo cambian;
  siempre está el enlace directo y la carga manual. La **API oficial** (`META_ACCESS_TOKEN`) solo devuelve
  anuncios comerciales entregados en la UE/Reino Unido.
- **Google**: Google Trends es gratis pero da interés **relativo** (0–100) y a veces bloquea (429).
  El volumen **absoluto** de búsquedas sale de DataForSEO (opcional, centavos por consulta) o del Keyword Planner a mano.
- **TikTok**: no hay API pública de volumen de búsqueda; el sistema te da el enlace a TikTok Creative Center
  y cargás el número.
- Los umbrales se cambian en `core/config.py` → `THRESHOLDS`.

## Versión online (Streamlit Cloud + Supabase)

1. share.streamlit.io → Create app → repo `bhoxar/ebook-os`, rama `main`, archivo `app.py`.
2. En **Secrets** pegá el contenido de `.streamlit/secrets.toml.example` con tus datos.
3. Con `SUPABASE_URL` y `SUPABASE_KEY`, cada proyecto (JSON, fotos, PDF, Word) se guarda en el bucket
   privado `ebook-os` de Supabase Storage, que se crea solo. Sin Supabase, el servidor gratuito borra los
   proyectos al reiniciarse (usá el botón 💾 de copia).
4. `APP_PASSWORD` protege la app para que nadie gaste tu saldo de Claude.

## Bloques que entiende el diseñador

Podés escribirlos a mano en cualquier sección:

```
:::checklist Antes de empezar
- tarea 1
- tarea 2
:::

:::worksheet Reflexión
¿Pregunta 1?
:::

:::tracker Registro semanal | Día | Peso | Agua
:::

:::tip Consejo
texto
:::

:::alerta Importante
texto
:::

:::receta Nombre
Porciones: 2 | Tiempo: 15 min
## Ingredientes
- ...
## Pasos
1. ...
:::

:::foto healthy breakfast
```

## Costos aproximados

Un ebook de 8 capítulos con investigación web: Opus 5.5 ≈ 2–4 USD; Sonnet 5.5 ≈ 1–2 USD;
Haiku 5.5 ≈ centavos (para borradores). Se elige en la barra lateral.

## Estructura

```
app.py              interfaz (Streamlit)
core/config.py      catálogos, umbrales, temas visuales
core/llm.py         Claude + búsqueda web + citas
core/pipeline.py    prompts de cada paso
core/validation.py  Meta Ad Library, Google, TikTok, puntaje
core/images.py      Unsplash / Pexels
core/cloud.py       respaldo en Supabase Storage
core/render.py      HTML, PDF, DOCX
templates/          plantilla visual del ebook
```
