"""Offline tests for the personal Mac launcher. No GPU, credentials or network required."""

import os
import subprocess

import pytest

from freefall import jarvis_ssh as gpu
from freefall.jarvis_ssh import ConnectionFailure, Destination


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(gpu, "KNOWN", tmp_path / "known_hosts")
    monkeypatch.setattr(gpu, "KEY", tmp_path / "dummy")
    gpu.KEY.touch()
    gpu.CONTROL.mkdir(parents=True)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected external command"))


@pytest.mark.parametrize(("text", "saved"), [
    ("ssh -o StrictHostKeyChecking=no ubuntu@192.0.2.25", "ubuntu@192.0.2.25"),
    ("  ssh  -oStrictHostKeyChecking=no -p 2345 ubuntu@GPU.example\n", "-p 2345 ubuntu@gpu.example"),
    ("ssh ubuntu@gpu.example -p2222", "-p 2222 ubuntu@gpu.example"),
    ("ubuntu@my-gpu", "ubuntu@my-gpu"),
])
def test_parse(text, saved):
    dest = Destination.parse(text)
    assert dest.saved == saved
    assert Destination.parse(saved) == dest


@pytest.mark.parametrize("text", [
    "ssh", "ssh root@gpu", "ssh -i identity ubuntu@gpu", "ssh -o ProxyCommand=bad ubuntu@gpu",
    "ssh ubuntu@gpu.example echo hi", "ssh ubuntu@gpu;open", "ssh ubuntu@gpu\nwhoami",
    "ssh ubuntu@host -L 1000", "ssh -p 70000 ubuntu@gpu", "ssh -p 0 ubuntu@gpu",
    "ssh -p 23 -p 22 ubuntu@gpu", "ubuntu@-host", "ubuntu@host..example", "ubuntu@$(whoami)",
    "ssh ubuntu@gpu ubuntu@another", "ssh ubuntu@host:2222", "ubuntu@" + "a"*64, "ubuntu@.host",
])
def test_reject_shell_commands_and_options(text):
    with pytest.raises(ConnectionFailure):
        Destination.parse(text)


def test_strict_ssh_arguments(monkeypatch):
    dest = Destination.parse("ssh -o StrictHostKeyChecking=no -p 2444 ubuntu@new.example")

    def run(args, **kwargs):
        assert args[0] == "/usr/bin/ssh"
        assert args[-1] == "ubuntu@new.example"
        assert args[args.index("-p") + 1] == "2444"
        assert "StrictHostKeyChecking=yes" in args and "StrictHostKeyChecking=no" not in args
        assert "ForwardAgent=no" in args and "BatchMode=yes" in args
        assert not kwargs.get("shell")
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)
    dest.ssh("-O", "check")


def test_unknown_key_needs_matching_approval(monkeypatch):
    previous = Destination("old.example")
    dest = Destination("new.example", 2200)
    gpu.remember(previous)

    def run(args, **kwargs):
        output = b"host ssh-ed25519 newkey\n" if args[0].endswith("scan") else b"256 SHA256:abcdef Comment (ED25519)"
        return subprocess.CompletedProcess(args, 0, output)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(gpu, "known_keys", lambda machine: set())
    events = []
    for approval in [None, [previous.saved, "SHA256:abcdef"], [dest.saved, "SHA256:xyz"]]:
        gpu.handle({"command": dest.saved, "approval": approval},
                   lambda kind, message, **extra: events.append(kind))
        assert gpu.saved_target() == previous and not gpu.PINS.exists()
    assert events == ["progress", "verify"] * 3
    assert gpu.verify_host(dest, previous, [dest.saved, "SHA256:abcdef"], None)
    assert gpu.PINS.read_text() == "[new.example]:2200 ssh-ed25519 newkey\n"


def test_match_same_vm_new_ip(monkeypatch):
    old = Destination("192.0.2.1")
    new = Destination("192.0.2.2")
    monkeypatch.setattr(gpu, "known_keys", lambda dest: {(b"ssh-ed25519", b"same")} if dest == old else set())
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(
        args, 0, b"host ssh-ed25519 same\n" if args[0].endswith("scan") else b"256 SHA256:samekey"))
    assert gpu.verify_host(new, old, None, None)
    assert gpu.PINS.read_text().startswith("192.0.2.2 ssh-ed25519 same")


@pytest.fixture
def transitions(monkeypatch):
    events = []
    gpu.remember(Destination("old.example"))
    monkeypatch.setattr(gpu, "verify_host", lambda *a: True)
    monkeypatch.setattr(Destination, "active", lambda dest: dest.host == "old.example" or "ssh" in events)
    monkeypatch.setattr(Destination, "close", lambda dest: events.append(("close", dest.host)))

    def ssh(dest, *args, **kwargs):
        events.append("ssh")
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(Destination, "ssh", ssh)
    monkeypatch.setattr(gpu, "wait_for_model", lambda *a: events.append("vision"))
    return events


@pytest.mark.parametrize("success", [True, False])
def test_switch_rolls_back_port_on_failure(monkeypatch, transitions, success):
    def forward(dest, action, port):
        transitions.append((dest.host, action, port == gpu.PORT))
        return success or dest.host == "old.example"

    monkeypatch.setattr(Destination, "forward", forward)
    request = {"command": "ssh -o StrictHostKeyChecking=no ubuntu@new.example"}
    if success:
        gpu.handle(request, lambda kind, *a, **kw: transitions.append(kind))
        assert gpu.saved_target() == Destination("new.example")
        assert transitions[-3:] == [("new.example", "cancel", False), ("close", "old.example"), "ready"]
        assert os.stat(gpu.SAVED).st_mode & 0o777 == 0o600
    else:
        with pytest.raises(ConnectionFailure):
            gpu.handle(request, lambda *a, **kw: None)
        assert gpu.saved_target() == Destination("old.example")
        assert ("old.example", "forward", True) in transitions
        assert ("close", "old.example") not in transitions
    assert transitions.index("vision") < transitions.index(("old.example", "cancel", True))


def test_failed_vision_leaves_old_tunnel_intact(monkeypatch, transitions):
    def failed(*args):
        raise ConnectionFailure("vision check failed")

    monkeypatch.setattr(gpu, "wait_for_model", failed)
    with pytest.raises(ConnectionFailure):
        gpu.handle({"command": "ssh ubuntu@new.example"}, lambda *a, **kw: None)
    assert gpu.saved_target() == Destination("old.example")
    assert ("close", "new.example") in transitions
    assert ("close", "old.example") not in transitions


def test_blank_reuses_saved_target_and_disconnect(transitions):
    gpu.handle({"command": ""}, lambda kind, *a, **kw: transitions.append(kind))
    assert transitions[-2:] == ["vision", "ready"]
    gpu.handle({"action": "stop"}, lambda kind, *a, **kw: transitions.append(kind))
    assert transitions[-2:] == [("close", "old.example"), "stopped"]
    assert gpu.saved_target() == Destination("old.example")
