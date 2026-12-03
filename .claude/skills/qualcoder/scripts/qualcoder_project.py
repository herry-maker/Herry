#!/usr/bin/env python3
"""Read a QualCoder project (<name>.qda folder with data.qda SQLite) without QualCoder.

Standard library only. READ-ONLY: the database is opened with SQLite's mode=ro, so this
script cannot change a project. Matches the schemas of QualCoder 4.0 (database v17, tag 4.0)
and the development branch (v18, commit ece4747); older projects work as long as the
tables used here exist. "seltext matches" treats U+2029 (Qt paragraph separator) as "\n".

Subcommands (PROJECT is the .qda folder or its data.qda file)
  info     PROJECT                         version, counts, coders, sources
  codes    PROJECT [--coder C] [--json]    code tree with text/image/A-V coding counts per coder
  segments PROJECT [--code NAME] [--coder C] [--csv FILE]
                                           coded text segments, text cut from fulltext by position
  overlap  PROJECT [--coder C] [--across-coders] [--json]
                                           code pairs whose text ranges overlap in the same source
                                           (--across-coders adds pairs between coders, incl. same code)
  check    PROJECT [--json]                integrity problems; exit 1 if any error

Positions: code_text.pos0/pos1 (also case_text, annotation) are Qt document positions,
0-based, end exclusive, counted in UTF-16 code units. Characters outside the Basic
Multilingual Plane (most emoji) count 2, so Python's fulltext[pos0:pos1] drifts after
an emoji. qc_slice() below converts correctly.
Exit codes: 0 ok, 1 check found errors, 2 usage or input error.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from urllib.parse import quote

PARA_SEP = " "  # Qt's selectedText() paragraph separator, sometimes stored in seltext


def die(msg: str):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def connect(project: str) -> sqlite3.Connection:
    path = project
    if os.path.isdir(project):
        path = os.path.join(project, "data.qda")
    if not os.path.isfile(path):
        die(f"no data.qda found at {project}")
    con = sqlite3.connect(f"file:{quote(os.path.abspath(path))}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def has_table(con, name: str) -> bool:
    return con.execute("select 1 from sqlite_master where name=?", (name,)).fetchone() is not None


def qc_slice(text: str, pos0: int, pos1: int) -> str:
    """Cut text by Qt (UTF-16) positions."""
    data = text.encode("utf-16-le")
    return data[2 * pos0 : 2 * pos1].decode("utf-16-le", errors="replace")


def qc_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def norm(s: str | None) -> str:
    return (s or "").replace(PARA_SEP, "\n")


def category_paths(con) -> dict[int, str]:
    cats = {r["catid"]: (r["name"], r["supercatid"]) for r in con.execute("select catid, name, supercatid from code_cat")}
    out = {}
    for catid in cats:
        parts, seen, cur = [], set(), catid
        while cur is not None and cur in cats and cur not in seen:
            seen.add(cur)
            parts.append(cats[cur][0])
            cur = cats[cur][1]
        out[catid] = " > ".join(reversed(parts))
    return out


def code_table(con) -> dict[int, dict]:
    paths = category_paths(con)
    cols = [r[1] for r in con.execute("pragma table_info(code_name)")]
    sup = "supercid" if "supercid" in cols else "NULL as supercid"
    codes = {}
    for r in con.execute(f"select cid, name, catid, color, memo, {sup} from code_name"):
        codes[r["cid"]] = {"cid": r["cid"], "name": r["name"], "category": paths.get(r["catid"], ""),
                           "catid": r["catid"], "supercid": r["supercid"], "color": r["color"], "memo": r["memo"]}
    return codes


def text_segments(con, code: str | None = None, coder: str | None = None):
    codes = code_table(con)
    sources = {r["id"]: r for r in con.execute("select id, name, fulltext, mediapath from source")}
    sql = "select ctid, cid, fid, seltext, pos0, pos1, owner, date, memo, important from code_text"
    for r in con.execute(sql + " order by fid, pos0, pos1"):
        c = codes.get(r["cid"])
        if code and (not c or c["name"] != code):
            continue
        if coder and r["owner"] != coder:
            continue
        s = sources.get(r["fid"])
        full = s["fulltext"] if s else None
        cut = qc_slice(full, r["pos0"], r["pos1"]) if full is not None and r["pos0"] is not None else None
        yield {
            "ctid": r["ctid"], "code": c["name"] if c else None, "category": c["category"] if c else None,
            "cid": r["cid"], "fid": r["fid"], "source": s["name"] if s else None,
            "pos0": r["pos0"], "pos1": r["pos1"], "coder": r["owner"], "date": r["date"],
            "text": cut, "seltext_matches": cut is not None and norm(cut) == norm(r["seltext"]),
            "seltext": r["seltext"], "memo": r["memo"], "important": r["important"],
        }


# ── subcommands ──────────────────────────────────────────────────────────────
def cmd_info(con) -> int:
    p = con.execute("select * from project").fetchone()
    print(f"database version: {p['databaseversion']}  created: {p['date']}  by QualCoder {p['about']}  last coder: {p['codername']}")
    for t in ("source", "code_cat", "code_name", "code_text", "code_image", "code_av", "cases", "case_text",
              "attribute", "annotation", "journal", "coded_links"):
        if has_table(con, t):
            print(f"  {t:12} {con.execute(f'select count(*) from {t}').fetchone()[0]}")
    if has_table(con, "coder_names"):
        rows = con.execute("select name, visibility from coder_names order by name").fetchall()
        print("coders: " + ", ".join(f"{r['name']}{'' if r['visibility'] else ' (hidden)'}" for r in rows))
    print("sources:")
    for r in con.execute("select id, name, mediapath, length(fulltext) as n from source order by id"):
        kind = "text" if r["mediapath"] is None else r["mediapath"].split(":")[0] if ":" in (r["mediapath"] or "") else "media"
        print(f"  [{r['id']}] {r['name']}  ({kind}{', ' + str(r['n']) + ' chars' if r['n'] else ''}{', ' + r['mediapath'] if r['mediapath'] else ''})")
    return 0


def cmd_codes(con, coder: str | None, as_json: bool) -> int:
    codes = code_table(con)
    counts = defaultdict(lambda: defaultdict(Counter))  # cid -> coder -> Counter(kind)
    docs = defaultdict(set)
    text_docs = defaultdict(set)
    coder_docs = defaultdict(lambda: defaultdict(set))
    for kind, table, fcol in (("text", "code_text", "fid"), ("image", "code_image", "id"), ("av", "code_av", "id")):
        if not has_table(con, table):
            continue
        for r in con.execute(f"select cid, owner, {fcol} as fid from {table}"):
            if coder and r["owner"] != coder:
                continue
            counts[r["cid"]][r["owner"]][kind] += 1
            docs[r["cid"]].add(r["fid"])
            if kind == "text":
                text_docs[r["cid"]].add(r["fid"])
                coder_docs[r["cid"]][r["owner"]].add(r["fid"])
    rows = []
    for cid, c in sorted(codes.items(), key=lambda kv: (kv[1]["category"], kv[1]["name"].lower())):
        per = {o: {**dict(k), "text_documents": len(coder_docs[cid][o])} for o, k in counts.get(cid, {}).items()}
        rows.append({**{k: c[k] for k in ("cid", "name", "category")},
                     "text": sum(k.get("text", 0) for k in per.values()),
                     "image": sum(k.get("image", 0) for k in per.values()),
                     "av": sum(k.get("av", 0) for k in per.values()),
                     "text_documents": len(text_docs.get(cid, ())), "all_sources": len(docs.get(cid, ())),
                     "by_coder": per})
    if as_json:
        json.dump(rows, sys.stdout, indent=2, ensure_ascii=False)
        print()
        return 0
    print(f"{'category':28} {'code':22} {'text':>5} {'docs':>4} {'image':>5} {'a/v':>4}  by coder: text segments/docs")
    for r in rows:
        by = ", ".join(f"{o}={k.get('text', 0)}/{k['text_documents']}" for o, k in sorted(r["by_coder"].items()) if k.get("text"))
        print(f"{r['category'][:28]:28} {r['name'][:22]:22} {r['text']:>5} {r['text_documents']:>4} {r['image']:>5} {r['av']:>4}  {by}")
    return 0


def cmd_segments(con, code, coder, csv_path) -> int:
    rows = list(text_segments(con, code, coder))
    if csv_path:
        keys = ["ctid", "code", "category", "source", "pos0", "pos1", "coder", "date", "text", "seltext_matches", "memo"]
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow({**r, "text": norm(r["text"])})
        print(f"{len(rows)} segments written to {csv_path}")
        return 0
    for r in rows:
        flag = "" if r["seltext_matches"] else "  [seltext differs]"
        print(f"#{r['ctid']} {r['code']} | {r['source']} [{r['pos0']}:{r['pos1']}] | {r['coder']}{flag}")
        print(f"    {norm(r['text'])!r}")
    return 0


def cmd_overlap(con, coder, as_json, across=False) -> int:
    segs = [s for s in text_segments(con, coder=coder) if s["code"]]
    pairs = Counter()
    examples = {}
    by_src = defaultdict(list)
    for s in segs:
        by_src[s["fid"]].append(s)
    for fid, ss in by_src.items():
        for a, b in itertools.combinations(ss, 2):
            if a["coder"] != b["coder"] and not across:
                continue
            if a["cid"] == b["cid"] and a["coder"] == b["coder"]:
                continue  # same code, same coder: not a pair
            if a["pos0"] < b["pos1"] and b["pos0"] < a["pos1"]:
                key = tuple(sorted((a["code"], b["code"])))
                pairs[key] += 1
                examples.setdefault(key, f"{a['source']} #{a['ctid']}/{a['coder']} & #{b['ctid']}/{b['coder']}")
    rows = [{"code_a": k[0], "code_b": k[1], "overlaps": n, "example": examples[k]} for k, n in pairs.most_common()]
    if as_json:
        json.dump(rows, sys.stdout, indent=2, ensure_ascii=False)
        print()
    else:
        scope = ("pairs from different coders included; a code paired with itself = coders agree on that span"
                 if across else "same coder only")
        print(f"Overlapping text codings (same source, ranges intersect, {scope}):")
        if not rows:
            print("  (none)")
        for r in rows:
            print(f"  {r['code_a']} + {r['code_b']}: {r['overlaps']}   e.g. {r['example']}")
    return 0


def cmd_check(con, project: str, as_json: bool) -> int:
    probs = []

    def add(sev, kind, detail):
        probs.append({"severity": sev, "problem": kind, "detail": detail})

    codes = code_table(con)
    cats = {r["catid"] for r in con.execute("select catid from code_cat")}
    srcs = {r["id"]: r for r in con.execute("select id, name, fulltext, mediapath from source")}
    for s in text_segments(con):
        where = f"code_text ctid={s['ctid']}"
        if s["code"] is None:
            add("error", "coding of a missing code", f"{where}: cid={s['cid']}")
        if s["source"] is None:
            add("error", "coding of a missing source", f"{where}: fid={s['fid']}")
            continue
        full = srcs[s["fid"]]["fulltext"]
        if full is None:
            add("error", "text coding on a source without text", where)
            continue
        if not (0 <= s["pos0"] < s["pos1"] <= qc_len(full)):
            add("error", "position out of range", f"{where}: [{s['pos0']}:{s['pos1']}] in {qc_len(full)} UTF-16 units")
        elif not s["seltext_matches"]:
            py = full[s["pos0"]:s["pos1"]]
            hint = " (Python slicing would match: positions are code points, not UTF-16)" if norm(py) == norm(s["seltext"]) else ""
            add("warning", "seltext differs from text at position", f"{where}{hint}")
    for c in codes.values():
        if c["catid"] is not None and c["catid"] not in cats:
            add("error", "code in a missing category", f"{c['name']} catid={c['catid']}")
        if c["supercid"] is not None and c["supercid"] not in codes:
            add("error", "sub-code of a missing code", f"{c['name']} supercid={c['supercid']}")
    for t, col in (("code_image", "id"), ("code_av", "id"), ("case_text", "fid"), ("annotation", "fid")):
        if has_table(con, t):
            for r in con.execute(f"select {col} as f from {t}"):
                if r["f"] not in srcs:
                    add("error", f"{t} row points to a missing source", f"{col}={r['f']}")
    for t in ("code_image", "code_av"):
        if has_table(con, t):
            for r in con.execute(f"select cid from {t}"):
                if r["cid"] not in codes:
                    add("error", f"{t} row of a missing code", f"cid={r['cid']}")
    for t in ("case_text", "annotation"):
        if has_table(con, t):
            for r in con.execute(f"select rowid, fid, pos0, pos1 from {t}"):
                src = srcs.get(r["fid"])
                if src is None or src["fulltext"] is None or r["pos0"] is None:
                    continue
                if not (0 <= r["pos0"] <= r["pos1"] <= qc_len(src["fulltext"])):
                    add("error", f"{t} position out of range", f"rowid={r['rowid']}: [{r['pos0']}:{r['pos1']}] in {src['name']}")
    root = project if os.path.isdir(project) else os.path.dirname(project)
    magic = {(".jpg", ".jpeg"): b"\xff\xd8\xff", (".png",): b"\x89PNG\r\n\x1a\n"}
    for s in srcs.values():
        mp = s["mediapath"]
        if not mp:
            continue
        if mp.startswith("/"):  # stored inside the project folder; /docs/ means the documents/ folder
            rel = "documents/" + mp[6:] if mp.startswith("/docs/") else mp.lstrip("/")
            if not os.path.exists(os.path.join(root, rel)):
                if mp.startswith("/docs/") and s["fulltext"] is not None:
                    add("warning", "original document file missing", f"{s['name']}: {mp} (text is still in the database)")
                else:
                    add("error", "internal media file missing", f"{s['name']}: {mp}")
            else:
                full_path = os.path.join(root, rel)
                for exts, sig in magic.items():
                    if full_path.lower().endswith(exts):
                        with open(full_path, "rb") as fh:
                            head = fh.read(4096)
                        if not head.startswith(sig) or os.path.getsize(full_path) < 100:
                            add("warning", "image file looks invalid", f"{s['name']}: {mp} ({os.path.getsize(full_path)} bytes)")
        elif ":" in mp:  # linked file outside the project: docs:/abs/path, images:..., audio:..., video:...
            target = mp.split(":", 1)[1]
            if not os.path.exists(target):
                add("warning", "linked external file not found here", f"{s['name']}: {target} (may exist on the owner's computer)")
    try:
        ok = con.execute("pragma integrity_check").fetchone()[0]
        if ok != "ok":
            add("error", "SQLite integrity check failed", ok)
    except sqlite3.DatabaseError as err:
        add("error", "SQLite error", str(err))
    if as_json:
        json.dump(probs, sys.stdout, indent=2, ensure_ascii=False)
        print()
    else:
        for p in probs:
            print(f"{p['severity'].upper()} [{p['problem']}] {p['detail']}")
        errors = sum(p["severity"] == "error" for p in probs)
        print(f"{errors} error(s), {len(probs) - errors} warning(s)." if probs else "No problems found.")
    return 1 if any(p["severity"] == "error" for p in probs) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("info"); s.add_argument("project")
    s = sub.add_parser("codes"); s.add_argument("project"); s.add_argument("--coder"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("segments"); s.add_argument("project"); s.add_argument("--code"); s.add_argument("--coder"); s.add_argument("--csv")
    s = sub.add_parser("overlap"); s.add_argument("project"); s.add_argument("--coder"); s.add_argument("--json", action="store_true")
    s.add_argument("--across-coders", action="store_true", help="also pair codings by different coders (inter-coder comparison, not co-occurrence)")
    s = sub.add_parser("check"); s.add_argument("project"); s.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    con = connect(a.project)
    if a.cmd == "info":
        return cmd_info(con)
    if a.cmd == "codes":
        return cmd_codes(con, a.coder, a.json)
    if a.cmd == "segments":
        return cmd_segments(con, a.code, a.coder, a.csv)
    if a.cmd == "overlap":
        return cmd_overlap(con, a.coder, a.json, a.across_coders)
    return cmd_check(con, a.project, a.json)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except sqlite3.Error as exc:
        print(f"error: SQLite: {exc}", file=sys.stderr)
        sys.exit(2)
