"""A fresh macOS text target can resolve an unknown space, never a submission."""

import asyncio
import json

import pytest

from freefall.providers.fake import FakeProvider
from freefall.server.dispatch import completed_open_and_type, typing_field
from brain_host import as_brain_host
from test_elements import FIELD, client, payload
from test_server import frame, send


async def run(monkeypatch, *, role="AXTextArea", app="Terminal", text="echo hello", stale=False,
              capability=True, enter=False, title="", request_enter=False):
    as_brain_host(monkeypatch, "macos")
    commands = [f'open "{app}"', "wait 500", f'type "{text}"']
    if enter:
        commands.append("press return")
    planner = FakeProvider(script=["\n".join(commands + ['done "typed"', ""])])
    monkeypatch.setattr("freefall.server.session.get_provider", lambda *_: planner)
    ran, queries, asked = [], [], []
    async with client(platform="macos", target=app) as (ws, session):
        if capability:
            session.capabilities.add("ax.typing-focus")
        task = f"Open {app} and type {text}" + (" and press Return" if request_enter else "")
        await send(ws, "input.text.append", text=task)
        last = None
        async with asyncio.timeout(8):
            while True:
                evt = json.loads(await ws.recv())
                kind, data = evt["type"], evt["data"]
                if kind == "computer.commands":
                    for c in data["cmds"]:
                        ran.append(c["line"])
                        last = c["cmd_id"]
                        await send(ws, "computer.command.results", results=[dict(cmd_id=last, at=1, ok=True)])
                        await ws.send(frame(seq=17 + len(ran)))
                elif kind == "ax.query":
                    queries.append(data)
                    assert ran == commands[:2]
                    await send(ws, "ax.result", query_id=data["query_id"], typing_for=data["typing_for"],
                               after_cmd="c_0" if stale else last, elements=[], role=role, title=title)
                elif kind == "confirm.request":
                    asked.append(data["summary"])
                    await send(ws, "confirm.reply", confirm_id=data["confirm_id"], approved=False)
                elif kind == "error" and data.get("code") != "stopped":
                    raise AssertionError(data)
                elif kind == "task.updated" and data["state"] in ("stopped", "done", "failed"):
                    return ran, queries, asked, data


@pytest.mark.parametrize(("app", "text"), [("Terminal", "echo hello"), ("TextEdit", "hello -world")])
def test_words_after_launch(monkeypatch, app, text):
    ran, queries, asked, _ = asyncio.run(run(monkeypatch, app=app, text=text))
    assert ran[:3] == [f'open "{app}"', "wait 500", f'type "{text}"']
    assert len(queries) == 1 and not asked


@pytest.mark.parametrize("options", [
    {"role": "AXButton"}, {"role": "AXSecureTextField"}, {"stale": True}, {"capability": False},
])
def test_cannot_replace_unknown_focus_with_an_unverified_target(monkeypatch, options):
    ran, _, asked, task = asyncio.run(run(monkeypatch, **options))
    assert ran == ['open "Terminal"', "wait 500"]
    assert len(asked) == 1 and "focused element is unknown" in asked[0]
    assert "Typing stopped" in str(task)


def test_terminal_return_still_requires_approval(monkeypatch):
    ran, queries, asked, _ = asyncio.run(run(monkeypatch, enter=True, request_enter=True))
    assert 'type "echo hello"' in ran and "press return" not in ran
    assert len(queries) == 1 and len(asked) == 1


def test_unrequested_return_after_literal_typing_is_discarded(monkeypatch):
    ran, _, asked, result = asyncio.run(run(monkeypatch, enter=True))
    assert ran == ['open "Terminal"', "wait 500", 'type "echo hello"']
    assert not asked and result["state"] == "done"


def test_literal_completion_requires_the_requested_target_and_exact_text():
    task = 'Open Terminal and type "echo Hello"'
    assert completed_open_and_type(task, "Terminal", "echo Hello")
    assert not completed_open_and_type(task, "TextEdit", "echo Hello")
    assert not completed_open_and_type(task, "Terminal", "echo hello")
    assert not completed_open_and_type(task + " and run it", "Terminal", "echo Hello")


def test_dangerous_text_is_never_reassessed(monkeypatch):
    ran, queries, _, _ = asyncio.run(run(monkeypatch, text="sudo reboot"))
    assert 'type "sudo reboot"' not in ran and not queries


def test_reports_are_bound_to_one_specific_command():
    data = {"role": "AXTextArea", "typing_for": "c_3", "after_cmd": "c_2", "value": "private"}
    assert typing_field(data, "c_3", "c_2") == {"role": "AXTextArea"}
    assert typing_field(data, "c_4", "c_2") is None
    assert typing_field(data, "c_3", "c_1") is None
    assert typing_field(None, "c_3", "c_2") is None


def test_duplicate_insert_after_a_success_is_not_posted_or_submitted(monkeypatch):
    as_brain_host(monkeypatch, "macos")
    line = 'type #1 "hello -world"'
    planner = FakeProvider(script=[line + "\n", line + "\npress return\n", 'done "typed"\n'])
    monkeypatch.setattr("freefall.server.session.get_provider", lambda *_: planner)

    async def check():
        ran = []
        async with client(platform="macos") as (ws, _):
            await send(ws, "ax.elements", **payload(FIELD))
            await send(ws, "input.text.append", text="write hello -world")
            async with asyncio.timeout(8):
                while True:
                    event = json.loads(await ws.recv())
                    kind, data = event["type"], event["data"]
                    assert kind not in ("error", "confirm.request"), (data, ran)
                    if kind == "computer.commands":
                        for c in data["cmds"]:
                            ran.append(c["line"])
                            await send(ws, "computer.command.results", results=[dict(cmd_id=c["cmd_id"], at=1, ok=True)])
                            if c["line"] == line:
                                await ws.send(frame(seq=18))
                                await send(ws, "ax.elements", **payload(dict(FIELD, value="hello -world"), table="t2", seq=18))
                    elif kind == "task.updated" and data["state"] == "done":
                        assert ran == [line, 'done "typed"']
                        return

    asyncio.run(check())
