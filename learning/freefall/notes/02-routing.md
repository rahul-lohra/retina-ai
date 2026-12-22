# Request routing

A request can finish locally, replay a saved routine or go to the selected planner.

## How the route is selected

For a normal user task, the session first checks for a matching saved routine. A routine is restricted to its target and the supported capture mode. It can hand back to a planner when it cannot continue.

If no routine matches, the instant matcher checks for familiar commands. It recognizes limited patterns such as a plain app launch or a keyboard shortcut. These still go through local execution checks. A more complex instruction falls through to the planner.

## Similar words, different routes

`Open Firefox` names an app. The local matcher can produce an open command. `Open a private window in Firefox` adds a goal within that app. Freefall asks the planner which steps to take.

The example routes in this guide were checked against the macOS instant matcher with Finder in front. A saved routine, explicit provider selection, active app or different wording can change the path. The examples never send a live prompt.

## What the local decider does

In this JarvisLabs configuration, the Mac starts the Python service with `--decider local`. The local decider uses rules for quick judgments, including risk. The remote planner generates command lines. Seeing a local service in a log is compatible with using a remote model.

## Provider boundary

The provider adapter turns the planner request into the format accepted by the selected endpoint. JarvisLabs uses streaming Chat Completions. Changing the planner to another supported provider does not require replacing the Mac input executor. A successful GPU vision probe verifies the inference path, independently of screen capture or input permissions.
