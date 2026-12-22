# Freefall field guide

Open [index.html](index.html) in a browser. It reads a local snapshot, so it works offline without starting Freefall, an inference server or an SSH connection. This folder is independent of the app at the repository root.

## Reading order

1. [Architecture and data flow](notes/01-architecture.md)
2. [How a request gets routed](notes/02-routing.md)
3. [When Python calls the planner again](notes/03-loop.md)
4. [Firefox incident and replay](notes/04-firefox.md)
5. [Proposed controls for model requests](notes/05-request-policy.md)

The interactive guide also includes a command reference, source excerpts and a searchable notebook. The replay is a record of a test. It never executes commands.

## Maintaining this folder together

The Markdown files in [notes/](notes/) are the shared record for the user and Codex. Keep verified behavior, experiments, and proposals clearly labeled. Keep the first five filenames stable because the chapters use them. Add a new file for a new lesson. Use a first-level heading, one short summary, then second-level headings, paragraphs, bullets and inline code. Existing notes show the format. Avoid credentials, private screenshots and real user data.

After editing a note or updating the Freefall source, double-click **Open Guide.command** on this Mac. It runs the Python 3 standard-library builder and opens the refreshed guide. Alternatively, run the following from this folder.

```sh
python3 build.py
```

The builder reads only the notes and the listed source files. It writes **snapshot.js**. Keep the snapshot alongside the app for file-based browsing. Edit the Markdown or the code that generates the snapshot, never the generated file. Browser search and replay work without a rebuild. Source file links refer to this checkout. If you move just the guide, its embedded excerpts still work.

## Files

- `index.html`, `guide.css`, `guide.js` and the local artwork form the reader.
- `build.py` maps code excerpts to their location in this checkout.
- `notes/*.md` contains durable lessons. The notebook reads these same files through the snapshot.
- `snapshot.js` contains the prepared text and selected source lines. It includes no history file or environment variables.
