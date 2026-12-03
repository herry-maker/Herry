---
name: obsidian-quadro
description: Use when a task involves Quadro (github.com/chrisgrieser/obsidian-quadro), the Obsidian plugin for qualitative data analysis, or an Obsidian vault with Codes/, Extractions/ and Analysis/ folders and ^id- block IDs - setting up a QDA project, coding interview transcripts, Grounded Theory coding, Gläser & Laudel qualitative content analysis (extraction), counting codes or code co-occurrence, checking or repairing links between data and code files, renaming, merging or deleting codes, exporting extractions to CSV, or reading progress.json and the theoretical-saturation chart.
---

# Quadro (Obsidian QDA plugin)

## Overview

Quadro (Chris Grieser, MIT licence) turns an Obsidian vault into a qualitative data analysis tool.
Everything is plain Markdown: a coding is a **pair of links**, one in the data and one in the code.
There is no database, so an agent can read and analyse a vault directly. It must also keep both sides of every link in step when it edits.

Quadro supports two methods:

- **Coding** (Grounded Theory style, after Glaser & Strauss 1967): a paragraph is linked to one or more Code Files.
- **Extraction** (extractive qualitative content analysis after Gläser & Laudel 2019): a paragraph becomes a structured note whose properties are the dimensions of an Extraction Type.

This skill was checked against Quadro 1.30.0 (commit 80bb5a5, 2026-11-17; Obsidian ≥ 1.10.0, desktop and mobile) and the official example vault (`chrisgrieser/quadro-example-vault`, commit aa6e98f).
**The README is out of date on several file formats; this page follows the source code.** See "README versus source" below.

## Quick start for agents

```bash
S=<this skill's folder>/scripts/quadro_vault.py   # e.g. .claude/skills/obsidian-quadro/scripts/quadro_vault.py from the repo root
python3 -I $S scan  "<vault>"            # file types, code table, co-occurrence, extraction types (--json available)
python3 -I $S check "<vault>"            # both sides of every link; exit 1 on errors, warnings allowed
python3 -I $S export-csv "<vault>" --out /tmp/csv      # same layout as Quadro's own CSV export
python3 -I $S assign "<vault>" "Interviews/B.md" "Health/Access" --match "no pharmacy"   # preview
python3 -I $S assign ... --write [--log-progress]       # write both sides exactly as Quadro would
```

Run `check` before and after any edit. `scan` counts only lines that end in a block ID, because a link without an ID is a mention (for example in an analysis note or a search query), not a coding.
Report code frequencies from the data side (the `paragraphs` column). If the Code File embeds differ, say so: that is what Quadro's own "(Nx)" count shows, and the difference points to a one-sided coding.

## How Quadro decides what a file is

The rules are applied in this order (`src/shared/validation.ts`):

| Rule | Type |
|---|---|
| Not `.md` | ignored |
| File name is `Template.md` (in any folder) | Template |
| Path contains `pre-merge-backups` | Backup (ignored everywhere) |
| Path starts with `<coding folder>/` (default `Codes/`) | Code File |
| Path starts with `<extraction folder>/` (default `Extractions/`) | Extraction File |
| Any other Markdown file, **including notes in `Analysis/` and the vault README** | Data File |

Folders come from `.obsidian/plugins/quadro/data.json` (`coding.folder`, `extraction.folder`, `analysis.folder`). Use the defaults only when that file is absent.
The full code name is the path below the coding folder without `.md`: `Codes/Health/Access.md` is the code `Health/Access`. Subfolders act as code groups.
An Extraction Type is a direct subfolder of the extraction folder that contains a `Template.md`.

## File formats (what Quadro 1.30.0 writes)

**Data File.** Quadro adds links and the block ID to the *last line* of the paragraph. A list item is its own paragraph.

```markdown
The clinic is far away and ==the bus takes two hours== each way. [[Access|Health/Access]] [[Barrier 001]] ^id-2026-11-20--10-16-40
```

- New block IDs have the form `^id-YYYY-MM-DD--HH-mm-ss` in local time. An existing ID at the end of the line is reused, so later codes go before it.
- The link text follows Obsidian's "New link format" setting (`newLinkFormat` in `.obsidian/app.json`; the default is the shortest unique path). The alias is the full code; when it equals the link text Obsidian writes no alias, as in the example vault: `[[Trust]]`, but `[[Access|Health/Access]]`. Treat `[[Trust|Trust]]` (hand edits, other tools) as the same coding. Quadro forces wikilinks.
- The alias is only a label. Quadro resolves the link path, so a label can go stale after a move without breaking anything.
- A text selection is wrapped in `==highlight==`. This is visual only, because the unit of coding is always the whole paragraph.

**Code File** (`Codes/<group>/<name>.md`): the template's frontmatter plus a description, then one embed per coded paragraph, using the vault path without `.md`.

```markdown
---
code description: "Physical or practical access to services"
---

![[Interviews/Interview A#^id-2026-11-20--10-16-40]]
```

New codes take their frontmatter from `Codes/Template.md` if it exists. Code names have `: # ^ ? ! " * < > | [ ] \` replaced by `-`, and a code that already exists is refused.
The "(Nx)" count in Quadro's code picker counts the **embeds in the Code File**, not the links in the data. A one-sided pair therefore makes the two counts disagree.

**Extraction Type and Extraction File** (`Extractions/<Type>/Template.md`, `Extractions/<Type>/<Type> 001.md`):

```markdown
---
dimension: distance
severity: high
extraction-date: 2026-11-20T10:16
extraction-source:
  - "[[Interviews/Interview A#^id-2026-11-20--10-16-40]]"
---

**Paragraph extracted from:**
![[Interviews/Interview A#^id-2026-11-20--10-16-40]]
```

- The file number is (number of extractions of that type + 1), zero-padded to 3 digits, skipping existing names. The Data File gets `[[<Type> 001]]`.
- "Add paragraph as source to existing Extraction File" appends to the `extraction-source` list and adds one more embed. It always targets the most recently modified extraction.
- A new type's Template starts as `dimension: ` and the user replaces it with their own dimensions.
- Quadro registers the property types `extraction-date` and `merge-date` (datetime), `extraction-source` (multitext) and `code description` (text).

**`<analysis folder>/progress.json`**: action counts per day, written with `JSON.stringify(x, null, 2)`:

```json
{ "2026-11-20": { "Code File": { "new": 3, "assign": 4 }, "Extraction File": { "new": 1 }, "Data File": { "read": 1 } } }
```

Quadro reads, increments and rewrites the whole file (2-space indent, no final newline) on each action, keyed by the **local** date of the action, so a minified file becomes indented after the next action. Actions recorded:
- Code File: `new`, `assign`, `unassign`, `rename`, `merge`, `delete`.
- Extraction File: `new`, `added paragraph`, `merge`, `delete`.
- Data File: `read`, `delete`.

"Mark current Data File as read" sets `read: true` in the frontmatter.

**Legacy formats you will meet** (the example vault, older projects): accept them and do not "fix" them unasked.

- Six-digit IDs such as `^id-916559`, and `^id-240302-124012`.
- `extraction-source` as a single string, not a list.
- Links that repeat the link text as alias (`[[Trust|Trust]]`).
- `extraction-date` with seconds.
- `**Paragraph extracted from:** ![[...]]` on one line.
- Extraction files without zero padding, and a type folder named differently from the files (`compatibility challenges/compatibility challenge 1.md`).

## The invariant an agent must keep

A coding exists on **both** sides: a link to the Code File on the paragraph's ID line in the Data File, **and** an embed `![[<data path>#^<id>]]` in the Code File. Extractions are paired the same way through `extraction-source`.
Quadro does no repair pass. A pair edited on one side stays broken and is miscounted in the plugin's own UI.

Preferred order for any change:

1. **In Obsidian, with Quadro's commands.** These keep both sides in step and log progress.
2. **Offline**, with `scripts/quadro_vault.py assign --write`, or by hand following the formats above. Then run `check`.
3. Before writing, ask the user to close Obsidian (or at least the affected notes), and commit or back up the vault. Never rename or move Data Files outside Obsidian: every embed and source path uses the full vault path.

## Commands

| Command (palette name) | Default hotkey | Notes |
|---|---|---|
| Assign code to paragraph | Mod+Shift+A | Shift+Enter creates a new code from the typed query; "Bulk create new Code Files" makes many |
| Remove code from paragraph | Mod+Shift+D | Removes the link and the matching embed |
| Rename code | — | Wraps Obsidian's rename of the title |
| Delete Code File and all references to it | — | Same as trashing a Code File |
| Merge another Code File into current Code File | — | Backup first; see below |
| Extract from paragraph | Mod+Shift+E | Picks the type automatically when there is only one |
| Add paragraph as source to existing Extraction File | Mod+Shift+L | |
| Merge another Extraction File into current Extraction File | — | Same type only |
| Create new Extraction Type / Export all extractions as .csv | — | |
| Open random unread Data File / Mark current Data File as read | Mod+Shift+N / Mod+Shift+R | |
| Show data analysis progress file / Show theoretical saturation for extraction | — | |

## What Quadro does automatically, and its blind spots (verified in the source)

- **Deleting a Code or Extraction File** through Obsidian's trash: Quadro intercepts `vault.trash` and removes every link to the file from all notes (body links only), then logs `delete`.
  - It matches links whose path equals the file's **basename** or its **full path with `.md`**. With the "absolute" or "relative" link format (`[[Codes/Trust]]`, `[[../Codes/Trust]]`), the links are **not removed**.
  - Deletion with Obsidian set to "Permanently delete" probably bypasses `vault.trash`. This is an inference from the hook point and has not been tested.
  - Only the link text (and one following space) is removed. The block IDs stay on their lines, which is harmless. Quadro shows no confirmation of its own; Obsidian's "Confirm file deletion" setting still applies. The code description is lost with the file, so copy it to a memo first if it matters.
  - Run `check` afterwards: leftovers show as "unresolved link on coded line".
- **Deleting a Data File** only logs `delete`. The embeds in Code Files and the `extraction-source` entries that point to it stay, and `check` reports them as "embed to missing file".
- **Merging** (codes, or extractions of the same type):
  - Both files are copied to `<folder>/pre-merge-backups/<name> YY-MM-DD_HH-mm-ss.md`, where the folder is the coding folder or the type folder.
  - Bodies are concatenated and frontmatter is merged: empty values are filled, lists are united, and conflicting scalars are kept and listed under "#### Properties that could be not be automatically merged". `merge-date` is set.
  - Links to the merged-away file are rewritten to `[[<basename>|<full code>]]`, whatever the link format, and that file is trashed.
  - Two codes with the same basename in different groups make these links ambiguous; `check` warns about duplicate code names.
- **Renaming** a code ("Rename code" = Obsidian's edit-title command, logged as `rename`) is Obsidian's rename: Obsidian rewrites the links that change, or asks first, depending on "Automatically update internal links". Aliases keep the old label until edited.
- **Grouping** a code (`Cost` → `Financial/Cost`) means moving the file into a subfolder of `Codes/` in Obsidian's file explorer. Quadro logs nothing for a move. With shortest links and a still-unique file name, the link text does not change at all.

## CSV export

"Export all extractions as .csv" writes one file per Extraction Type, named `<analysis>/CSV Export/<Type>_YYYY-MM-DD_HH-mm-ss.csv`:

- **Columns:** `File` (the basename), then the **Template's** keys in order, then `extraction-date` and `extraction-source`. Properties that are not in the Template are dropped.
- **Quoting and separator:** every cell is quoted with `"` doubled. The separator is the `csvSeparator` setting (default `,`).
- **Values:** missing or null values become `-`; lists are joined with `; `; `[[ ]]` are stripped only from `extraction-source`.
- **Encoding:** UTF-8 without a BOM, `\n` line ends, no final newline. In Excel, import via Data › From Text/CSV.

`quadro_vault.py export-csv` reproduces this layout outside Obsidian.

## Analysis inside Obsidian

- **Co-occurrence search:** `line:("[[WebApps]]" "[[app store]]") path:Data`, typed in the search pane or a ```` ```query ```` block (from the example vault). For aliased links search for `"[[Access"`, not the label.
- **Dimension search across extractions:** `["cause of the issue": fragmentation]`.

**Theoretical saturation chart.**
- **What it computes:** for each day in `progress.json` with any extraction activity, `new / (new + added paragraph + merge + delete)` for Extraction Files, plotted with a least-squares trend line. The result is written to `<analysis>/theoretical-saturation-for-extraction.png`.
- **How to read it:** a falling ratio means new material increasingly fits existing extractions. That is a proxy for saturation, not a demonstration of it.
- **Its limits:** it counts only actions done through the plugin, skips days without extractions, and ignores codes entirely. Saturation in Grounded Theory concerns the properties of categories, not counts (Glaser & Strauss 1967; Saunders et al. 2018). Report it as a heuristic alongside a substantive argument.

## Methodological limits to state honestly

- **No sub-paragraph coding.** The unit is the paragraph. Overlapping or partial codes, multi-paragraph segments and selections already containing `==` are refused.
- **No built-in inter-coder agreement, memos or retrieval matrices.** These are built from Obsidian features (separate vaults or git branches per coder, notes, `scan --json`).
- **Quadro refuses to code Data Files whose name contains `|`, `^` or `#`.**

## README versus source (1.30.0)

| README shows | Source writes |
|---|---|
| IDs like `^id-240302-124012` | `^id-YYYY-MM-DD--HH-mm-ss` |
| Code embeds by basename | Embeds with the full vault path |
| `extraction-source` as one string | A YAML list |
| A folder called "Coding" | Default folder `Codes` |

## References

- Grieser, C. (2024). *Quadro – Qualitative Data Analysis Realized in Obsidian* [Computer software]. https://github.com/chrisgrieser/obsidian-quadro (see its CITATION.cff)
- Glaser, B. G., & Strauss, A. L. (1967). *The discovery of grounded theory*. Aldine.
- Gläser, J., & Laudel, G. (2019). The discovery of causal mechanisms: Extractive qualitative content analysis as a tool for process tracing. *Forum Qualitative Sozialforschung, 20*(3). https://doi.org/10.17169/fqs-20.3.3386 (the method the Quadro README cites)
- Saunders, B., et al. (2018). Saturation in qualitative research: exploring its conceptualization and operationalization. *Quality & Quantity, 52*, 1893–1907. https://doi.org/10.1007/s11135-017-0574-8
