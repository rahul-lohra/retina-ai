# Freefall on this Mac

1. Start or resume your prepared VM in JarvisLabs. Copy its SSH command.
2. Open [Freefall.app](../app/build/Freefall.app). Press **⌘⇧Space** and click **Connect GPU**. You can also find it under **Settings → Models** with JarvisLabs selected.
3. Paste the whole command, for example `ssh -o StrictHostKeyChecking=no ubuntu@192.0.2.25`. An optional `-p 2222` works too. Leave the field blank to reuse the last successful connection. Click **Connect GPU**.
4. Freefall checks the SSH host key even when the pasted command disables checking. When the same verified host key moves to a new IP, Freefall recognizes it. For a new identity, run `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` inside the trusted JarvisLabs VM console. Click **Trust & Connect** only if the SHA256 fingerprint matches. If a known address presents a different key, the connection fails.
5. Wait for **Qwen passed the vision test**. Freefall starts the cached Qwen3-VL-8B-Instruct model if needed, verifies it with a generated image and saves the destination. You can now close the window. The app runs the session, speech and safety checks on this Mac. Only the vision model runs on the GPU.

Type directly in Freefall's usual command box. Qwen handles planning and answers questions through the SSH tunnel. The Mac handles short commands such as “scroll down” locally and checks planned actions before running them. For example, “open Terminal and type echo hello” should leave the text at the prompt. To execute it, explicitly ask to press Return and review the confirmation.

**Recent** shows **Qwen** after a reply arrives from the configured Qwen model on JarvisLabs. A task can have this label even if you decline the action or the Mac cannot carry it out. **Local** means Freefall used a built-in shortcut. **History** shows the details for each task. An unlabeled task has no recorded route, including tasks from earlier builds.

Click **Disconnect** when finished. This stops the transient `retina-vllm` service through the current tunnel and closes the tunnel. **The GPU instance stays running.** Pause it separately in JarvisLabs to stop GPU billing. When changing machines, disconnect first if you want to stop the old model service. A successful switch closes the old tunnel but leaves the old VM and service alone. The launcher never rents, resumes, pauses or deletes a machine.

Keep this checkout and its `.venv` in place. The Finder shortcuts [Connect JarvisLabs.command](../Connect%20JarvisLabs.command) and [Disconnect JarvisLabs.command](../Disconnect%20JarvisLabs.command) use the same connector. Freefall uses the existing `~/.ssh/jarvis` identity, reads trusted keys from `~/.ssh/known_hosts`, and stores additional verified keys in `.scratch/ssh/known_hosts`. Only the destination and optional SSH port are saved in the ignored local file `.env.jarvis`. The pasted command is never executed.

The launcher expects the VM's existing `~/phase0-vllm` environment and cached model. It requests a 35% GPU memory budget and listens on the VM's loopback port 8000. It has no public API port. No inference token is needed for this setup. Anyone who can reach either loopback listener can use it, so use this setup on a trusted, personal machine.

The first page offers **See it work first** for a dry run with no model, network, permissions or desktop capture. **Demo** also works offline. To change providers later, open the Freefall menu bar icon and go to **Settings → Models**. OpenAI, Gemini and Anthropic (Claude) are separate choices. Saving a cloud API key in that panel does not activate a cloud fallback for JarvisLabs.

## Other servers and manual setup

The following steps are for changing servers or setting up another machine. Skip them for the configured VM.

You need a running **vision** model serving OpenAI-compatible streaming Chat Completions with JPEG input. A rented GPU alone cannot answer requests. A text-only model cannot see the screen.

### If there is already an API

Use its direct HTTPS base ending in `/v1`, or use the SSH steps below. A Jupyter page, the JarvisLabs dashboard and a URL ending in `/chat/completions` are all wrong for this field. Leave the **Brain** address at its local default and keep automatic startup on.

### If there is only a GPU

1. Get the instance SSH command from JarvisLabs. With an authenticated [JarvisLabs CLI](https://docs.jarvislabs.ai/cli) you can also run `jl ssh MACHINE_ID --print-command`. Verify the SSH host on first use.
2. On the **GPU**, if a compatible vLLM environment is already installed, this is an example using [Qwen3-VL-8B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct). It downloads model weights on first use. Check available VRAM and disk before running it. Choose a smaller vision instruct model if necessary. For a fresh GPU, follow the [vLLM installation guide](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/).

   ```sh
   vllm serve Qwen/Qwen3-VL-8B-Instruct --host 127.0.0.1 --port 8000 --max-model-len 16384
   ```

   Wait until the server is ready. Keep it bound to loopback. A model-server bearer token can be set with `VLLM_API_KEY` on the GPU. Avoid publishing the raw server on a public port. See [vLLM server authentication limits](https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/).
3. In a separate terminal on **this Mac**, run the tunnel script from the project directory. Substitute the real SSH port, user and hostname in this example.

   ```sh
   scripts/jarvis-tunnel.sh -p 2222 root@gpu.example
   ```

   Keep that terminal open. It forwards Mac port 18000 to GPU port 8000. For Ollama use `GPU_PORT=11434 scripts/jarvis-tunnel.sh -p 2222 root@gpu.example`. Control-C closes the tunnel. Closing Freefall or the tunnel does **not** pause the rented GPU. Manage the instance separately in JarvisLabs.

## Check and use it

1. Select **JarvisLabs GPU**. The tunnel uses `http://127.0.0.1:18000/v1`. For a hosted endpoint, replace that with its HTTPS base. Enter only the **model server token** if required. Never enter a JarvisLabs account key, SSH private key or cloud provider key here. Saved tokens are stored per API address in the Mac login Keychain.
2. Click **Find models** and choose the served model ID. You can type it if the server does not expose `GET /v1/models`. The prefilled Qwen ID is an example. **Test & save** asks the model to identify the color of a generated square via the real streaming adapter. No desktop, microphone, memory or action is used. The test uses inference. **Save offline** stores the form without checking it.
3. Review where data goes. The GPU receives the request, screenshots, app context, and any enabled notes or memory. An SSH tunnel still sends data off this Mac. Use **Private mode** to limit capture to one app. Switching to a different API base requires consent for that destination.
4. Grant **Freefall** Screen Recording and Accessibility for desktop control, and Microphone for speech. Follow macOS if it asks to quit and reopen. On the Voice step use **Whisper Small** for local transcription. JarvisLabs uses local safety checks and system speech. Continuous cloud Live mode is disabled while this provider is selected.
5. Try the on-screen dry run with a harmless window. Then type a request in the menu bar or hold the talk shortcut shown in the app. Keep confirmations enabled. Press Escape twice to stop. A successful color test checks image input and streaming only. Check click accuracy in dry run before enabling real actions.

**Troubleshooting** — A green Brain status confirms the local service only. Run **Test & save** to check inference. For a refused connection check the running instance, model process, SSH tunnel and ports. For a 401 or 403 replace the model token. For a 404 check the API prefix and exact model ID. Reconnect the tunnel if the instance changes. When a tunnel target changes behind the same local address, verify the new target before using it and forget the previous token if appropriate.

## Rebuild

Run `make rebuild` in the project directory for Swift changes, or `make app` to also update the Python environment. Reopen the app to load the new build. Changing the GPU address or editing Python code requires no app rebuild. Avoid `make app-adhoc` and the upstream updater for this fork.

This Mac uses its Apple Development identity. The build checks that the signed replacement satisfies the installed Freefall signing requirement. If the check fails, the old copy stays in place. After switching from ad hoc signing, enable Screen Recording, Accessibility and Microphone once in **Freefall → Settings → Privacy**. If macOS still shows a stale entry, remove that entry, add the signed [Freefall.app](../app/build/Freefall.app) and reopen it.

```sh
app/scripts/test.sh
.venv/bin/python -m pytest tests/test_jarvislabs.py tests/test_jarvis_ssh.py
```

For diagnostics, `.venv/bin/python -m freefall.cli jarvislabs` lists models and adding `--model SERVED_ID` runs the synthetic vision test. The CLI reads `FREEFALL_JARVISLABS_BASE_URL` and optional `JARVISLABS_MODEL_API_KEY` from its environment. It does not read the app's Keychain.
