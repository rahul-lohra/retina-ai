"""Connect the personal Freefall checkout to a prepared JarvisLabs VM.

Both Finder and the Mac app use this entry point from the checkout root.
Pasted commands are data. Only fixed commands ever run on either machine.
"""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

SAVED = Path(".env.jarvis")
CONTROL = Path(".scratch/ssh")
PINS = CONTROL / "known_hosts"
KNOWN = Path.home() / ".ssh/known_hosts"
KEY = Path.home() / ".ssh/jarvis"
MODEL = "Qwen/Qwen3-VL-8B-Instruct"
PORT = 18000
INVALID = "Paste the JarvisLabs SSH command with ubuntu@host and an optional -p port. Remove other options and commands."

# Same loopback-only service as the original Finder launcher. Never download
# weights or install packages on a new or unexpectedly empty machine.
START = r"""
set -eu
if systemctl --user is-active --quiet retina-vllm; then exit 0; fi
if ss -ltnH 'sport = :8000' | grep -q .; then exit 0; fi
venv="$HOME/phase0-vllm"
cuda="$venv/lib/python3.12/site-packages/nvidia/cu13"
test -x "$venv/bin/vllm" || exit 42
systemd-run --user --unit=retina-vllm --collect --property=TimeoutStopSec=40 \
    --setenv="PATH=$venv/bin:$cuda/bin:$PATH" --setenv="CUDA_HOME=$cuda" --setenv=VLLM_USE_FLASHINFER_SAMPLER=0 \
    --setenv=HF_HUB_OFFLINE=1 --setenv=VLLM_NO_USAGE_STATS=1 --setenv=DO_NOT_TRACK=1 \
    "$venv/bin/vllm" serve Qwen/Qwen3-VL-8B-Instruct --host 127.0.0.1 --port 8000 \
    --gpu-memory-utilization 0.35 --max-num-seqs 2 --max-model-len 32768 --enforce-eager
"""
STOP = "if systemctl --user is-active --quiet retina-vllm; then systemctl --user stop retina-vllm; fi"


class ConnectionFailure(Exception):
    """Fixed, safe text for the user. SSH diagnostics never reach the app."""


@dataclass(frozen=True)
class Destination:
    host: str
    port: int = 22

    @classmethod
    def parse(cls, text: str) -> Destination:
        text = text.strip()
        if not text or len(text) > 1024 or not re.fullmatch(r"[a-zA-Z0-9.@= \t-]+", text):
            raise ConnectionFailure(INVALID)
        tokens = text.split()
        if tokens[0] == "ssh":
            tokens.pop(0)
        host = port = None
        while tokens:
            word = tokens.pop(0)
            if word in ("-o", "-p") and tokens:
                word += tokens.pop(0)
            if word.lower() in ("-ostricthostkeychecking=no", "-ostricthostkeychecking=yes"):
                continue  # Never pass the dashboard's host-key override through.
            if re.fullmatch(r"-p[0-9]{1,5}", word) and port is None and 1 <= int(word[2:]) <= 65535:
                port = int(word[2:])
            elif word.startswith("ubuntu@") and host is None:
                host = word[7:].lower()
            else:
                raise ConnectionFailure(INVALID)
        if not host or len(host) > 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")
        ):
            raise ConnectionFailure(INVALID)
        return cls(host, port or 22)

    @property
    def target(self):
        return "ubuntu@" + self.host

    @property
    def saved(self):
        return self.target if self.port == 22 else f"-p {self.port} {self.target}"

    @property
    def alias(self):
        return self.host if self.port == 22 else f"[{self.host}]:{self.port}"

    @property
    def control(self):
        # Reuse the original launcher's live IP sockets. Keep longer paths
        # below the macOS Unix socket limit, including OpenSSH's temp suffix.
        name = self.target if self.port == 22 and len(self.host) <= 32 else hashlib.sha256(self.saved.encode()).hexdigest()[:24]
        return str(CONTROL / name)

    def ssh(self, *args, command=None, timeout=25):
        options = [
            "/usr/bin/ssh", "-F", "/dev/null", "-i", str(KEY), "-p", str(self.port), "-S", self.control,
            "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", f'UserKnownHostsFile="{KNOWN}" "{PINS.absolute()}"',
            "-o", "UpdateHostKeys=no", "-o", "ForwardAgent=no", "-o", "ConnectTimeout=12",
            "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
            *args, self.target,
        ]
        if command is not None:
            options += ["bash", "-s"]
        # A forked master must never inherit the app's progress pipe.
        return subprocess.run(options, input=command or b"", stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE if "-fNT" not in args else subprocess.DEVNULL,
                              timeout=timeout)

    def active(self):
        return Path(self.control).exists() and self.ssh("-O", "check", timeout=5).returncode == 0

    def forward(self, action, port):
        return self.ssh("-O", action, "-L", forwarding(port), timeout=8).returncode == 0

    def close(self):
        self.ssh("-O", "exit", timeout=5)


def forwarding(port):
    return f"127.0.0.1:{port}:127.0.0.1:8000"


def saved_target():
    return Destination.parse(SAVED.read_text()) if SAVED.exists() else None


def remember(dest):
    with tempfile.NamedTemporaryFile("w", dir=SAVED.parent, delete=False) as tmp:
        tmp.write(dest.saved + "\n")
    try:
        os.replace(tmp.name, SAVED)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def known_keys(dest):
    keys = set()
    for path in (KNOWN, PINS):
        if path.exists():
            result = subprocess.run(["/usr/bin/ssh-keygen", "-F", dest.alias, "-f", str(path)],
                                    capture_output=True, timeout=5)
            for line in result.stdout.splitlines():
                fields = line.split()
                if len(fields) >= 3 and not line.startswith((b"#", b"@")):
                    keys.add(tuple(fields[1:3]))
    return keys


def verify_host(dest, previous, approval, send):
    if known_keys(dest):
        return True  # ssh still verifies the actual key and refuses changes.
    scan = subprocess.run(["/usr/bin/ssh-keyscan", "-T", "6", "-p", str(dest.port), "-t", "ed25519", dest.host],
                          capture_output=True, timeout=12)
    keys = {tuple(line.split()[1:3]) for line in scan.stdout.splitlines()
            if len(line.split()) >= 3 and line.split()[1] == b"ssh-ed25519"}
    if len(keys) != 1:
        raise ConnectionFailure("Could not read the GPU's SSH identity. Check the address, port and running instance.")
    key = keys.pop()
    entry = dest.alias.encode() + b" " + b" ".join(key) + b"\n"
    result = subprocess.run(["/usr/bin/ssh-keygen", "-lf", "-", "-E", "sha256"],
                            input=entry, capture_output=True, timeout=5)
    if result.returncode:
        raise ConnectionFailure("The GPU did not provide a valid SSH key.")
    fingerprint = result.stdout.split()[1].decode("ascii")
    # A new address for the same verified machine needs no extra click.
    if approval != [dest.saved, fingerprint] and not (previous and key in known_keys(previous)):
        send("verify", "New SSH identity. Run the command below in the JarvisLabs VM console. Trust only if the fingerprints match.",
             address=dest.saved, fingerprint=fingerprint)
        return False
    with PINS.open("ab") as file:
        file.write(entry)
    return True


def wait_for_model(port, send):
    from .jarvislabs import probe

    os.environ["FREEFALL_JARVISLABS_BASE_URL"] = f"http://127.0.0.1:{port}/v1"
    os.environ.pop("JARVISLABS_MODEL_API_KEY", None)
    send("progress", "Waiting for Qwen to load. This can take a few minutes…")
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        result = asyncio.run(probe(None))
        if "models" in result:
            if MODEL not in result["models"]:
                raise ConnectionFailure("Port 8000 is serving a different model. Check the GPU instance.")
            send("progress", "Testing vision with a generated color square…")
            check = asyncio.run(probe(MODEL))
            if not check.get("ok"):
                raise ConnectionFailure(check.get("error", "The GPU failed the vision check."))
            return
        if "token" in result.get("error", ""):
            raise ConnectionFailure("This GPU requires a model token. Use the manual API settings.")
        time.sleep(2)
    raise ConnectionFailure("Qwen did not start. Check the cached model and the retina-vllm service on your GPU.")


def install_tunnel(dest, previous, temporary):
    # Keep the old tunnel serving until the candidate passed the vision test.
    old = previous if previous and previous != dest and previous.active() else None
    if old and not old.forward("cancel", PORT):
        raise ConnectionFailure("Could not release the previous tunnel. Disconnect it and retry.")
    try:
        if not dest.forward("forward", PORT):
            raise ConnectionFailure("Cannot open Mac port 18000. Close the other tunnel using it and retry.")
        if not dest.forward("cancel", temporary):
            raise ConnectionFailure("Could not close the temporary test port. Reconnect the GPU.")
        remember(dest)
    except Exception:
        dest.close()
        if old:
            old.forward("forward", PORT)
        raise
    if old:
        old.close()


def connect(dest, previous, approval, send):
    if not KEY.is_file():
        raise ConnectionFailure("The JarvisLabs SSH key is missing from ~/.ssh/jarvis on this Mac.")
    send("progress", f"Checking the SSH identity of {dest.alias}…")
    reuse = previous == dest and dest.active()
    if not reuse and not verify_host(dest, previous, approval, send):
        return
    if not reuse and dest.active():
        raise ConnectionFailure("A second GPU connection is already open for this address. Close it and retry.")
    port = PORT
    if not reuse:
        send("progress", "Opening a private SSH tunnel…")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        result = dest.ssh("-fNT", "-M", "-o", "ExitOnForwardFailure=yes", "-L", forwarding(port))
        if result.returncode:
            raise ConnectionFailure("SSH failed. Check that the GPU is running, its host key still matches and your JarvisLabs key has access.")
    try:
        send("progress", "Checking the Qwen server on your GPU…")
        result = dest.ssh(command=START.encode())
        if result.returncode == 42:
            raise ConnectionFailure("This VM needs the phase0-vllm environment and cached Qwen model. Choose your prepared instance.")
        if result.returncode:
            raise ConnectionFailure("Could not start Qwen. Check the instance and SSH connection.")
        wait_for_model(port, send)
        if not reuse:
            install_tunnel(dest, previous, port)
    except Exception:
        if not reuse and dest.active():
            dest.close()
        raise
    send("ready", "Qwen passed the vision test. You can close this window and ask Freefall to do something.", address=dest.saved)


def handle(request, send):
    CONTROL.mkdir(mode=0o700, exist_ok=True, parents=True)
    with (CONTROL / "launcher.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ConnectionFailure("Another connection is in progress. Wait for it to finish.") from None
        previous = saved_target()
        if request.get("action") == "stop":
            if previous and previous.active():
                send("progress", "Stopping Qwen and closing the tunnel…")
                try:
                    result = previous.ssh(command=STOP.encode(), timeout=50)
                finally:
                    previous.close()
                if result.returncode:
                    raise ConnectionFailure("Tunnel closed. Check the GPU to see if Qwen stopped. Pause the VM separately.")
            send("stopped", "Tunnel closed. Pause the GPU separately in JarvisLabs to stop billing.")
            return
        text = request.get("command", "").strip()
        dest = Destination.parse(text) if text else previous
        if not dest:
            raise ConnectionFailure("Paste the SSH command for your running JarvisLabs instance.")
        connect(dest, previous, request.get("approval"), send)


def main():
    app = sys.argv[1:] == ["app"]

    def send(kind, message, **extra):
        if app:
            print(json.dumps(dict(kind=kind, message=message, **extra)), flush=True)
        else:
            print(message, flush=True)
            if kind == "verify":
                raise ConnectionFailure("Open Freefall → Connect GPU to verify this new SSH key.")

    try:
        request = json.load(sys.stdin) if app else {"action": sys.argv[1]}
        handle(request, send)
    except ConnectionFailure as error:
        send("error", str(error))
        return 1
    except subprocess.TimeoutExpired:
        send("error", "The GPU timed out. Check the running instance and SSH address.")
        return 1
    except (OSError, ValueError):
        send("error", "Could not access the connection files. Check the local Freefall installation.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
