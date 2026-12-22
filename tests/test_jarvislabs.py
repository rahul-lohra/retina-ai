"""JarvisLabs uses only a model server token, even over a local SSH tunnel."""

import asyncio
import base64
import io
import json

import httpx
import pytest
from PIL import Image
from test_firstrun import _send, _session

from freefall.cli import main, serve_notes
from freefall.brain.prompt import system_prompt
from freefall.config import Config, load_config
from freefall.jarvislabs import probe
from freefall.providers import _http, get_provider
from freefall.safety import egress

MODEL = "Qwen/Qwen3-VL-8B-Instruct"
SPEC = "jarvislabs:" + MODEL


def test_app_uses_exact_model_and_keeps_other_jobs_offline(tmp_path, monkeypatch):
    path = tmp_path / "config.toml"
    path.write_text('provider = "jarvislabs:old-id"\n')
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    cfg = load_config(path, app_provider=SPEC)
    serve_notes(cfg)
    assert (cfg.provider, cfg.decider, cfg.stt) == (SPEC, "local", "off")
    assert not egress.is_local("provider", SPEC, cfg)
    with pytest.raises(ValueError, match="not allowed"):
        egress.check("provider", SPEC, Config(provider="fake:demo"))


def test_only_the_active_jarvis_planner_describes_the_gpu():
    assert "JarvisLabs" not in system_prompt(provider="ollama:" + MODEL)
    other = system_prompt(provider="jarvislabs:custom-id", guide=True)
    assert "remote JarvisLabs GPU" in other and "Qwen" not in other and "custom-id" not in other


def test_tunnel_does_not_reuse_other_keys(monkeypatch):
    for env in ("OPENAI_COMPATIBLE_API_KEY", "OPENAI_API_KEY", "JL_API_KEY"):
        monkeypatch.setenv(env, "other-token")
    monkeypatch.delenv("JARVISLABS_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("FREEFALL_JARVISLABS_BASE_URL", raising=False)
    provider = get_provider(SPEC)
    assert provider.base_url == "http://127.0.0.1:18000/v1"
    assert "authorization" not in provider.headers()


@pytest.mark.parametrize("url", [
    "http://remote.example/v1", "https://user:pw@remote.example/v1",
    "https://remote.example/v1?token=key", "https://remote.example/v1#token", "https://remote.example/chat",
])
def test_bad_endpoint(url, monkeypatch):
    monkeypatch.setenv("FREEFALL_ALLOW_CLEARTEXT_BASE_URL", "1")
    monkeypatch.setenv("FREEFALL_JARVISLABS_BASE_URL", url)
    with pytest.raises(ValueError):
        get_provider(SPEC)


def stream(text):
    events = [json.dumps({"choices": [{"delta": {"content": part}}]}) for part in (text[:2], text[2:])]
    return httpx.Response(200, text="".join("data: " + s + "\n\n" for s in events + ["[DONE]"]))


def mock_gpu(monkeypatch, handler):
    monkeypatch.setenv("FREEFALL_JARVISLABS_BASE_URL", "https://gpu.example/router/v1/")
    monkeypatch.setenv("JARVISLABS_MODEL_API_KEY", "gpu-token")
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))


def test_model_discovery_and_synthetic_vision_probe(monkeypatch, capsys):
    def handler(request):
        assert request.headers["authorization"] == "Bearer gpu-token"
        if request.method == "GET":
            assert request.url.path == "/router/v1/models"
            return httpx.Response(200, json={"data": [{"id": MODEL}, {"id": MODEL}, {}, {"id": "bad\nid"}]})
        assert request.url.path == "/router/v1/chat/completions"
        payload = json.loads(request.content)
        assert payload["model"] == MODEL and payload["stream"] is True
        uri = payload["messages"][0]["content"][0]["image_url"]["url"]
        with Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))) as img:
            assert img.size == (224, 224)
            rgb = tuple(v > 100 for v in img.getpixel((0, 0)))
        return stream({(1, 0, 0): "red", (0, 1, 0): "green", (0, 0, 1): "blue", (1, 1, 0): "yellow"}[rgb])

    mock_gpu(monkeypatch, handler)
    assert main(["jarvislabs"]) == 0
    assert json.loads(capsys.readouterr().out) == {"models": [MODEL]}
    assert main(["jarvislabs", "--model", MODEL]) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True}


@pytest.mark.parametrize("status", [401, 403, 404, 422, 503])
def test_server_errors_are_not_echoed(monkeypatch, status):
    mock_gpu(monkeypatch, lambda _: httpx.Response(status, text="gpu-token"))
    for model in (None, MODEL):
        result = asyncio.run(probe(model))
        assert "error" in result and "gpu-token" not in result["error"]


def test_incorrect_visual_answer_is_not_success(monkeypatch):
    mock_gpu(monkeypatch, lambda _: stream("purple"))
    assert "error" in asyncio.run(probe(MODEL))


def test_gpu_plans_a_dry_run_with_the_app_protocol(tmp_path, monkeypatch):
    seen = []

    def handler(request):
        payload = json.loads(request.content)
        assert payload["model"] == MODEL
        assert "Qwen3-VL-8B-Instruct on the remote JarvisLabs GPU" in payload["messages"][0]["content"]
        assert request.headers["authorization"] == "Bearer gpu-token"
        assert request.url.path == "/router/v1/chat/completions"
        seen.append(payload)
        return stream('click 150 160\ndone "Finished"\n')

    mock_gpu(monkeypatch, handler)

    async def run():
        cfg = Config(provider=SPEC, decider="local", stt="off", data_dir=str(tmp_path / "data"))
        try:
            async with _session(cfg, "dry-run") as (ws, _):
                await _send(ws, "input.text.append", text="Select the purple button on this screen")
                async with asyncio.timeout(8):
                    while True:
                        event = json.loads(await ws.recv())
                        assert event["type"] != "error", event
                        if event["type"] == "computer.commands":
                            for cmd in event["data"]["cmds"]:
                                if cmd["line"].startswith("click"):
                                    # Qwen's 0..1000 coordinates on the 1280 x 800 test frame.
                                    assert cmd["line"] == "click 192 128 left"
                                await _send(ws, "computer.command.results", results=[dict(cmd_id=cmd["cmd_id"], at=1, ok=True)])
                        if event["type"] == "task.updated" and event["data"]["state"] == "done":
                            assert event["data"]["planner"] == SPEC
                            break
        finally:
            await _http.aclose_all()

    asyncio.run(run())
    assert "data:image/jpeg;base64," in json.dumps(seen)


def test_instant_shortcut_has_no_model_reply(monkeypatch):
    mock_gpu(monkeypatch, lambda _: pytest.fail("shortcut contacted the GPU"))

    async def run():
        async with _session(Config(provider=SPEC, decider="local"), "dry-run") as (ws, _):
            await _send(ws, "input.text.append", text="scroll down")
            async with asyncio.timeout(5):
                while True:
                    event = json.loads(await ws.recv())
                    if event["type"] == "task.updated":
                        assert event["data"]["planner"] == "instant"
                        return

    asyncio.run(run())
