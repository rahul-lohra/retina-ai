# The agent loop

A task continues until Freefall accepts completion, pauses for the user, or hits a stop condition.

## One turn at a time

The planner gets the current observation, task, confirmed commands and feedback. A reply can contain multiple lines. Python can begin assessing and dispatching lines before the full reply arrives. It then lets the app react and checks what should happen next.

## Why another request starts

After an action without an accepted finish, Freefall can start the next planner turn while an early completion check is still running. Commands wait for that check. The request itself may already have left the Mac. This saves time on longer tasks but can spend another inference on a task that already worked.

## What the scores mean

In this configuration, the local decider returns a default `0.5` for the `step_done` question. This value does not measure what the screenshot proves. Early completion normally requires at least `0.8`. After a `done` line the regular check normally accepts a score of at least `0.5`. Other checks can still reject completion, for instance if the wrong app is in front in Drive or a click visibly changed nothing.

## Limits and retries

The defaults are 10 turns for Drive, 6 for Background and 120 seconds per task. The configured turn limit can override these defaults. A turn can issue multiple commands. An unreadable response or temporary model failure before dispatch can lead to a retry of the same turn. The turn limit is therefore not an exact network request budget.

A task can also stop on refusal, lack of progress, a safety denial, a timeout or a user stop. Pressing Escape twice stops the actual agent.

## When more context helps

A shortcut can be predictable from the initial request. Finding the newest invoice depends on search results that only appear after the first action. A fresh observation is valuable when it can change the next decision.
