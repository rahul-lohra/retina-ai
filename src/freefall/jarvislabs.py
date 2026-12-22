"""Check the same streaming vision API the app uses, without opening a session."""

from __future__ import annotations

import asyncio
import io
import random
import re

import httpx
from PIL import Image

from .config import Config
from .providers import Frame, Message, ProviderError, get_provider
from .providers import _http


def _http_error(status: int | None) -> str:
    if status in (401, 403):
        return "The server refused the model token. Check the token configured on your GPU."
    if status == 404:
        return "Check the /v1 base URL and served model ID."
    if status in (400, 422):
        return "The server rejected the request. Check that the model accepts images and supports chat."
    if status and 300 <= status < 400:
        return "The server redirected the request. Use its direct API address."
    return f"Model server returned HTTP {status}." if status else "The server did not return a usable stream."


async def probe(model: str | None) -> dict:
    """Only return model IDs and fixed messages. Never echo server errors or keys."""
    try:
        async with asyncio.timeout(45):
            provider = get_provider("jarvislabs:" + (model or "list"), Config())
            if model is None:
                url = provider.base_url
                r = await _http.client(url).get(url + "/models", headers=provider.headers(), timeout=10)
                if r.status_code != 200:
                    return {"error": _http_error(r.status_code)}
                rows = r.json().get("data", [])
                models = [
                    row["id"] for row in rows if isinstance(row, dict)
                    and isinstance(row.get("id"), str) and re.fullmatch(r"[\w./:@+-]{1,240}", row["id"])
                ]
                if models:
                    return {"models": list(dict.fromkeys(models))[:100]}
                return {"error": "No models listed. Start a vision model or enter its ID manually."}

            color = random.choice(("red", "green", "blue", "yellow"))
            buffer = io.BytesIO()
            Image.new("RGB", (224, 224), color).save(buffer, "JPEG")
            frame = Frame(buffer.getvalue(), 224, 224, 0)
            question = Message("user", "What color fills this image? Answer with one English word.")
            reply = "".join([s async for s in provider.stream([question], images=[frame], max_tokens=96)])
            if not reply.strip():
                return {"error": "No text streamed. Check that the server supports streaming Chat Completions."}
            if reply.strip().strip(".*!").lower() != color:
                return {"error": "Connected, but the model failed the color test. Try a vision instruct model."}
            return {"ok": True}
    except ProviderError as exc:
        return {"error": _http_error(exc.status)}
    except (TimeoutError, httpx.TimeoutException):
        return {"error": "Timed out. Check the GPU, tunnel and model loading status."}
    except httpx.HTTPError:
        return {"error": "Cannot reach the model. Check the server, SSH tunnel or HTTPS address."}
    except (ValueError, TypeError, AttributeError):
        return {"error": "Check the /v1 URL. The server must return OpenAI-compatible data."}
    finally:
        await _http.aclose_all()
