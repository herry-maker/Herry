#!/usr/bin/env python3
"""Read, check and (carefully) edit an Obsidian vault coded with the Quadro plugin.

Standard library only. Mirrors the file formats written by Quadro 1.30.0
(github.com/chrisgrieser/obsidian-quadro, commit 80bb5a5). Obsidian is not needed.

Subcommands
  scan    VAULT [--json]                    files by Quadro type, code table, co-occurrence, extractions
  check   VAULT [--json]                    consistency between Data Files, Code Files and Extraction Files
  export-csv VAULT [--out DIR] [--sep ,]     one CSV per Extraction Type, same layout as Quadro's own export
  assign  VAULT DATAFILE CODE (--line N | --match TEXT) [--time ISO] [--write] [--log-progress]
                                            add a code to a paragraph on both sides, as Quadro would

Exit codes: 0 = ok (warnings allowed), 1 = check found errors, 2 = usage or input error.
`assign` only prints a preview unless --write is given. Close Obsidian (or at least the
affected notes) before writing, and keep a backup or git commit of the vault.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import itertools
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import PurePosixPath

BACKUP_DIRNAME = "pre-merge-backups"
BLOCKID_AT_EOL = re.compile(r"\s\^([\w-]+)\s*$")  # Quadro: /\^[\w-]+$/ at the end of the line
WIKILINK = re.compile(r"(!?)\[\[([^\]|#]+?)((?:#[^\]|]*)?)(?:\|([^\]]*))?\]\]")
DEFAULTS = {"coding": "Codes", "extraction": "Extractions", "analysis": "Analysis"}


def die(msg: str) -> "NoReturn":
    print(msg, file=sys.stderr)
    sys.exit(2)


# ── vault model ──────────────────────────────────────────────────────────────
class Vault:
    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        if not os.path.isdir(self.root):
            die(f"error: vault folder not found: {root}")
        self.settings = self._load_settings()
        self.link_format = self._load_link_format()
        self.files: list[str] = []  # vault-relative POSIX paths of every file
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for name in filenames:
                rel = os.path.relpath(os.path.join(dirpath, name), self.root)
                self.files.append(PurePosixPath(*rel.split(os.sep)).as_posix())
        self.files.sort()
        self._lower = {p.lower(): p for p in self.files}
        self._cache: dict[str, str] = {}

    def _load_settings(self) -> dict[str, str]:
        out = dict(DEFAULTS)
        path = os.path.join(self.root, ".obsidian", "plugins", "quadro", "data.json")
        if os.path.isfile(path):
            try:
                data = json.load(open(path, encoding="utf-8"))
                for key in DEFAULTS:
                    folder = (data.get(key) or {}).get("folder")
                    if folder:
                        out[key] = folder.strip("/")
                out["csvSeparator"] = (data.get("extraction") or {}).get("csvSeparator", ",")
            except (OSError, ValueError):
                pass
        out.setdefault("csvSeparator", ",")
        return out

    def _load_link_format(self) -> str:
        path = os.path.join(self.root, ".obsidian", "app.json")
        try:
            return json.load(open(path, encoding="utf-8")).get("newLinkFormat", "shortest")
        except (OSError, ValueError):
            return "shortest"

    def read(self, rel: str) -> str:
        if rel not in self._cache:
            with open(os.path.join(self.root, rel), encoding="utf-8", newline="") as fh:
                self._cache[rel] = fh.read()
        return self._cache[rel]

    # Quadro's typeOfFile(), in the same order.
    def type_of(self, rel: str) -> str:
        if not rel.endswith(".md"):
            return "Not Markdown"
        if PurePosixPath(rel).name == "Template.md":
            return "Template"
        if BACKUP_DIRNAME in rel:
            return "Backup"
        if rel.startswith(self.settings["coding"] + "/"):
            return "Code File"
        if rel.startswith(self.settings["extraction"] + "/"):
            return "Extraction File"
        return "Data File"

    def of_type(self, kind: str) -> list[str]:
        return [p for p in self.files if self.type_of(p) == kind]

    def full_code(self, code_path: str) -> str:
        return code_path[len(self.settings["coding"]) + 1 : -3]

    # Approximation of Obsidian's metadataCache.getFirstLinkpathDest().
    def resolve(self, linkpath: str, source: str) -> str | None:
        linkpath = linkpath.strip()
        if not linkpath:
            return None
        cand = linkpath if PurePosixPath(linkpath).suffix else linkpath + ".md"
        src_dir = PurePosixPath(source).parent
        if cand.startswith("./") or cand.startswith("../"):
            joined = os.path.normpath((src_dir / cand).as_posix()).replace(os.sep, "/")
            return self._lower.get(joined.lower())
        hit = self._lower.get(cand.lower())
        if hit:
            return hit
        suffix = "/" + cand.lower()
        matches = [p for p in self.files if p.lower().endswith(suffix)]
        if not matches:
            return None
        same_dir = [p for p in matches if PurePosixPath(p).parent == src_dir]
        return (same_dir or sorted(matches, key=lambda p: (p.count("/"), p)))[0]

    def link_text(self, target: str, source: str) -> str:
        """Link path as Obsidian's generateMarkdownLink() would write it (without .md)."""
        no_ext = target[:-3] if target.endswith(".md") else target
        if self.link_format == "absolute":
            return no_ext
        if self.link_format == "relative":
            rel = os.path.relpath(target, PurePosixPath(source).parent.as_posix() or ".")
            rel = rel.replace(os.sep, "/")
            return rel[:-3] if rel.endswith(".md") else rel
        base = PurePosixPath(no_ext).name
        same_name = [p for p in self.files if PurePosixPath(p).stem == base and p.endswith(".md")]
        return base if len(same_name) == 1 else no_ext


def split_frontmatter(text: str) -> tuple[str, str, int]:
    """Return (frontmatter_text, body, line_offset_of_body)."""
    if text.startswith("---\n") or text.startswith("---\r\n"):
        lines = text.splitlines(keepends=True)
        for i in range(1, len(lines)):
            if lines[i].rstrip("\r\n") == "---":
                return "".join(lines[1:i]), "".join(lines[i + 1 :]), i + 1
    return "", text, 0


def parse_simple_yaml(fm: str) -> dict:
    """Enough YAML for Quadro properties: scalars, quoted strings, block and flow lists."""
    out: dict = {}
    key = None
    for raw in fm.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^([^\s-][^:]*):\s*(.*)$", raw)
        if m and not raw.startswith(" "):
            key, val = m.group(1).strip(), m.group(2).strip()
            if val == "":
                out[key] = None
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                out[key] = [_unquote(v.strip()) for v in next(csv.reader([inner], skipinitialspace=True))] if inner else []
            else:
                out[key] = _scalar(val)
            continue
        m = re.match(r"^\s*-\s*(.*)$", raw)
        if m and key is not None:
            if not isinstance(out.get(key), list):
                out[key] = []
            out[key].append(_scalar(m.group(1).strip()))
    return out


def _unquote(v: str) -> str:
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1].replace('\\"', '"') if v[0] == '"' else v[1:-1].replace("''", "'")
    return v


def _scalar(v: str):
    if v.startswith(("\"", "'")):
        return _unquote(v)
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v


# ── extraction of codings ────────────────────────────────────────────────────
def paragraph_text(lines: list[str], idx: int) -> str:
    """Text of the paragraph whose last line is lines[idx], with links and the ID removed."""
    is_list = re.match(r"^\s*([-*+]|\d+[.)])\s", lines[idx]) is not None
    start = idx
    if not is_list:
        while start > 0 and lines[start - 1].strip() and not re.match(r"^\s*([-*+]|\d+[.)])\s", lines[start - 1]):
            start -= 1
    text = " ".join(l.strip() for l in lines[start : idx + 1])
    text = BLOCKID_AT_EOL.sub("", " " + text).strip()
    text = WIKILINK.sub("", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def scan_data_files(v: Vault):
    """Yield one dict per Data File line that carries links to Code or Extraction Files."""
    for path in v.of_type("Data File"):
        text = v.read(path)
        _, body, off = split_frontmatter(text)
        lines = body.split("\n")
        ids_seen = Counter()
        for i, line in enumerate(lines):
            m = BLOCKID_AT_EOL.search(" " + line)
            block = m.group(1) if m else None
            if block:
                ids_seen[block] += 1
            codes, extractions, unresolved = [], [], []
            for lm in WIKILINK.finditer(line):
                if lm.group(1):  # embeds are not codings
                    continue
                target = v.resolve(lm.group(2), path)
                if target is None:
                    unresolved.append(lm.group(0))
                kind = v.type_of(target) if target else None
                if kind == "Code File":
                    codes.append(target)
                elif kind == "Extraction File":
                    extractions.append(target)
            if block and unresolved:
                yield {"file": path, "line": off + i + 1, "unresolved": unresolved}
            if codes or extractions:
                yield {
                    "file": path,
                    "line": off + i + 1,
                    "block": block,
                    "codes": codes,
                    "extractions": extractions,
                    "text": paragraph_text(lines, i),
                }
        for block, n in ids_seen.items():
            if n > 1:
                yield {"file": path, "duplicate_block": block, "count": n}


def embeds_in(v: Vault, path: str):
    """(target_path_or_None, raw_linkpath, block_id_or_None, line_no) for every embed with a subpath."""
    text = v.read(path)
    for n, line in enumerate(text.split("\n"), start=1):
        for lm in WIKILINK.finditer(line):
            if not lm.group(1):
                continue
            sub = lm.group(3) or ""
            block = sub[2:] if sub.startswith("#^") else None
            yield v.resolve(lm.group(2), path), lm.group(2), block, n


def block_lines(v: Vault, path: str) -> dict[str, list[str]]:
    """block id -> list of link targets on that line (resolved), for one Data File."""
    out: dict[str, list[str]] = {}
    for line in v.read(path).split("\n"):
        m = BLOCKID_AT_EOL.search(" " + line)
        if not m:
            continue
        targets = [v.resolve(lm.group(2), path) for lm in WIKILINK.finditer(line) if not lm.group(1)]
        out.setdefault(m.group(1), []).extend(t for t in targets if t)
    return out


# ── subcommands ──────────────────────────────────────────────────────────────
def cmd_scan(v: Vault, as_json: bool) -> int:
    all_rows = [r for r in scan_data_files(v) if "codes" in r]  # skips duplicate/unresolved records
    rows = [r for r in all_rows if r["block"]]  # a coding always ends in a block ID
    unanchored = [r for r in all_rows if not r["block"]]
    per_code = defaultdict(lambda: {"paragraphs": 0, "files": set()})
    pairs = Counter()
    for r in rows:
        codes = sorted(set(r["codes"]))
        for c in codes:
            per_code[c]["paragraphs"] += 1
            per_code[c]["files"].add(r["file"])
        for a, b in itertools.combinations(codes, 2):
            pairs[(v.full_code(a), v.full_code(b))] += 1
    code_files = v.of_type("Code File")
    table = []
    for c in code_files:
        d = per_code.get(c, {"paragraphs": 0, "files": set()})
        fm = parse_simple_yaml(split_frontmatter(v.read(c))[0])
        table.append({
            "code": v.full_code(c),
            "paragraphs": d["paragraphs"],
            "data_files": len(d["files"]),
            "embeds_in_code_file": sum(1 for t, _, _, _ in embeds_in(v, c) if t and v.type_of(t) == "Data File"),
            "description": fm.get("code description"),
        })
    table.sort(key=lambda r: (-r["paragraphs"], r["code"]))
    ext_root = v.settings["extraction"]
    types = sorted({PurePosixPath(p).parent.as_posix() for p in v.files
                    if p.startswith(ext_root + "/") and PurePosixPath(p).name == "Template.md"
                    and PurePosixPath(p).parent.parent.as_posix() == ext_root})
    extraction_types = [{"type": PurePosixPath(t).name,
                         "extractions": sum(1 for p in v.of_type("Extraction File") if PurePosixPath(p).parent.as_posix() == t)}
                        for t in types]
    summary = {
        "settings": v.settings,
        "link_format": v.link_format,
        "counts": {k: len(v.of_type(k)) for k in ("Data File", "Code File", "Extraction File", "Template", "Backup")},
        "codes": table,
        "co_occurrence": [{"code_a": a, "code_b": b, "paragraphs": n} for (a, b), n in pairs.most_common()],
        "extraction_types": extraction_types,
        "coded_paragraphs": sum(1 for r in rows if r["codes"]),
        "links_without_block_id": [f"{r['file']}:{r['line']}" for r in unanchored],
    }
    if as_json:
        json.dump(summary, sys.stdout, indent=2, ensure_ascii=False, default=sorted)
        print()
        return 0
    print(f"Folders: codes={v.settings['coding']!r} extractions={v.settings['extraction']!r} analysis={v.settings['analysis']!r}; link format: {v.link_format}")
    print("Files: " + ", ".join(f"{k}={n}" for k, n in summary["counts"].items()))
    print(f"Coded paragraphs: {summary['coded_paragraphs']}")
    if unanchored:
        print(f"Not counted ({len(unanchored)} lines link to codes or extractions but carry no block ID, "
              "e.g. notes or queries): " + ", ".join(summary["links_without_block_id"][:5])
              + (" ..." if len(unanchored) > 5 else ""))
    print()
    print(f"{'code':40} {'paragraphs':>10} {'data files':>10} {'embeds':>7}")
    for r in table:
        print(f"{r['code']:40} {r['paragraphs']:>10} {r['data_files']:>10} {r['embeds_in_code_file']:>7}")
    print("\nCo-occurrence (same paragraph):")
    for p in summary["co_occurrence"] or [{"code_a": "(none)", "code_b": "", "paragraphs": ""}]:
        print(f"  {p['code_a']} + {p['code_b']}: {p['paragraphs']}")
    print("\nExtraction types:")
    for t in extraction_types or [{"type": "(none)", "extractions": ""}]:
        print(f"  {t['type']}: {t['extractions']}")
    return 0


def cmd_check(v: Vault, as_json: bool) -> int:
    problems: list[dict] = []

    warnings_only = {"link without block ID", "unresolved link on coded line", "duplicate code name"}

    def add(kind, where, detail):
        sev = "warning" if kind in warnings_only else "error"
        problems.append({"severity": sev, "problem": kind, "where": where, "detail": detail})

    # Data File side
    for r in scan_data_files(v):
        if "unresolved" in r:
            add("unresolved link on coded line", f"{r['file']}:{r['line']}",
                ", ".join(r["unresolved"]) + " (deleted or renamed outside Obsidian?)")
            continue
        if "duplicate_block" in r:
            add("duplicate block ID", r["file"], f"^{r['duplicate_block']} occurs {r['count']} times")
            continue
        where = f"{r['file']}:{r['line']}"
        if not r["block"]:
            add("link without block ID", where, "links to a code or extraction but has no ^id, so it is not a coding "
                "(fine for notes and queries; a problem if this is coded data)")
            continue
        for c in r["codes"]:
            hits = [b for t, _, b, _ in embeds_in(v, c) if t == r["file"] and b == r["block"]]
            if not hits:
                add("missing embed in Code File", where, f"{c} has no ![[{r['file'][:-3]}#^{r['block']}]]")
        for e in r["extractions"]:
            fm = parse_simple_yaml(split_frontmatter(v.read(e))[0])
            src = fm.get("extraction-source")
            srcs = src if isinstance(src, list) else ([src] if src else [])
            ok = False
            for s in srcs:
                m = WIKILINK.search(str(s))
                if m and v.resolve(m.group(2), e) == r["file"] and (m.group(3) or "") == "#^" + r["block"]:
                    ok = True
            if not ok:
                add("missing extraction-source", where, f"{e} does not list {r['file'][:-3]}#^{r['block']}")

    # Code File side
    for c in v.of_type("Code File"):
        for target, raw, block, n in embeds_in(v, c):
            where = f"{c}:{n}"
            if target is None:
                add("embed to missing file", where, raw)
                continue
            if v.type_of(target) != "Data File" or not block:
                continue
            lines = block_lines(v, target)
            if block not in lines:
                add("embed to missing block ID", where, f"{target} has no ^{block}")
            elif c not in lines[block]:
                add("embed without link back", where, f"line ^{block} in {target} does not link to this code")

    # Extraction File side
    for e in v.of_type("Extraction File"):
        fm = parse_simple_yaml(split_frontmatter(v.read(e))[0])
        src = fm.get("extraction-source")
        srcs = src if isinstance(src, list) else ([src] if src else [])
        if not srcs:
            add("extraction without source", e, "no extraction-source property")
        for s in srcs:
            m = WIKILINK.search(str(s))
            if not m:
                add("unparseable extraction-source", e, str(s))
                continue
            target = v.resolve(m.group(2), e)
            block = (m.group(3) or "")[2:] if (m.group(3) or "").startswith("#^") else None
            if target is None:
                add("extraction-source to missing file", e, m.group(2))
            elif block and block not in block_lines(v, target):
                add("extraction-source to missing block ID", e, f"{target} has no ^{block}")
            elif block and e not in block_lines(v, target)[block]:
                add("extraction without link back", e, f"line ^{block} in {target} does not link to this extraction")

    # Two codes with the same file name: Quadro's merge writes [[basename|code]] links,
    # and shortest-path links stop being unique.
    by_name = defaultdict(list)
    for c in v.of_type("Code File"):
        by_name[PurePosixPath(c).stem.lower()].append(c)
    for name, paths in by_name.items():
        if len(paths) > 1:
            add("duplicate code name", ", ".join(paths), "rename one; merging and short links cannot tell them apart")

    # Naming rules Quadro enforces in the editor
    for p in v.of_type("Data File"):
        if re.search(r"[|^#]", PurePosixPath(p).stem):
            add("invalid Data File name", p, "Quadro refuses to code files whose name contains | ^ or #")

    if as_json:
        json.dump(problems, sys.stdout, indent=2, ensure_ascii=False)
        print()
    elif not problems:
        print("No problems found.")
    else:
        for pr in problems:
            print(f"{pr['severity'].upper()} [{pr['problem']}] {pr['where']}: {pr['detail']}")
    errors = sum(1 for pr in problems if pr["severity"] == "error")
    if not as_json and problems:
        print(f"\n{errors} error(s), {len(problems) - errors} warning(s).")
    return 1 if errors else 0


def cmd_export_csv(v: Vault, out_dir: str | None, sep: str | None) -> int:
    sep = sep or v.settings.get("csvSeparator", ",")
    ext_root = v.settings["extraction"]
    out_dir = out_dir or os.path.join(v.root, v.settings["analysis"], "CSV Export")
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    written = []
    type_dirs = sorted({PurePosixPath(p).parent.as_posix() for p in v.files
                        if PurePosixPath(p).parent.parent.as_posix() == ext_root})
    for tdir in type_dirs:
        tpl = f"{tdir}/Template.md"
        if tpl not in v.files:
            continue
        tfm_text = split_frontmatter(v.read(tpl))[0]
        if not tfm_text.strip():
            print(f"skipped {tdir}: Template.md has no properties", file=sys.stderr)
            continue
        keys = ["File"] + [k for k in parse_simple_yaml(tfm_text)
                           if k not in ("extraction-date", "extraction-source")] + ["extraction-date", "extraction-source"]
        buf = [keys]
        for p in v.files:
            if PurePosixPath(p).parent.as_posix() != tdir or PurePosixPath(p).name == "Template.md":
                continue
            fm_text = split_frontmatter(v.read(p))[0] if p.endswith(".md") else ""
            if not fm_text.strip():
                continue
            fm = parse_simple_yaml(fm_text)
            row = []
            for k in keys:
                if k == "File":
                    row.append(PurePosixPath(p).stem)
                    continue
                val = fm.get(k)
                if val is None:
                    s = "-"
                elif isinstance(val, list):
                    s = "; ".join(_fmt(x) for x in val)
                else:
                    s = _fmt(val)
                if k == "extraction-source":
                    s = s.replace("[[", "").replace("]]", "")
                row.append(s)
            buf.append(row)
        os.makedirs(out_dir, exist_ok=True)
        name = os.path.join(out_dir, f"{PurePosixPath(tdir).name}_{stamp}.csv")
        with open(name, "w", encoding="utf-8", newline="") as fh:
            fh.write("\n".join(sep.join('"' + c.replace('"', '""') + '"' for c in r) for r in buf))
        written.append(name)
    for w in written:
        print(w)
    return 0 if written else 2


def _fmt(x) -> str:
    if isinstance(x, bool):
        return "true" if x else "false"
    return str(x)


def cmd_assign(v: Vault, data_rel: str, code: str, line_no: int | None, match: str | None,
               when: str | None, write: bool, log_progress: bool = False) -> int:
    data_rel = data_rel.replace(os.sep, "/")
    if data_rel not in v.files or v.type_of(data_rel) != "Data File":
        die(f"error: not a Data File in this vault: {data_rel}")
    if re.search(r"[|^#]", PurePosixPath(data_rel).stem):
        die("error: Quadro does not allow | ^ or # in the Data File name")
    code_rel = f"{v.settings['coding']}/{code}.md"
    if code_rel not in v.files:
        die(f"error: Code File does not exist: {code_rel} (create it first; see SKILL.md)")
    text = v.read(data_rel)
    lines = text.split("\n")
    if match is not None:
        hits = [i for i, l in enumerate(lines) if match in l]
        if len(hits) != 1:
            die(f"error: --match found {len(hits)} lines; it must find exactly one")
        idx = hits[0]
    else:
        idx = (line_no or 0) - 1
        if not 0 <= idx < len(lines):
            die("error: --line is outside the file")
    if not lines[idx].strip():
        die("error: that line is empty")
    # Move to the last line of the paragraph (list items are their own paragraph).
    is_item = lambda s: re.match(r"^\s*([-*+]|\d+[.)])\s", s) is not None
    if not is_item(lines[idx]):
        while idx + 1 < len(lines) and lines[idx + 1].strip() and not is_item(lines[idx + 1]):
            idx += 1
    eol = "\r" if lines[idx].endswith("\r") else ""  # keep CRLF files CRLF
    line = lines[idx].rstrip("\r")
    m = BLOCKID_AT_EOL.search(" " + line)
    stamp = dt.datetime.fromisoformat(when) if when else dt.datetime.now()
    if m:
        block = "^" + m.group(1)
        without = BLOCKID_AT_EOL.sub("", " " + line)[1:].rstrip()
    else:
        block = "^id-" + stamp.strftime("%Y-%m-%d--%H-%M-%S")
        if block[1:] in block_lines(v, data_rel):
            die(f"error: {block} already exists in this file; pass another --time")
        without = line.rstrip()
    for lm in WIKILINK.finditer(line):
        if not lm.group(1) and v.resolve(lm.group(2), data_rel) == code_rel:
            die("error: this paragraph already has that code")
    linktext = v.link_text(code_rel, data_rel)
    full = v.full_code(code_rel)
    link = f"[[{linktext}]]" if linktext == full else f"[[{linktext}|{full}]]"
    lines[idx] = " ".join([without, link, block]) + eol
    new_data = "\n".join(lines)

    code_text = v.read(code_rel)
    embed = f"![[{data_rel[:-3]}#{block}]]{eol}\n"
    new_code = code_text + ("" if code_text.endswith("\n") or code_text == "" else "\n") + embed

    print(f"--- {data_rel} line {idx + 1}")
    print(f"- {line}\n+ {lines[idx]}")
    print(f"--- {code_rel} (append)\n+ {embed.rstrip()}")
    if not write:
        print("\n(preview only; add --write to change the files)")
        return 0
    for rel, content in ((data_rel, new_data), (code_rel, new_code)):
        tmp = os.path.join(v.root, rel) + ".quadro-tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(content)
        os.replace(tmp, os.path.join(v.root, rel))
    if log_progress:
        prog = os.path.join(v.root, v.settings["analysis"], "progress.json")
        data = json.load(open(prog, encoding="utf-8")) if os.path.isfile(prog) else {}
        day = data.setdefault(stamp.date().isoformat(), {}).setdefault("Code File", {})  # Quadro: local date of the action
        day["assign"] = day.get("assign", 0) + 1
        os.makedirs(os.path.dirname(prog), exist_ok=True)
        with open(prog, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2, ensure_ascii=False))  # Quadro: JSON.stringify(p, null, 2)
        print("\nwritten, and one 'assign' added to progress.json.")
    else:
        print("\nwritten. progress.json was not changed (pass --log-progress to count this assignment).")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scan", "check"):
        s = sub.add_parser(name)
        s.add_argument("vault")
        s.add_argument("--json", action="store_true")
    s = sub.add_parser("export-csv")
    s.add_argument("vault")
    s.add_argument("--out", help="output folder (default: <analysis folder>/CSV Export inside the vault)")
    s.add_argument("--sep", help="separator (default: the plugin setting, else ',')")
    s = sub.add_parser("assign")
    s.add_argument("vault")
    s.add_argument("datafile", help="vault-relative path, e.g. 'Interviews/Interview B.md'")
    s.add_argument("code", help="full code: path below the codes folder without .md, e.g. 'Health/Access'")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--line", type=int, help="1-based line number of any line of the paragraph")
    g.add_argument("--match", help="text that occurs on exactly one line of the paragraph")
    s.add_argument("--time", help="timestamp for a new block ID, ISO format (default: now)")
    s.add_argument("--write", action="store_true", help="change the files (default: preview only)")
    s.add_argument("--log-progress", action="store_true", help="also count the assignment in progress.json, as Quadro does")
    a = ap.parse_args(argv)
    v = Vault(a.vault)
    if a.cmd == "scan":
        return cmd_scan(v, a.json)
    if a.cmd == "check":
        return cmd_check(v, a.json)
    if a.cmd == "export-csv":
        return cmd_export_csv(v, a.out, a.sep)
    return cmd_assign(v, a.datafile, a.code, a.line, a.match, a.time, a.write, a.log_progress)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
