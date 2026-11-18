"""Completeness check: every finding in the ledger has a disposition that really exists.

Usage: python ledger_check.py <output/X_BRD.md> [--ledger work/ledger.md] [--trace X_traceability.md]
                              [--oq X_open-questions.md] [--code <codebase root>]

The ledger (`work/ledger.md`) is a Markdown table, one row per finding:

    | ID | Finding | Evidence | Class | Disposition |
    | F-001 | Uploads must name a source | app/api/mail.py:210 | business | body: Stage 1 · Rule 1 |

Class: business | parameter | implementation. Disposition (several allowed, separated by ";"):
    body: Stage 3 · Rule 2      body: Stage 3 · Criterion 1      body: Stage 3 · Step 4
    body: 5.2 · Rule 1          (automatic workflow 5.2)          feature criterion: 4
    feature: <feature name>     nfr: <area>      actors: <actor>  objective: 2     overview
    appendix A: <parameter>     appendix C: 3    oq: 7            impl             excluded: <reason>

Checks (errors unless noted):
- every finding has an ID (unique), a class and a disposition; "excluded" has a reason;
- business and parameter findings cite evidence as path:line; with --code, each reference
  resolves to an existing file and line;
- every disposition target exists in the BRD / open-questions file, and a rule, criterion or
  Appendix C row named by a disposition carries that finding's marker;
- every rule, criterion and Appendix C row in the BRD carries a `<!-- F-… -->` marker whose IDs
  are in the ledger;
- every stage/workflow rule and criterion appears in the traceability file ("Stage 3 · Rule 2").

The ledger is looked for in work/ beside the BRD, one level up, and in the current folder.

Prints a Markdown report with coverage metrics and a summary line. Exit code: 0 = no errors,
1 = errors, or no ledger found (completeness NOT checked; --allow-missing-ledger exits 0 for
runs made before the ledger existed).
"""
import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from polish_check import cells, marker_ids, strip_markers

ITEM = re.compile(r"(?:(?:Stage|Capability)\s+(\d+)|(?:Workflow\s+)?(\d+\.\d+))"
                  r"(?:\s*[·,.:\-–]?\s*(Rule|Criterion|Step)\s+(\d+))?", re.I)
EVIDENCE = re.compile(r"([\w./\\-]+\.[A-Za-z0-9]+):(\d+)(?:-\d+)?")
KINDS = {"body", "stage", "workflow", "feature", "feature criterion", "nfr", "actors", "actor",
         "objective", "overview", "appendix a", "appendix c", "oq", "impl", "excluded", "summary", "scope"}


def read_ledger(path):
    """Returns (findings, problems). Each finding: id, finding, evidence, cls, disposition, line."""
    findings, problems = [], []
    header = None
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("|") or re.match(r"^\|[\s|:-]+\|?\s*$", line):
            continue
        c = cells(line)
        low = [x.lower() for x in c]
        if "id" in low and "disposition" in low:
            header = {name: low.index(name) for name in low}
            continue
        if not header:
            continue

        def col(name, default=""):
            for key, idx in header.items():
                if key.startswith(name) and idx < len(c):
                    return c[idx]
            return default
        findings.append({"id": col("id"), "finding": col("finding"), "evidence": col("evidence"),
                         "cls": col("class").lower(), "disposition": col("disposition"), "line": n})
    if header is None:
        problems.append("ledger has no table with ID and Disposition columns")
    return findings, problems


def index_brd(text):
    """Locations in the BRD: numbered items per stage/workflow, named rows per section, markers."""
    items = {}              # key -> set of marker IDs on that row/line, e.g. ("Stage 3", "rule", 2)
    named = defaultdict(set)  # "nfr" / "actors" / "feature" / "appendix a" -> first-cell names
    unmarked = []           # rows that should carry a marker but do not
    section, block, table, in_steps = "", "", None, False
    for n, line in enumerate(text.splitlines(), 1):
        plain = strip_markers(line).rstrip()
        if plain.startswith("## "):
            section, block, table, in_steps = plain[3:].strip(), "", None, False
            continue
        if plain.startswith("### "):
            block, table, in_steps = plain[4:].strip(), None, False
            continue
        sec, key = section.lower(), _block_key(block)
        if plain.startswith("**Steps"):
            in_steps = True
        elif plain.startswith("**"):
            in_steps = False
        if plain.startswith("|") and "---" not in plain:
            c = cells(plain)
            low = [x.lower() for x in c]
            if low and low[0] == "#":
                table = ("feature criterion" if "feature" in low and "given" in low else
                         "criterion" if "given" in low else "rule" if len(low) > 1 and low[1] == "rule" else
                         "objective" if "objective" in low else "numbered")
                continue
            if low and low[0] in ("area", "actor", "feature", "parameter (business name)", "parameter"):
                table = "named"
                continue
            if table == "named" and c and c[0]:
                kind = ("nfr" if "non-functional" in sec else "actors" if "actor" in sec else
                        "appendix a" if sec.startswith("appendix a") else "feature" if "supporting" in sec else "")
                if kind:
                    named[kind].add(c[0].lower())
                continue
            if c and re.fullmatch(r"\d+", c[0]):
                num, ids = int(c[0]), set(marker_ids(line))
                if sec.startswith("appendix c"):
                    k = ("appendix c", num)
                elif table == "feature criterion":
                    k = ("feature criterion", num)
                elif table == "objective":
                    k = ("objective", num)
                elif table in ("rule", "criterion") and key:
                    k = (key, table, num)
                else:
                    continue
                items[k] = ids
                if not ids and k[0] != "objective":
                    unmarked.append((n, _label(k)))
        elif not plain.startswith("|"):
            table = None if not plain.startswith("**") else table
            m = re.match(r"^\s*(\d+)\.\s", plain)
            if in_steps and m and key:
                items[(key, "step", int(m.group(1)))] = set(marker_ids(line))
    return items, named, unmarked


def _block_key(block):
    m = re.match(r"(?:(Stage|Capability)\s+(\d+)|(\d+\.\d+))\b", block, re.I)
    if not m:
        return ""
    return f"{m.group(1).title()} {m.group(2)}" if m.group(1) else m.group(3)


def _label(key):
    if key[0] in ("appendix c", "feature criterion", "objective"):
        return f"{key[0].title()} {key[1]}"
    return f"{key[0]} · {key[1].title()} {key[2]}"


def oq_numbers(text):
    nums = set()
    for pattern in (r"^\*\*(\d+)\.", r"^#+\s*(\d+)[.)\s]", r"^\|\s*(?:OQ-?)?(\d+)\s*\|", r"^(\d+)\.\s"):
        nums.update(int(x) for x in re.findall(pattern, text, re.M))
    return nums


def check_target(kind, target, fid, items, named, oqs, text):
    """Returns an error message, or '' when the disposition target exists."""
    t = target.strip()
    if kind in ("body", "stage", "workflow"):
        m = ITEM.search(t)
        if not m:
            return f"cannot read the location “{t}” (use e.g. “Stage 3 · Rule 2”)"
        key = f"Stage {m.group(1)}" if m.group(1) else m.group(2)
        if not m.group(3):
            if not any(k[0] in (key, f"Capability {m.group(1)}") for k in items if len(k) == 3):
                return f"{key} not found in the BRD"
            return ""
        what, num = m.group(3).lower(), int(m.group(4))
        cand = [(key, what, num), (f"Capability {m.group(1)}", what, num)] if m.group(1) else [(key, what, num)]
        hit = next((k for k in cand if k in items), None)
        if not hit:
            return f"{_label(cand[0])} not found in the BRD"
        if what in ("rule", "criterion") and fid not in items[hit]:
            return f"{_label(hit)} exists but does not carry {fid}"
        return ""
    if kind in ("appendix c", "feature criterion", "objective"):
        num = re.search(r"\d+", t)
        if not num or (kind, int(num.group())) not in items:
            return f"{kind} {t} not found in the BRD"
        if kind != "objective" and fid not in items[(kind, int(num.group()))]:
            return f"{kind.title()} {num.group()} exists but does not carry {fid}"
        return ""
    if kind in ("feature", "nfr", "actors", "actor", "appendix a"):
        group = named["actors" if kind == "actor" else kind]
        if not t or not any(t.lower() in name or name in t.lower() for name in group):
            return f"{kind} “{t}” not found in the BRD"
        return ""
    if kind == "oq":
        num = re.search(r"\d+", t)
        if not num or int(num.group()) not in oqs:
            return f"open question {t} not found in the open-questions file"
        return ""
    if kind == "excluded" and len(t) < 3:
        return "excluded without a reason"
    if kind in ("overview", "summary", "scope"):
        return "" if re.search(rf"^##\s+.*{kind}", text, re.I | re.M) else f"no {kind} section in the BRD"
    return ""


def resolve_evidence(ref, line_no, code_root):
    path = Path(code_root) / ref.replace("\\", "/")
    if not path.is_file():
        hits = list(Path(code_root).rglob(Path(ref).name)) if os.sep not in ref and "/" not in ref else []
        if len(hits) != 1:
            return f"evidence file not found: {ref}"
        path = hits[0]
    try:
        total = sum(1 for _ in path.open(encoding="utf-8", errors="ignore"))
    except OSError:
        return f"evidence file unreadable: {ref}"
    return "" if 1 <= line_no <= total else f"evidence line out of range: {ref}:{line_no} (file has {total} lines)"


def ledger_locations(brd):
    """Where a run keeps work/ledger.md: beside the BRD, one level up (output/ + work/), or in cwd."""
    seen, out = set(), []
    for base in (brd.parent, brd.parent.parent, Path.cwd()):
        p = (base / "work" / "ledger.md").resolve()
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def find_ledger(brd):
    return next((p for p in ledger_locations(brd) if p.exists()), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("brd")
    ap.add_argument("--ledger")
    ap.add_argument("--trace")
    ap.add_argument("--oq")
    ap.add_argument("--code", help="codebase root, to check that evidence references resolve")
    ap.add_argument("--allow-missing-ledger", action="store_true",
                    help="exit 0 when no ledger exists (only for runs made before the ledger was introduced)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    brd = Path(args.brd).resolve()
    prefix = brd.name[: -len("_BRD.md")] if brd.name.endswith("_BRD.md") else brd.stem
    ledger = Path(args.ledger) if args.ledger else find_ledger(brd)
    trace = Path(args.trace) if args.trace else brd.parent / f"{prefix}_traceability.md"
    oq = Path(args.oq) if args.oq else brd.parent / f"{prefix}_open-questions.md"

    print(f"# Ledger check — {brd}\n")
    if ledger is None or not ledger.exists():
        searched = ledger or " / ".join(str(p) for p in ledger_locations(brd))
        print(f"**FAILED: no ledger found** (looked for {searched}). Completeness was NOT checked.\n")
        print("Pass --ledger <path> if it is elsewhere.\n")
        print("SUMMARY errors=1 ledger=missing")
        sys.exit(0 if args.allow_missing_ledger else 1)

    text = brd.read_text(encoding="utf-8")
    findings, problems = read_ledger(ledger)
    items, named, unmarked = index_brd(text)
    oqs = oq_numbers(oq.read_text(encoding="utf-8")) if oq.exists() else set()
    errors = [f"- {p}" for p in problems]
    warnings = []
    by_kind = Counter()
    missing_evidence = 0

    ids = Counter(f["id"] for f in findings)
    for fid, n in ids.items():
        if not re.fullmatch(r"F-\d+", fid or ""):
            errors.append(f"- ledger ID “{fid}” is not of the form F-001")
        if n > 1:
            errors.append(f"- {fid} appears {n} times in the ledger")
    known = set(ids)

    for f in findings:
        fid, where = f["id"], f"{f['id']} (ledger line {f['line']})"
        if f["cls"] not in ("business", "parameter", "implementation"):
            errors.append(f"- {where}: class “{f['cls']}” must be business, parameter or implementation")
        disp = f["disposition"].strip()
        if not disp:
            errors.append(f"- {where}: no disposition — “{f['finding'][:70]}”")
            by_kind["none"] += 1
            continue
        refs = EVIDENCE.findall(f["evidence"])
        if f["cls"] in ("business", "parameter") and not refs:
            errors.append(f"- {where}: no file:line evidence for a {f['cls']} finding")
            missing_evidence += 1
        if args.code:
            for ref, line_no in refs:
                problem = resolve_evidence(ref, int(line_no), args.code)
                if problem:
                    errors.append(f"- {where}: {problem}")
        for part in [p.strip() for p in disp.split(";") if p.strip()]:
            kind, _, target = part.partition(":")
            kind = kind.strip().lower()
            if kind not in KINDS:
                errors.append(f"- {where}: unknown disposition “{part}”")
                continue
            by_kind["body" if kind in ("body", "stage", "workflow") else kind] += 1
            problem = check_target(kind, target, fid, items, named, oqs, text)
            if problem:
                errors.append(f"- {where}: {problem}")

    for line_no, label in unmarked:
        errors.append(f"- BRD line {line_no}: {label} has no ledger marker <!-- F-… -->")
    for key, marks in items.items():
        for fid in marks - known:
            errors.append(f"- BRD {_label(key)} carries {fid}, which is not in the ledger")

    trace_text = trace.read_text(encoding="utf-8") if trace.exists() else ""
    if not trace_text:
        errors.append(f"- traceability file not found: {trace}")
    else:
        flat = re.sub(r"\s+", " ", trace_text)
        for key in items:
            if len(key) == 3 and key[1] in ("rule", "criterion"):
                stage = re.escape(key[0]).replace(r"\ ", r"\s+")
                pattern = rf"(?:Workflow\s+)?{stage}\s*[·,.:\-–]?\s*{key[1]}\s+{key[2]}\b"
                if not re.search(pattern, flat, re.I):
                    errors.append(f"- {_label(key)} has no entry in the traceability file")

    total = len(findings)
    print("## Coverage\n")
    print("| Measure | Count |\n|---|---|")
    for label, value in (("Findings in the ledger", total),
                         ("→ in the BRD body", by_kind["body"]),
                         ("→ supporting features / NFR / actors / objectives / overview",
                          sum(by_kind[k] for k in ("feature", "feature criterion", "nfr", "actors", "actor",
                                                   "objective", "overview", "summary", "scope"))),
                         ("→ Appendix A (parameters)", by_kind["appendix a"]),
                         ("→ Appendix C (additional rules)", by_kind["appendix c"]),
                         ("→ open questions", by_kind["oq"]),
                         ("→ implementation only (traceability)", by_kind["impl"]),
                         ("→ excluded with a reason", by_kind["excluded"]),
                         ("Findings with no disposition", by_kind["none"]),
                         ("Business/parameter findings without evidence", missing_evidence),
                         ("BRD rules/criteria without a ledger marker", len(unmarked))):
        print(f"| {label} | {value} |")
    print("\n_A finding can have several dispositions, so the arrows may add up to more than the total._\n")
    for title, rows in (("Errors (must fix)", errors), ("Warnings", warnings)):
        print(f"## {title} ({len(rows)})\n")
        print("\n".join(rows) if rows else "- none")
        print()
    print(f"SUMMARY errors={len(errors)} findings={total} no_disposition={by_kind['none']} "
          f"unmarked={len(unmarked)}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
