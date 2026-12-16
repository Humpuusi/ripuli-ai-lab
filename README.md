# Ripuli AI Lab

**Local LLM Research, Evaluation & Creative Automation**

Ripuli AI Lab is an experimental Python desktop application for exploring how locally hosted language models follow structured instructions and support creative workflows.

## Status — v0.9.0 development snapshot

This is an early prototype, not a production-ready release. The public source baseline is derived from the local application developed on 15–16 December 2026. Project-specific prompts were generalized and personal data, generated assets, old experiments and diagnostic reports were omitted.

## What the prototype does

- Local chat through Ollama on the loopback interface, with adjustable context and generation limits.
- Evaluation suites with exact JSON checks, manually rated responses, timing metrics, repeatable settings, a persistent research queue and report export.
- Explicit opt-in local knowledge retrieval using lexical matching.
- Pydantic-validated procedural rock, flower and mushroom plans.
- Blender subprocess workers producing GLB and BLEND assets, materials and previews, plus bounded scene composition.
- Asset revisions, feedback, local persistence and diagnostic exports.

The application invokes fixed local scripts; it does not execute model-generated code. It does not provide biological species identification or a standardized general-intelligence benchmark.

## Architecture

```mermaid
flowchart TD
    UI[Python desktop UI] --> CHAT[Chat and context]
    UI --> EVAL[Evaluation and research queue]
    UI --> STUDIO[Asset and scene studios]
    CHAT --> O[Ollama on loopback]
    EVAL --> O
    STUDIO --> O
    STUDIO --> VAL[Structured plan validation]
    VAL --> B[Fixed Blender workers]
    B --> GLB[GLB / BLEND and preview]
    EVAL --> DATA[Local reports and data]
    CHAT --> DATA
```

## Getting started

Python 3.12 is the tested interpreter for offline checks. Install Ollama separately and have a supported model available locally. Install Blender separately for the asset workflows. Do not copy a virtual environment between machines.

Windows PowerShell from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s desktop_app -v
.\.venv\Scripts\python.exe desktop_app\app.py
```

Alternatively use `desktop_app/launch.cmd` after installing the dependencies. From Settings, select the installed Blender executable if it is not found on PATH. The Ollama model list is refreshed from the local server. The default model is an example, not a bundled model. Linux users can run the same Python commands with their virtual environment's interpreter; the full desktop acceptance test targets Windows first.

The application sends requests to a loopback Ollama server. Its own configuration and model behavior are independent of this app; disable cloud features and verify with the internet disconnected if strict offline operation is required. Model weights are not included.

## Verification

On 16 December 2026, the sanitized snapshot passed **83 of 89** offline regression tests on Linux (Python 3.12.16, Pydantic 2.13.4, Pillow 13.0.0). Six native Tk tests were skipped due to the lack of a display. No live Ollama requests were required.

A separate real Blender 4.3.2 headless smoke test generated a textured rock (80 triangles), flower (784), mushroom (240), and combined scene (1,104). The GLB validation passed. Blender reported a missing optional Draco compression library, but uncompressed exports succeeded.

Repeat the synthetic smoke test if Blender is installed:

```powershell
.\.venv\Scripts\python.exe desktop_app\smoke_blender.py --blender "C:\Path\To\blender.exe"
```

It creates and removes temporary assets independently of existing projects. The full GUI, a fresh dependency installation, actual Ollama model responses, Windows behavior and preview rendering remain to be verified for this public snapshot. Dependency ranges are not a tested lockfile.

## Privacy and limitations

Local conversations, attachments, settings, evaluations and reports are not included. They are stored as local files, not encrypted by the app. Review exports before sharing them. Generated assets are stored in separate output directories and ignored by Git. The app expects one active instance; local concurrent execution and production reliability have not been established. LLM answers, generated plans and benchmark results need human review.

Do not overwrite an existing personal AI Lab installation with this snapshot. Use a separate clone. The public Creative profile replaces a project-specific profile from the original prototype; existing private settings are not migrated automatically.

## Development approach and attribution

This is a human-directed, AI-assisted personal research and software engineering project. The project owner sets the goals, constraints, priorities and acceptance criteria, tests behavior in practical use, and provides feedback. ChatGPT generated the original source code and assists with implementation, error correction, tests, documentation and Git maintenance. No claim is made that the owner hand-wrote the source.

The project prioritizes local execution, reproducibility, small verifiable changes and user control over private data. AI assistance is part of the development method; quality is evaluated against observable behavior and known limitations.

See [ROADMAP.md](ROADMAP.md) for the evolving priorities and Git workflow.
