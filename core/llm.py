"""Capa de IA: Claude con búsqueda web real y citas de fuentes."""
import json
import re
from typing import Callable, Optional

import anthropic

from .config import DEFAULT_MODEL

_client: Optional[anthropic.Anthropic] = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()  # usa ANTHROPIC_API_KEY o `ant auth login`
    return _client


class LLMError(RuntimeError):
    pass


def ask(
    prompt: str,
    system: str = "",
    *,
    web: bool = False,
    max_searches: int = 6,
    cite_inline: bool = True,
    model: str = DEFAULT_MODEL,
    effort: str = "medium",
    max_tokens: int = 32000,
    on_text: Optional[Callable[[str], None]] = None,
    sources: Optional[list] = None,
) -> tuple[str, list[dict]]:
    """Devuelve (texto, fuentes). Con web=True Claude busca en internet y cita.

    Si cite_inline=True, añade marcas [n] tras cada fragmento citado, numeradas
    sobre la lista `sources` (se reutiliza entre llamadas para una numeración común).
    """
    sources = sources if sources is not None else []
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": max_searches}] if web else []
    messages: list = [{"role": "user", "content": prompt}]
    parts: list[str] = []
    streamed = ""

    for _ in range(6):  # reanuda turnos pausados por búsquedas largas
        kwargs = dict(
            model=model, max_tokens=max_tokens, messages=messages,
            output_config={"effort": effort},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        )
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = tools
        try:
            with client().beta.messages.stream(**kwargs) as stream:
                for delta in stream.text_stream:
                    streamed += delta
                    if on_text:
                        on_text(streamed)
                msg = stream.get_final_message()
        except anthropic.AuthenticationError as e:
            raise LLMError("Falta la credencial de Anthropic: corré `ant auth login` o definí ANTHROPIC_API_KEY en .env") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Límite de uso alcanzado; esperá un minuto y reintentá.") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Error de la API ({e.status_code}): {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("No hay conexión con la API de Anthropic.") from e

        if msg.stop_reason == "refusal":
            raise LLMError("Claude rechazó esta solicitud. Reformulá el tema.")

        for block in msg.content:
            if block.type == "text":
                txt = block.text
                cites = getattr(block, "citations", None) or []
                if cite_inline and cites:
                    nums = []
                    for c in cites:
                        url = getattr(c, "url", None)
                        if not url:
                            continue
                        idx = next((i for i, s in enumerate(sources) if s["url"] == url), None)
                        if idx is None:
                            sources.append({"url": url, "title": getattr(c, "title", "") or url})
                            idx = len(sources) - 1
                        if idx + 1 not in nums:
                            nums.append(idx + 1)
                    if nums:
                        txt = txt.rstrip() + "".join(f"[{n}]" for n in nums) + (txt[len(txt.rstrip()):])
                elif cites:
                    for c in cites:
                        url = getattr(c, "url", None)
                        if url and all(s["url"] != url for s in sources):
                            sources.append({"url": url, "title": getattr(c, "title", "") or url})
                parts.append(txt)

        if msg.stop_reason == "pause_turn":
            messages = [messages[0], {"role": "assistant", "content": msg.content}]
            continue
        break

    return "".join(parts).strip(), sources


def ask_json(prompt: str, system: str = "", **kw):
    """Pide JSON y lo parsea de forma tolerante. Devuelve (objeto, fuentes)."""
    kw.setdefault("cite_inline", False)
    prompt += "\n\nRespondé ÚNICAMENTE con JSON válido (sin texto antes ni después, sin ```)."
    text, sources = ask(prompt, system, **kw)
    return parse_json(text), sources


def parse_json(text: str):
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (t.find("{"), t.find("[")) if i != -1]
    if not starts:
        raise LLMError("La respuesta no contenía JSON.")
    start = min(starts)
    end = max(t.rfind("}"), t.rfind("]"))
    try:
        return json.loads(t[start:end + 1])
    except json.JSONDecodeError as e:
        raise LLMError(f"No se pudo leer el JSON de la respuesta: {e}") from e
