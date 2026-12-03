---
name: qualcoder
description: Use when a task involves QualCoder (github.com/ccbogel/QualCoder), the open-source qualitative data analysis program, or a "<name>.qda" project folder with a data.qda SQLite database - coding interview or document text, images or audio/video, building a code tree or codebook, cases and attributes, inter-coder comparison, letting an AI agent read or code a project through QualCoder's built-in MCP server (Claude Code, Claude Desktop), analysing a project's codings offline (code frequencies, coded segments, overlaps), checking a project for integrity problems, or exchanging projects with NVivo, ATLAS.ti or MAXQDA via REFI-QDA (.qdpx, .qdc).
---

# QualCoder

## Overview

QualCoder (Colin Curtain and contributors, LGPL-3.0) is a Python/Qt desktop program for computer-assisted qualitative data analysis. A project is a **folder** `<name>.qda` that contains:

- `data.qda`, one SQLite database holding all text, codes, codings, cases, attributes and memos;
- `documents/`, `images/`, `audio/` and `video/` for imported files;
- `ai_data/` if the AI features are used;
- optionally `pseudonyms.json`, which is applied on import.

This skill was checked against the 4.0 release (tag `4.0`, commit b95e021, 2026-10-03, writes database `v17`) and the development branch (commit ece4747, 2026-12-03, calls itself "QualCoder 4.1", writes `v18`). Both have the same external MCP server with 30 tools.

## Choose the route first

| Task | Route |
|---|---|
| Read or **change** a project (create codes, code text, cases, attributes, annotations) | QualCoder's **MCP server**, with QualCoder running and the project open |
| Analyse a project when QualCoder is not running (frequencies, segments, overlaps, integrity) | `scripts/qualcoder_project.py`, which opens the database **read-only** |
| Codebook, segments or project for colleagues, imports | QualCoder menus (see "Exchange, import and export") |
| Anything else | The QualCoder GUI; tell the user which menu to use |

**Never write to `data.qda` with sqlite3 or a script.**
- QualCoder caches state and holds the file open. Hand-made rows easily get the wrong position units, owner or date format.
- A one-sided change (for example deleting a code but not its codings) leaves orphans.
- MCP writes are recorded for undo; direct writes are not.
- If the user insists, work on a copy, with QualCoder closed.

## Setting up the MCP server (agent access to a running QualCoder)

1. In QualCoder: **AI > Settings** (Settings dialog, "AI Integration").
   - Tick **"allow external MCP access"** and accept the privacy notice. This sets `mcp_external_enabled` and `external_mcp_notice_acknowledged` in `~/.qualcoder/config.ini`.
   - Choose the **AI permissions** level (`ai_permissions`): Read-only (0), Sandboxed (1, the default) or Full access (2).
   - Then open the project. The server starts even without a project, but every read and tool call fails until one is open.
2. The server listens on `http://127.0.0.1:47363/mcp` (Streamable HTTP, stateless).
   - It binds to localhost only and has **no authentication**, so any local process can use it while it is on.
   - The port comes from `mcp_external_port` in `config.ini` and has no GUI control.
3. Connect the client:

```bash
# Claude Code (HTTP transport, direct)
claude mcp add --transport http qualcoder http://127.0.0.1:47363/mcp
```

```jsonc
// Claude Desktop and other stdio clients: QualCoder's bridge, run with the Python that has QualCoder installed
{ "mcpServers": { "qualcoder": { "command": "/path/to/env/bin/python", "args": ["-m", "qualcoder", "--mcp-stdio"] } } }
// The bridge also accepts --port N or --url URL. It exits with an error if QualCoder is not running.
```

The Claude Desktop config file is `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS and `%APPDATA%\Claude\claude_desktop_config.json` on Windows. Restart Claude Desktop after editing it. The Windows `.exe` build of QualCoder may not provide a console Python for the bridge; a source install does.

4. Call `project_get_status` first. It returns the project name, the active coder, `ai_permission_level`, `database_version` and the QualCoder version.

**Who the writes belong to.** MCP writes are stored with owner `MCP: <client name>`, not the user's coder name. Through the stdio bridge that is always `MCP: qualcoder-mcp-stdio`. The user can therefore review, filter, compare or hide the agent's codings as a separate coder.

**Permission levels** (checked per tool name):
- **Read-only:** status, reading and search, plus the delete *previews*.
- **Sandboxed adds creation:** `codes_create_category`, `codes_create_code`, `codes_create_text_coding`, `annotations_create`, `cases_create_case`, `cases_link_text_to_case`.
- **Full access adds** every update, move and delete tool, plus the case and document attribute tools.

The GUI tooltip says Sandboxed cannot change the user's own codes. The server enforces only the per-tool level, so ask before using Full access and prefer Sandboxed.

## MCP tools and resources (identical in 4.0 and the development branch)

All objects are identified by integer IDs: `cid` (code), `catid` (category), `fid` (document), `ctid` (text coding), `anid` (annotation), `caseid` (case), and `id` (case-text link). Names are used only to create or rename.

| Purpose | Tools |
|---|---|
| Orientation | `project_get_status`, `codes_get_tree`, `qualcoder_list_resources`, `qualcoder_read_resource` (for clients without resource support) |
| Code tree | `codes_create_category`, `codes_create_code` (with `catid` **or** `supercid`, not both; `color` is snapped to the palette), `codes_update_category`, `codes_update_code`, `codes_move_category`, `codes_move_code` |
| Text codings | `codes_create_text_coding` (`cid`, `fid`, `quote`, optional `memo`), `codes_update_text_coding` (memo only), `codes_move_text_coding`, `codes_delete_text_coding` |
| Deleting codes or categories | `codes_preview_delete_code` or `codes_preview_delete_category` returns a one-time `preview_token` and impact counts; then `codes_delete_code` or `codes_delete_category` with that token. A category delete removes its whole subtree and all codings in it. |
| Annotations | `annotations_create` (exact `quote`, or `pos0` and `pos1`), `annotations_update`, `annotations_delete` |
| Cases | `cases_create_case`, `cases_link_text_to_case` (`quote`, positions or `full_document: true`), `cases_update_case`, `cases_unlink_text_from_case`, `cases_create_attribute`, `cases_update_attributes` |
| Documents | `documents_update_document` (memo only), `documents_create_attribute`, `documents_update_attributes` |

**Resources** (JSON; paged results carry `selection.next_cursor`):
- `qualcoder://codes/tree`, `qualcoder://documents` (text sources only), `qualcoder://cases`, `qualcoder://annotations`.
- `qualcoder://documents/text/{id}`: read with `start` and `length` (default 4000, max 12000) or with `line_start` and `line_end`.
- `qualcoder://codes/segments/{cid}{?strategy,max_segments,max_chars,cursor,file_ids,case_ids,owner}`.
- `qualcoder://cases/{id}` and `qualcoder://cases/text/{id}`.
- Search: `qualcoder://search/regex{?pattern,flags,...}` needs no index. `qualcoder://search/bm25{?q}` and `qualcoder://vector/search{?q}` need the search index, and fail with "Wait briefly, then retry" while it builds.

**There is no MCP tool to import documents, code images or A/V, or delete documents.** The user does those in the GUI (Files › Manage files).

## Coding text through MCP: the reliable procedure

1. Run `codes_get_tree` and reuse existing codes. Create a new code only if the user asked for new codes.
2. Read the document with `qualcoder://documents/text/{fid}`, page by page.
3. Call `codes_create_text_coding` with a **verbatim quote** copied from that text: no paraphrase, no ellipsis, no changed quotation marks.
   - The server finds the quote in three tiers: an exact match, then a whitespace/hyphen/ligature/case-tolerant match, then fuzzy alignment (which needs the AI runtime).
   - With an exact match, **the first occurrence wins**, and the server does not check for ambiguity. For a phrase that occurs more than once, quote enough surrounding words to make it unique.
4. Check the returned `pos0`, `pos1` and `created`. A coding that already exists for the same code, positions and owner returns `created: false`.
5. For an emoji, see the next section.

## Known pitfalls (verified in the source)

- **Two position units in one database.**
  - The GUI stores `pos0`/`pos1` as Qt document positions: 0-based, end exclusive, in **UTF-16 code units**. An emoji or other character outside the Basic Multilingual Plane counts 2.
  - The MCP server computes positions with Python string indexes, which count **code points** (`fulltext.find`, `fulltext[pos0:pos1]`).
  - In a document with such characters, an MCP coding placed after one is therefore shown shifted in the GUI. QualCoder's "Update coded seltext in documents with emojis" (Special functions) treats the positions as correct and would overwrite the right `seltext` with the shifted text.
  - This is inferred from the code and was not tested in a running GUI. Before coding a document through MCP, check it for characters above U+FFFF. If any precede the target text, warn the user and have them verify those codings, or replace the emoji with text before import.
  - `qualcoder_project.py check` flags the affected rows ("Python slicing would match").
- **`seltext` can contain U+2029** (Qt's paragraph separator) where the document has a line break, because the GUI stores `selectedText()` unchanged. Treat U+2029 and `\n` as equal when comparing; the script does, and reports such rows as matching.
- **Locked database.** MCP writes retry for 8 s, then fail with "nothing was written … Do not retry until the user confirms". An open coding, report or graph window holds the lock; ask the user to close it.
- **Private memo text.** Memo text from `#####` onwards is private: it is never sent to MCP clients, and memo updates keep it.
- **Undo** (the AI chat panel's Undo button) covers MCP writes only within the session, and only if the AI runtime is loaded, which requires "Enable AI" (inferred from the code). Otherwise MCP changes can be undone only by hand or from a backup.
- **Opening a project changes it.** Every open:
  - migrates older databases in place (it adds tables and columns; there is no refusal by version);
  - deletes codings, case links, annotations and file attributes whose **source** is gone (codings of a deleted **code** are not removed and stay as orphans; `check` reports them);
  - clears dangling parents and breaks category/code cycles;
  - runs `VACUUM`.
  The backup (`<name>_BKUP_yyyymmdd_hh.qda` beside the project, `backup_on_open` default on, `backup_num` default 5) is taken **after** these steps. It is deleted on close if nothing else changed. For forensic work on a damaged project, copy the folder first and read the copy with the script, not with QualCoder.
- **Version.** The 4.0 release writes `v17`; the development branch writes `v18` (adds `coded_links`). `project.databaseversion` is raised by migrations, but `project.about` keeps the version that **created** the project. So `about` 4.0 with `v18` means a 4.0 project later opened by a development build.
- **Reports › Database queries runs arbitrary SQL on the live database.** DELETE and UPDATE are committed at once. Its built-in "CASE TEXT" query uses `substr(fulltext, pos0, …)`. SQLite's `substr` is 1-based, so each case text starts one character early: use `pos0 + 1`.

## Exchange, import and export (verified in the source)

**REFI-QDA** (Project › Export / Import), labelled experimental in QualCoder's own messages:
- **"REFI-QDA Codebook export":** writes `Codebook-<project>.qdc`. Categories become `isCodable="false"`, sub-codes are nested, memos become `<Description>`.
- **"REFI-QDA Project export":** writes `<project>.qdpx`.
  - Text, PDF, picture and A/V sources, codings, variables (numeric becomes Float, everything else Text), named cases, journals and annotations as Notes, and the project memo are exported.
  - **Not exported:** graphs, `coded_links`, sets, references, `important` flags, coder visibility, and **case links to parts of a text** (only whole-source links with positions 0/0 are written, and whole-file links stored as `0..len` are not).
  - Only the first annotation per source gets a NoteRef.
  - GUIDs are new on every export.
  - Linked (external) files are referenced as `absolute://…`, not packed.
  - Positions are written unchanged, i.e. in UTF-16 units. In documents with emoji, other programs may place codings shifted; tell the colleague to spot-check.
- **Project import** creates a new project. It warns that the function is untested for transcripts and sync points, that graphs are dropped, that all variables become text, and that a coder must be selected afterwards or codings may look uncoded. **Codebook import** merges into the open project and renames duplicates with `_2`, `_3`, ….
- To send one code's segments, the most reliable route is a **coding report export** (below). A partial `.qdpx` requires exporting from a *copy* of the project with the other codes deleted.

**Other imports:**
- **Documents** (Manage files): `.docx .odt .rtf .txt .md .htm(l) .epub .pdf` are converted to `fulltext`; `.tex` is always linked.
  - The original is copied to `documents/` and the `mediapath` is `/docs/<file>`.
  - Line endings become `\n`, and `pseudonyms.json` is applied (not to PDF).
- **Images, audio and video** are copied to `images/`, `audio/` or `video/`. A/V gets an empty transcript source `<media>.txt`, linked by `source.av_text_id`.
- **Plain-text codebook** (Project › Import › Import plain text codes list):
  - One line per code: `Category>>Subcategory>>Code<TAB>memo`.
  - `>>` follows a category and `>>>` follows a code, for sub-codes: `Trajectory>>migration>>>departure<TAB>…`.
- **Surveys** (Manage files › import survey; csv, tsv, ods, xlsx): one source per row, with optional case attributes and auto-coding by column.
- **Merge another project** (Help › Special functions):
  - Matches sources, codes and categories by name.
  - Skips cases whose name already exists.
  - Takes a `_Pre-merge` backup first.
  - Warns "Inaccurate coding positions" when a matching source's text length differs.
- **Taguette, RQDA and Sonal imports:** Taguette tags become flat codes (`tags.path` is not split).
- **References:** RIS, NBIB and the Zotero local API.

**Exports for colleagues:**
- **Coding report** (Analysis › Coding reports): choose codes, then export as csv, xlsx, html, odt, txt or IRaMuTeQ.
  - CSV is UTF-8-BOM with all fields quoted. Columns: `File|Case`, `Coder`, `Coded`, `Id`, `Codename`, `Coded_Memo`, then `Category` and optional file and case variables.
- **Codebook as ODT** (with or without memos).
- **Code frequencies and coder comparison** (`Coder_comparison.xlsx`, with kappa).
- **Co-occurrence** (`.xlsx` and `.graphml`).
- **Case and file attribute tables** (`.xlsx`).

## Data model (for reading and SQL)

| Table | Key columns | Meaning |
|---|---|---|
| `source` | `id`, `name` (unique), `fulltext`, `mediapath`, `memo`, `owner`, `date`, `av_text_id`, `risid` | A document (`fulltext` set) or a media file (`mediapath`) |
| `code_cat` | `catid`, `name` (unique), `supercatid` | A category tree |
| `code_name` | `cid`, `name` (unique), `catid`, `supercid`, `color`, `memo` | A code, in a category and/or under a parent code |
| `code_text` | `ctid`, `cid`, `fid`, `seltext`, `pos0`, `pos1`, `owner`, `date`, `memo`, `important` | Text coding; unique on (`cid`, `fid`, `pos0`, `pos1`, `owner`) |
| `code_image` | `imid`, `id`→source, `x1`, `y1`, `width`, `height`, `cid`, `pdf_page` | Image or PDF-area coding |
| `code_av` | `avid`, `id`→source, `pos0`, `pos1` (milliseconds), `cid` | Audio/video coding |
| `cases`, `case_text` | `caseid`, `name`; `caseid`, `fid`, `pos0`, `pos1` | Cases and the text spans linked to them |
| `attribute_type`, `attribute` | `name`, `caseOrFile`, `valuetype`; `name`, `attr_type`, `value`, `id` | Attributes of cases or files; values are stored as text |
| `annotation`, `journal`, `coded_links` (v18) | | Annotations, journals (memos), links between coded items |
| `coder_names` and the views `code_text_visible`, `code_image_visible`, `code_av_visible`, `annotation_visible` | | Coders and their visibility; the views hide coders set to invisible |

- **Owner is the coder.** Inter-coder agreement is in Reports › Compare coders, which reports per-code agreement percentages and Cohen's kappa (`reports.py`).
- **Dates** are local time in `YYYY-MM-DD HH:MM:SS`.
- **Media paths:**
  - NULL means text that exists only in the database (typed or created in QualCoder, transcripts).
  - `/images/x`, `/audio/x` and `/video/x` are in those folders. `/docs/x` is in **`documents/`**.
  - `docs:`, `images:`, `audio:` or `video:` followed by an absolute path is a linked file on the owner's computer.

To cut a segment correctly in Python:

```python
def qc_slice(text, pos0, pos1):  # QualCoder GUI positions are UTF-16 units
    b = text.encode("utf-16-le"); return b[2*pos0:2*pos1].decode("utf-16-le")
```

## Offline analysis script

```bash
S=<this skill's folder>/scripts/qualcoder_project.py   # stdlib only; opens data.qda with SQLite mode=ro
python3 -I $S info     "<project>.qda"
python3 -I $S codes    "<project>.qda" [--coder anna] [--json]    # tree with text/image/A-V counts per coder
python3 -I $S segments "<project>.qda" [--code Cost] [--coder anna] [--csv out.csv]
python3 -I $S overlap  "<project>.qda" [--coder anna] [--across-coders] [--json]
python3 -I $S check    "<project>.qda" [--json]                  # exit 1 on errors
```

- `codes` shows text segments and text documents per code, and segments/documents per coder; image and A/V codings are counted separately.
- `overlap` counts code pairs whose ranges intersect, within each coder by default.
  - `--across-coders` adds pairs from different coders, which is inter-coder comparison, not co-occurrence.
  - A code paired with itself (`Transport + Transport`) means two coders coded overlapping spans with the same code.
- `check` reports:
  - codings of missing codes or sources;
  - out-of-range coding, case-link and annotation positions;
  - `seltext` mismatches;
  - missing categories or parent codes;
  - missing internal media, and JPEG/PNG files with an invalid signature;
  - unreachable linked files and missing original documents (both as warnings);
  - SQLite integrity.
- Run the script as a script (`python3 -I path/to/qualcoder_project.py`), not as an imported module, so no `__pycache__` is written into the skill folder.
- The CSV is UTF-8 with BOM, so Excel opens it correctly.

## Research ethics and method notes

- QualCoder's AI features and any MCP client send project text to the model provider the user configured. Check consent and ethics approval before an agent reads identifiable transcripts. Prefer pseudonymised imports (`pseudonyms.json`) or a local model.
- Treat agent codings as a second coder: keep them under their `MCP: …` owner, compare them with the human coder (Compare coders, kappa), and report how they were reviewed. Do not merge them into the human coder's work silently.

## References

- Curtain, C., Dröge, K., Missaghieh--Poncet, J., & Salomón, L. (2026). *QualCoder 4.0* [Computer software]. https://github.com/ccbogel/QualCoder/releases/tag/4.0
- QualCoder manual: https://qualcoder.org/
- REFI-QDA standard (project exchange between QDA programs): https://www.qdasoftware.org/
