# Architecture in code

Follow “Open a private window in Firefox” from the Mac text box to Qwen and back. The examples are for reading. This guide never sends them to a model or to macOS.

## Who does what?

Freefall has three main parts. **Swift** sees the screen and controls the Mac. **Python** runs the task and decides when to ask for another plan. **Qwen** interprets the request and proposes commands.

![On the Mac, Swift and Python exchange input, frames, actions and results over a WebSocket. Python sends context to Qwen on JarvisLabs through an SSH tunnel and receives commands.](../diagrams/system.svg)

One **task** is your goal. A **turn** is one planning cycle. A **command** is one instruction inside the reply. One task can take multiple turns, and one reply can contain several commands. A network retry can even make a second request inside the same turn.

In the Firefox replay, **one task led to three calls to Qwen and one keyboard shortcut**. Steps 4 through 8 explain where those numbers come from.

## Swift sends the request and the screen

Submitting a prompt starts with a call like this one.

```swift example
client.sendText("Open a private window in Firefox")
```

Here is the actual method in `ClientSession.swift`. The session resumes input and sends a text event over the local WebSocket at `ws://127.0.0.1:8765/v1/session`.

```swift source
public func sendText(_ text: String, replay: Bool = false) {
    resumeInput()
    send(EventType.inputTextAppend, InputTextAppend(text: text, replay: replay ? true : nil))
}
```

Screen frames travel separately. When capture is active, `sendFrame` sends a permitted JPEG and its metadata to the local service. These two lines come from that method.

```swift source
connection.send(media: MediaFrame(kind: .jpeg, ts: f.ts, seq: f.seq, payload: f.jpeg))
send(EventType.mediaFrameMeta, f.meta)
```

Python keeps a small buffer of recent frames. A new frame can arrive without triggering a request to the GPU.

## Python chooses a route

For an ordinary typed request, the session handles `input.text.append`. It checks for a saved routine, then tries the instant command matcher. An unmatched request goes to the selected planner.

![Python checks an ordinary task for a saved routine or instant match. A match runs locally. Otherwise Qwen proposes commands. Both paths pass through local checks.](../diagrams/routing.svg)

```python pseudocode
async def receive_message(event):
    if event["type"] == "input.text.append":
        await start_task(event["data"]["text"])

async def start_task(text):
    routine = match_saved_routine(text)
    if routine:
        return await replay_with_checks(routine)

    command = match_instant_command(text)
    if command:
        return await dispatch_with_checks(command)

    return await run_agent(text)
```

Try changing the wording. `Open Firefox` can match a local launch. `Open a private window in Firefox` specifies an extra goal, so this example needs Qwen. Other local examples include `Scroll down` and `Press cmd+t`. A saved routine can also hand control back to the planner.

## Qwen proposes command lines

Python provides instructions for a small command language. It also supplies your goal, recent results and usually one screenshot. Your capture scope determines what can appear in that image. App text, notes and enabled memory can also be part of the request. Here is a shortened example of the instructions.

```python example
SYSTEM_PROMPT = """
Return one command per line.
You can use open, click, type, press, wait and done.
When the requested actions are complete, write done "summary".
"""
```

In the JarvisLabs setup, a local HTTP endpoint at `127.0.0.1:18000` forwards through SSH to vLLM on port `8000` of the GPU machine. The traffic leaves the Mac. The model sees only the context that Python sends.

This example uses the OpenAI Python SDK because vLLM accepts the same request format. The `base_url` selects the JarvisLabs tunnel. Calling `plan(frame_url)` with a JPEG data URL and an active tunnel would send that image to the GPU. Freefall itself uses its own streaming HTTP adapter.

```python example
from openai import OpenAI

def plan(frame_url):
    client = OpenAI(
        base_url="http://127.0.0.1:18000/v1",
        api_key="unused",  # Local tunnel with no server token
    )
    return client.chat.completions.create(
        model="Qwen/Qwen3-VL-8B-Instruct",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": frame_url}},
                {"type": "text", "text": "Open a private window in Firefox"},
            ]},
        ],
        stream=True,
    )
```

In the Background test, the real Qwen model received a simulated screen. Its first reply contained three lines.

```text replay
open "Firefox"
wait 500
press cmd+shift+p
```

Qwen wrote text. The client on the Mac holds the permissions needed to act. Each complete line can enter the dispatcher while the model is still writing the rest of its reply.

## The parser turns text into a command

Freefall uses a domain-specific language, or DSL. This means a small vocabulary with a defined grammar for tasks such as clicking, typing and waiting. The parser converts one complete line into structured data.

This example uses the real parser. It is safe to run in the project's Python environment because it only parses text.

```python example
from freefall.commands import Command, parse_line

cmd = parse_line("press cmd+shift+p")
assert isinstance(cmd, Command)
assert cmd.verb == "press"
assert cmd.args == {"keys": ["cmd", "shift", "p"]}
print(cmd)
```

```text output
Command(verb='press', args={'keys': ['cmd', 'shift', 'p']},
        raw='press cmd+shift+p', index=0, source=None)
```

A simplified parser for two commands illustrates the idea.

```python pseudocode
def parse_command(line):
    if line.startswith("press "):
        return {"verb": "press", "keys": line[6:].split("+")}
    if line.startswith("open "):
        return {"verb": "open", "app": line[5:].strip('"')}
    raise ValueError("Unknown command")
```

Production code also checks syntax, key names, coordinates and element references. A line can be rejected or ignored. Only a valid command proceeds to the action checks.

## Python checks each action

Python evaluates rules and risk for each command. A verdict may allow it, deny it or require confirmation. If confirmation is required, the action waits for approval.

```python pseudocode
async def process_command(cmd):
    if duplicate_of_recent_success(cmd):
        return feedback("Already ran. Check the result.")

    verdict = await safety_gate.assess(cmd)
    if verdict.action == "deny":
        return feedback("Blocked")
    if verdict.action == "confirm":
        if not await ask_user(cmd):
            return feedback("Not approved")

    return await send_to_mac(cmd)
```

The simplified example omits concurrent assessment and the final ordered check of held keys and focus. The real dispatcher can also allow a deliberate repeat after a fresh plan and confirmation. A duplicate guard can prevent a second key press even after Python has made another model call.

## Swift executes and acknowledges

Approved input travels back over the WebSocket in `computer.commands`. The Swift executor applies its own checks and chooses how to deliver the command. These helper names illustrate the dispatch logic.

```swift pseudocode
switch command {
case .open(let name):
    openApplication(name)
case .press(let keys):
    simulateKeyboard(keys)
case .click(let x, let y, _, _):
    simulateMouseClick(x, y)
case .type(let text):
    typeText(text)
default:
    handleOtherCommand(command)
}
```

Background mode uses Accessibility or targeted events where possible. Drive can move the real pointer and use foreground input. The client sends a result for each command ID. This example shows the relevant event fields.

```json example
{
  "type": "computer.command.results",
  "data": {
    "results": [
      {"cmd_id": "c_000000000003", "ok": true, "at": 1.25}
    ]
  }
}
```

The ID links this acknowledgement to the third command. `ok: true` means the client reported success. In Background, Finder might still cover Firefox. Acknowledgement alone cannot prove a private window appeared.

## Python decides whether to ask again

The loop allows the next decision to depend on new evidence. Finding the latest invoice may require reading search results after they load. A known keyboard shortcut might finish in a single reply.

![The controller observes, asks Qwen, checks commands, executes permitted actions and reviews the result. It stops on accepted completion or another stop condition. Otherwise it can observe again.](../diagrams/loop.svg)

```python pseudocode
async def run_agent(goal):
    history = []
    for turn in range(max_turns):
        if stopped() or timed_out():
            return "stopped"

        frame = latest_permitted_frame()
        async for line in planner.lines(goal, frame, history):
            cmd = parse_line(line)
            if not isinstance(cmd, Command):
                continue
            if cmd.verb == "done":
                if await completion_accepted(history, cmd):
                    return "done"
                break
            result = await process_command(cmd)
            history.append((cmd, result))
            if result.requires_replan:
                break

        if stuck() or waiting_for_user():
            return "paused"
        await let_screen_settle()
    return "turn limit"
```

The actual controller can start the next request while checking for early completion. It holds new actions until that check finishes. Its local `step_done` default of `0.5` falls below the early threshold of `0.8`. A normal completion check after `done` uses `0.5`, subject to other checks. The default score gives no visual evidence of success.

Default limits are 10 turns in Drive, 6 in Background and 120 seconds per task. A retry can reuse a turn. In the Firefox replay the first reply lacked `done`, the second proposed a duplicate, and the third said `done`. Three planner calls produced one shortcut at the simulated client.

## Where the code lives

Start at the boundary you want to understand. The Mac code handles the screen and input. The Python code owns routing, planning, checks and task state.

```text tree
retina-ai/
├── app/Sources/
│   ├── FreefallApp/AppState.swift         # App state
│   ├── FreefallCore/JarvisLabs.swift      # Model and tunnel settings
│   └── FreefallClient/
│       ├── ClientSession.swift            # Wire messages
│       └── Executor.swift                 # Mac input
├── src/freefall/
│   ├── server/
│   │   ├── session.py                     # Request routing
│   │   └── dispatch.py                    # Dispatch and duplicates
│   ├── brain/
│   │   ├── loop.py                        # Planning turns
│   │   └── prompt.py                      # Model instructions
│   ├── providers/openai_compatible.py      # JarvisLabs API
│   ├── safety/gate.py                     # Safety decisions
│   ├── decide/local.py                    # Local checks
│   ├── commands.py                         # Command grammar
│   └── instant.py                          # Local shortcuts
└── learning/freefall/                     # This guide
```

The Source map in the guide shows excerpts from the local checkout and their line numbers. The field guide works without starting the Mac app, SSH or vLLM.

## What to study first

- **1. WebSockets.** Follow `input.text.append` out of Swift and `computer.command.results` back to Python.
- **2. Inference APIs.** Compare the model request with the streamed response. Notice which parts of the screen leave the Mac.
- **3. Command parsing.** Try the parser example in step 5. Compare a valid shortcut with an invalid key name.
- **4. macOS Accessibility and Quartz.** Trace where a permitted command becomes an app action. Compare Background and Drive.
- **5. Task loops.** Replay the Firefox request and count planner calls separately from key presses.

A useful test of your understanding is to ask what changes if you switch from Qwen to another supported vision model. Python adapts the request to the chosen provider. The command grammar and the Mac executor can stay the same.
