# The Firefox incident

A single request for a private window produced repeated keyboard shortcuts. The original history and the later test tell different parts of the story.

## What the Mac recorded

The original Drive task recorded one Firefox open and nine `press cmd+shift+p` actions. A separate Background task recorded five launches alternating with five shortcuts. Those are recorded actions. They do not establish how many model calls were made or exactly how many windows appeared.

## Why the loop continued

The earlier repeat check compared sequences across turns and relied on an unchanged screen. Opening a window changes the screen, and adding a wait can change the sequence. In Background, Finder may remain visible even after Firefox is targeted. This can leave the model with weak evidence of success. Its internal reason for repeating is unknown.

## What changed

Freefall now compares recent successful inputs within the active task across turns. It checks up to six recent entries for actions such as launches, shortcuts, typing and clicks. It normalizes shortcut modifiers and considers the app for inputs. Scrolling and plain navigation keys are exempt from this check.

A likely duplicate is withheld. Freefall gives the planner feedback and usually skips later lines in that batch. A repeated launch of an already targeted background app can be skipped while preserving the first useful shortcut. If the planner insists on the same repeat, the user may be asked to confirm. Turning confirmations off does not auto-approve the retry.

## What the replay proves

The replay uses the actual Qwen replies from a later test with a synthetic Mac client and a simulated screen. The first response included an open, a wait and a shortcut. The second proposed the shortcut again. The client received the shortcut once. The third response said `done`.

The replay demonstrates duplicate suppression. It cannot prove a real window opened. Different actions can still produce the same effect, and the first shortcut proposed by a model can be wrong.
