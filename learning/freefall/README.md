# Freefall field guide

Open [index.html](index.html) in a browser. It reads a local snapshot, so it works offline without starting Freefall, an inference server or an SSH connection. This folder is independent of the app at the repository root.

## Reading order

1. [Architecture and data flow](notes/01-architecture.md)
2. [Architecture in code](notes/06-architecture-in-code.md)
3. [How a request gets routed](notes/02-routing.md)
4. [When Python calls the planner again](notes/03-loop.md)
5. [Firefox incident and replay](notes/04-firefox.md)
6. [Proposed controls for model requests](notes/05-request-policy.md)

Choose **Architecture in code** in the sidebar. Follow the Firefox request in ten steps or jump to any step using the numbered menu. Select a diagram to see it at full size. Each step links to the relevant code in the Source map. **Read all steps** opens the whole chapter. On GitHub, the [Markdown chapter](notes/06-architecture-in-code.md) includes the diagrams and code examples.

The interactive guide also includes a command reference, source excerpts and a searchable notebook. The replay is a record of a test. It never executes commands.

## Maintaining this folder together

The Markdown files in [notes/](notes/) are the shared record for the user and Codex. Keep verified behavior, experiments, and proposals clearly labeled. Keep the six chapter filenames stable because the reader uses them. Add a new file for a new lesson. Use a first-level heading, one short summary, then second-level headings, paragraphs, bullets and inline code. Avoid credentials, private screenshots and real user data.

For code blocks, put the language and kind after the opening triple backticks, for example `swift source` or `python pseudocode`. Link local SVG diagrams using `![Description](../diagrams/name.svg)` on a separate line. If you reorder the architecture steps, update `stepSources` in `guide.js` to keep the source links aligned.

After editing a note or updating the Freefall source, double-click **Open Guide.command** on this Mac. It runs the Python 3 standard-library builder and opens the refreshed guide. Alternatively, run the following from this folder.

```sh
python3 build.py
```

The builder reads only the notes and the listed source files. It writes **snapshot.js**. Keep the snapshot alongside the app for file-based browsing. Edit the Markdown or the code that generates the snapshot, never the generated file. Browser search and replay work without a rebuild. Source file links refer to this checkout. If you move just the guide, its embedded excerpts still work.

## Files

- `index.html`, `guide.css`, `guide.js` and the local artwork form the reader.
- `diagrams/` holds the illustrations shared by the reader and Markdown notes.
- `build.py` maps code excerpts to their location in this checkout.
- `notes/*.md` contains durable lessons. The notebook reads these same files through the snapshot.
- `snapshot.js` contains the prepared text and selected source lines. It includes no history file or environment variables.
