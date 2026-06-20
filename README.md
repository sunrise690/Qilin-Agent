# Qilin-Agent

Qilin-Agent is a lightweight local web app for paper and mathematical modeling workflows. Put in a problem statement and supporting materials, then let the agent produce a structured analysis, modeling route, figure plan, risk list, and paper draft.

## Features

- Simple browser UI: paste a topic or contest problem, upload text-like files, and start analysis.
- Local agent engine: infers task types, extracts subquestions, proposes modeling routes, and drafts a paper outline.
- Paper-oriented output: analysis, routes, figure plan, draft text, risks, and progress stages.
- Zero web framework dependency: runs with Python's standard library.

## Run

```powershell
C:\Users\1\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe server.py --port 8765
```

Open:

```text
http://127.0.0.1:8765/
```

## Current Scope

Qilin-Agent currently reads plain-text style files such as `.txt`, `.md`, `.csv`, `.json`, `.tex`, `.py`, `.r`, and `.log` in the browser. Binary formats such as PDF and Word are recorded by filename only until a parser is added.
