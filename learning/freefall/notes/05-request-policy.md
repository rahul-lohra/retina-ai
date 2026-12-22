# Who should authorize another call?

Design proposal only. Freefall currently allows multiple planning turns. These controls have not been implemented in the Mac app.

## Two independent decisions

A request limit controls whether another model call may leave the Mac. A command guard controls whether a proposed action may reach an app. Blocking duplicate commands alone cannot prevent extra inference calls. A single inference can also contain a repeated command.

## Proposed defaults

- Single request. Permit one planner call. Execute allowed lines, report their acknowledgements, and disclose what remains unverified.
- Ask to continue. Pause before another planner call and explain which information is missing.
- Autonomous. Allow more calls within explicit limits when a task needs new observations.

## What a strict limit requires

Check the budget before any outbound planner call, including overlapping early checks and same-turn retries. Count attempts separately from command acknowledgements. A visible counter would let the user distinguish model calls from actions.

## Open question

How should a user approve a second call when the first action succeeded but the result is hidden? A useful prompt would state what ran, what could not be verified and what a fresh observation could establish.
