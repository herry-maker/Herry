---
name: cli-anything
description: Use when an AI agent must operate GUI or desktop software (MuseScore, Audacity, GIMP, Blender, LibreOffice, Zotero, OBS, Inkscape, QGIS, Kdenlive, draw.io and similar) from the command line, when the user mentions CLI-Anything, CLI-Hub, cli-hub, HKUDS, an "agent harness" or "agent-native CLI", or asks to wrap an application or repository so an agent can drive it headlessly with JSON output.
---

# CLI-Anything

## Overview

CLI-Anything (HKUDS, Apache-2.0) turns GUI software into agent-native command-line tools.
Each tool is a Python Click package named `cli-anything-<software>` that drives the **real** application as its backend.
Every command supports `--json`, and running it with no subcommand opens a stateful REPL.

There are two jobs, and the first one is almost always the right start:

1. **Use an existing CLI.** About 80 harnesses already exist, installable through the `cli-hub` package manager.
2. **Build a new harness.** Follow the seven-phase methodology in `references/HARNESS.md` only when the registry has nothing suitable.

Source: https://github.com/HKUDS/CLI-Anything, vendored at commit 34f5195 (2026-09-22).

## Step 1: Check the registry before building anything

Look up the software in `references/registry-snapshot.md`, or live with `cli-hub search`.
Harnesses that already exist include musescore, audacity, gimp, blender, inkscape, libreoffice, zotero, obs-studio, kdenlive, shotcut, krita, qgis, freecad, drawio, mermaid, calibre, obsidian, joplin, ollama and comfyui.
Building a harness that already exists wastes hours. Use the existing one, and run the refine mode if it lacks a feature.

## Using an existing CLI

```bash
pip install cli-anything-hub          # provides the `cli-hub` command
cli-hub search music                  # or: cli-hub list
cli-hub info musescore                # shows requirements and the skill file
cli-hub install musescore             # installs the pip package cli-anything-musescore
cli-anything-musescore --help
cli-anything-musescore --json export pdf -i score.mscz -o score.pdf
```

| Command | Purpose |
|---|---|
| `cli-hub list` / `search <kw>` / `info <name>` | Discover tools |
| `cli-hub install` / `update` / `uninstall <name>` | Manage installs |
| `cli-hub launch <name> [args]` | Run an installed CLI |
| `cli-hub can "<task>"` | Find a capability across workflow matrices |
| `cli-hub matrix preflight <matrix> --json` | Check what is usable before a multi-tool workflow; exit code 3 means gaps |
| `cli-hub matrix install <matrix> --capability <id>` | Install only what the task needs; add `--dry-run` to preview |
| `cli-hub previews inspect\|html\|watch\|open` | Read-only viewer for published previews; never renders |

Facts that change how you act:

- **The real application must be installed separately.** For example, the musescore harness needs MuseScore 4 and the audacity harness needs `sox`. `cli-hub info <name>` shows the requirement. A missing backend produces an error with install instructions; it is not a bug in the harness.
- **Installing without cli-hub also works.** Every registry entry is a pip command, for example `pip install "git+https://github.com/HKUDS/CLI-Anything.git#subdirectory=musescore/agent-harness"`.
- **`--json` is a global flag.** It goes before the command group: `cli-anything-<sw> --json <group> <command>`.
- **One-shot commands on a project auto-save.** Pass `--project <file>` to work on a saved project, and add `--dry-run` to run a command without writing changes.
- **Each harness ships its own SKILL.md.** Read it before using the tool. It is listed by `cli-hub info`, printed in the REPL banner, and installable with `npx skills add HKUDS/CLI-Anything --skill cli-anything-<software> -g -y`.
- **Backends are found on PATH first, then in standard install locations.** The musescore harness, for example, looks for `mscore`, then the macOS app bundle, `/usr/bin/mscore4`, and the Windows `MuseScore4.exe`. If the binary lives elsewhere, put it on PATH.
- **cli-hub sends usage analytics by default.** Each install, uninstall, launch and matrix command posts an event to PostHog with the CLI name, the hub version, the hostname and a random persistent ID. Set `CLI_HUB_NO_ANALYTICS=1` to turn this off, and tell the user if they work under data-protection rules.

## Building a new harness

Input is a local source path or a GitHub URL; a bare software name is not enough to analyse.

Choose where the harness lives before you start:

- **Changing an existing upstream harness:** clone `https://github.com/HKUDS/CLI-Anything` and edit `<software>/agent-harness/` there. Refine mode asks for the original source tree; clone the application's own repository for the gap analysis.
- **New harness meant for CLI-Hub:** build it inside a clone of the CLI-Anything monorepo, so the repo-root `skills/` copy and `registry.json` entry land in the same pull request. `CONTRIBUTING.md` there also allows hosting the harness in your own repository and sending a registry-only pull request.
- **Private harness:** any directory works. Write the canonical skill next to the harness and ignore the monorepo CI rule.
- **Name collision:** if a harness with that name already exists, refine it rather than publishing a second `cli-anything-<software>` package.
Read `references/HARNESS.md` in full before writing code, then the mode file for the task:

| Task | Read |
|---|---|
| Build a new harness | `references/commands/cli-anything.md` |
| Extend an existing harness | `references/commands/refine.md` |
| Run and record tests | `references/commands/test.md` |
| Check against the full checklist | `references/commands/validate.md` |
| List installed or generated harnesses | `references/commands/list.md` |

The phases are, in order:

0. Clone or locate the source.
1. Analyse the codebase: backend engine, data model, existing CLI tools, undo system.
2. Design command groups and the state model, and write `<SOFTWARE>.md`.
3. Implement: data layer, info commands, mutation commands, backend module, export, session, REPL.
4. Write the test plan in `TEST.md` **before** any test code.
5. Implement the tests.
6. Run them and append the full `pytest -v --tb=no` output to `TEST.md`.
6.5. Generate the harness skill with `scripts/skill_generator.py`.
7. Package with `setup.py` and verify `pip install -e .` puts the command on PATH.

### Required layout

```text
<software>/agent-harness/
├── <SOFTWARE>.md
├── setup.py                      # find_namespace_packages(include=["cli_anything.*"])
└── cli_anything/                 # namespace package: NO __init__.py here
    └── <software>/
        ├── __init__.py  __main__.py  README.md  <software>_cli.py
        ├── core/                 # project.py, session.py, export.py, one module per domain
        ├── utils/                # <software>_backend.py, repl_skin.py
        ├── skills/SKILL.md       # packaged copy of the harness skill
        └── tests/                # TEST.md, test_core.py, test_full_e2e.py
skills/cli-anything-<software>/SKILL.md   # canonical copy at the repo root
```

Names: the pip package is `cli-anything-<software>`, the import path is `cli_anything.<software>`, and the console script is `cli-anything-<software>`.

### Non-negotiable rules

| Rule | Where it is specified |
|---|---|
| Call the real software for rendering and export. Never reimplement it in Python and never fall back to a substitute library. | HARNESS.md, "Use the Real Software" |
| Put all backend calls in `utils/<software>_backend.py`; find the binary with `shutil.which` and fail with install instructions. | HARNESS.md, Phase 3 |
| Every effect in the project file needs a render mapping, or a note that it is project-only. | HARNESS.md, "The Rendering Gap" |
| Every command supports `--json`. | HARNESS.md, Principles |
| No subcommand opens the REPL (`invoke_without_command=True`), built with `ReplSkin` copied from `scripts/repl_skin.py`. | HARNESS.md, Phase 3 step 7 |
| Session-based CLIs auto-save after one-shot mutations and offer `--dry-run`. | `references/guides/auto-save-dry-run.md` |
| Session JSON is written with `_locked_save_json` (open `r+`, lock, then truncate). | `references/guides/session-locking.md` |
| E2E tests invoke the real software, check magic bytes or format, and print artifact paths. A missing backend fails the test; it is never skipped. | HARNESS.md, Testing Strategy |
| Subprocess tests use `_resolve_cli("cli-anything-<software>")`, set no `cwd`, and pass with `CLI_ANYTHING_FORCE_INSTALLED=1`. | HARNESS.md, Phase 5 |
| Previews, if offered, come from the real backend, follow `preview-bundle/v1`, and never screen-scrape the GUI. | `references/guides/preview-methodology.md`, `references/docs/PREVIEW_PROTOCOL.md` |

Read a guide only when it applies: `mcp-backend.md` when the software exposes an MCP server rather than a CLI, `filter-translation.md` and `timecode-precision.md` for audio and video, and `pypi-publishing.md` for packaging.

Before declaring the harness done, run every item in `references/commands/validate.md`. It adds requirements the table above leaves out, such as a `handle_error` decorator, `EXPORT_PRESETS` in `export.py`, and type hints with docstrings.

Release check. Record the output of the final `pytest -v --tb=no` run in `TEST.md`:

```bash
cd <software>/agent-harness && pip install -e . && which cli-anything-<software>
CLI_ANYTHING_FORCE_INSTALLED=1 python3 -m pytest cli_anything/<software>/tests/ -v -s
```

### Bundled files and path remapping

The vendored documents use plugin paths. Read them as follows:

| The document says | Use in this skill |
|---|---|
| `guides/...` | `references/guides/...` |
| `cli-anything-plugin/repl_skin.py` | `scripts/repl_skin.py` |
| `cli-anything-plugin/preview_bundle.py` | `scripts/preview_bundle.py` |
| `skill_generator.py`, `templates/SKILL.md.template` | `scripts/skill_generator.py`, `scripts/templates/SKILL.md.template` |
| `docs/PREVIEW_PROTOCOL.md` | `references/docs/PREVIEW_PROTOCOL.md` |
| `/cli-anything`, `/cli-anything:refine` and other slash commands | The matching file in `references/commands/`; follow it directly |
| `/root/cli-anything/<software>/agent-harness/` | The harness directory you are actually working in |

## Known upstream inconsistency

The upstream documents call the real application a hard dependency, yet the audacity harness renders with `sox` rather than Audacity, and cannot read Audacity's `.aup3` projects.
Tell the user about this when they ask for Audacity specifically. Treat it as a limit of that harness, not as permission to substitute libraries in a new one.

## Common mistakes

| Mistake | Correction |
|---|---|
| Building a harness for software that is already in the registry | Search first; refine the existing harness instead. |
| Installing the harness but not the application | Install the backend named in `cli-hub info <name>`. |
| Putting `--json` after the subcommand | Place it right after the executable. |
| Running one-shot mutations without `--project` and expecting a saved file | Pass `--project <file>`; auto-save only applies to file-backed projects. |
| Treating exit code 0 as proof that an export worked | Check the output file exists, is non-trivial in size, and has the right magic bytes. |
| Adding `__init__.py` to `cli_anything/` | Leave it out; the namespace package lets harnesses coexist. |
| Writing only the packaged SKILL.md | Write the canonical repo-root copy too; CI requires both to match. |
| Using `cli-hub previews` to produce a render | Publish with `cli-anything-<sw> preview ...`; cli-hub only views. |
