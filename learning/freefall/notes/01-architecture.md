# How Freefall works

Your Mac runs the control loop. Qwen plans the next steps on a JarvisLabs GPU.

## From prompt to action

One task is the goal you submit. One planning turn asks the model for the next steps. A single reply can contain several command lines. The Mac checks and executes each one separately.

## Capture on the Mac

The Swift client takes typed input or a voice transcript. While capture is active it sends permitted frames and metadata to the local Python service. Python holds recent frames in a short buffer. Capturing a new frame does not by itself send a request to Qwen.

The client and service use a WebSocket at `ws://127.0.0.1:8765/v1/session` in this setup. The text event is `input.text.append`. Accessibility data may also be available for a selected app.

## Plan on JarvisLabs

Python first checks whether local handling applies. For a planning turn it sends the goal, command instructions, a recent screenshot by default, and relevant task history to Qwen. App text, extra image crops and enabled memory or notes can also be included.

The configured local endpoint is `http://127.0.0.1:18000/v1`. An SSH tunnel forwards traffic to port 8000 on the GPU VM, where vLLM serves Qwen3-VL-8B-Instruct. A loopback address here still leads to remote inference. The model receives only the context Freefall supplies.

## Check each command

The planner streams text, one command per line. As a line arrives, Python parses it and evaluates the risk. Commands can be allowed, denied or held for confirmation. The dispatcher preserves their order. The first action may run while Qwen is still generating the next line.

Qwen does not hold the Mac's accessibility permissions. The Mac client receives permitted commands through `computer.commands` and returns `computer.command.results` with a matching command ID. That result feeds back into the task history.

## Read the result

An acknowledgement means the client reports that it carried out the instruction. It does not prove that the intended screen appeared. In Background mode another window may still cover the result. Python owns the decision to request another plan.

## Four execution modes

- Dry-run records proposed actions without posting input. A real planner can still receive context.
- Background sends input to the target app, often without changing the foreground window.
- Drive uses normal desktop input and can move the pointer or change focus.
- Guide explains or points while the user performs the actions.

The selected capture scope determines what the model can see. Background execution and single-app capture are separate choices.
