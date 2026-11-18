"""Polish, fact-preservation and meaning check for a generated BRD.

Usage: python polish_check.py <BRD.md> [--draft <draft.md>] [--ledger <work/ledger.md>]

Writing checks (BRD body = everything before Appendix A): doubts in the body, prefixed IDs,
long or multi-idea rules, bracketed asides, numbers that belong in a table, long steps and
goals, code identifiers and mechanism words, section sizes.

With --draft, compares the draft and the final BRD:
- per ledger ID (the hidden `<!-- F-012 -->` markers): an ID that disappeared is a fact change
  (unless --ledger shows it moved to an open question, implementation-only or excluded); an ID
  whose material words changed is a meaning change. Material words are actions (reject, skip,
  retry, …), negations (never, not, unless, …), quantifiers (only, any, every, …), "or",
  comparisons (normalised, so "85 or above" equals "at least 85"), numbers, and the role and
  status names the BRD defines. Harmless rewording and rule splits are not flagged.
- whole document: numbers mentioned less often, stages/rules/criteria/open questions dropped.
  Content added after the draft (e.g. by the reviewer) is reported as information only.

This is a formatting and preservation check. Passing it does not prove the BRD is complete or
correct — that is what ledger_check.py and the reviewer are for.

Prints a Markdown report ending with a summary line. Errors, fact changes and meaning changes
must be fixed or confirmed in the quality report; warnings are judgement calls.

Exit code: 0 = clean (warnings allowed), 1 = errors or fact changes, 2 = only meaning changes
left to fix or confirm.
"""
import argparse
import re
import sys
from collections import Counter, defaultdict

DOUBT = re.compile(r"\b(?:to be confirmed|tbc|open question|unclear|appears to|seems to|"
                   r"not yet (?:checked|enforced|confirmed|known|implemented|decided|clear)|"
                   r"it is not known|whether this is intended|may or may not|unknown whether)\b", re.I)
PREFIXED_ID = re.compile(r"\b(?:BO|OQ|NFR|FR|BR|CON)-\d+|\bAC-(?:\d|S\b|S\.)|\bR\d+\.\d+\b")
BAD_ASIDE = re.compile(r"\(([^)]*\b(?:configurable|appendix|see\b|e\.g\.|i\.e\.|thresholds?)[^)]*)\)", re.I)
BRACKET = re.compile(r"\(([^)]+)\)")
BACKTICK = re.compile(r"`[^`]+`")
SNAKE = re.compile(r"\b[a-z]+_[a-z0-9_]+\b")
CAMEL = re.compile(r"\b[a-z]+[A-Z][A-Za-z]+\b")
FILEPATH = re.compile(r"\b[\w./-]+\.(?:py|ts|tsx|js|jsx|java|sql|cs|rb|go|json|yml|yaml)\b")
MECHANISM = re.compile(r"\b(?:endpoint|API|JSON|regex|hash(?:ed)?|cron|SQL|webhook|payload|boolean|"
                       r"null|enum|schema|middleware|HTTP\s*\d{3}|stack trace|Levenshtein|"
                       r"OCR engine|LLM|GPT-?\w*|Claude|Gemini)\b")
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w])")
MARKER = re.compile(r"<!--\s*((?:F-\d+[\s,]*)+)-->")

# Material words: (label, pattern). Order matters — longer comparison phrases first, and each
# match is blanked out so "or above" is not also counted as "or" and "above".
MATERIAL = [
    (">=", r"\bor more\b|\bor above\b|\bor higher\b|\bor over\b|\bor longer\b|\bat least\b|"
           r"\bno fewer than\b|\bno less than\b|\bminimum of\b"),
    ("<=", r"\bor less\b|\bor below\b|\bor fewer\b|\bor under\b|\bor shorter\b|\bat most\b|"
           r"\bup to\b|\bno more than\b|\bmaximum of\b"),
    (">", r"\bmore than\b|\bgreater than\b|\bhigher than\b|\blonger than\b|\babove\b|\bover\b|\bexceed\w*"),
    ("<", r"\bless than\b|\bfewer than\b|\blower than\b|\bshorter than\b|\bbelow\b|\bunder\b"),
    ("never", r"\bnever\b"),
    ("not", r"\bnot\b|n't\b|\bcannot\b"),
    ("no", r"\bno\b|\bnone\b|\bnobody\b|\bnothing\b|\bno one\b"),
    ("without", r"\bwithout\b"),
    ("unless", r"\bunless\b|\bexcept\b"),
    ("only", r"\bonly\b|\balone\b"),
    ("any", r"\bany\b"),
    ("all", r"\ball\b"),
    ("every", r"\bevery\b|\beach\b"),
    ("always", r"\balways\b"),
    ("or", r"\bor\b"),
]
ACTION = re.compile(r"\b(reject|refus|skip|retr(?:y|i)|ignor|archiv|delet|discard|block|allow|accept|"
                    r"approv|cancel|fail|paus|replac|overwrit|restor|lock|merg|draft|sen[dt]|notif|alert|"
                    r"email|remind|creat|clos|reopen)\w*", re.I)
ACTION_LABEL = {"refus": "refuse", "retri": "retry", "retry": "retry", "sent": "send", "send": "send",
                "notif": "notify", "alert": "notify", "email": "notify"}


def words(text):
    return len(re.findall(r"\b[\w'’-]+\b", text))


def sentences(text):
    return len([s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip()) if s])


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def strip_markers(text):
    return MARKER.sub("", text)


def marker_ids(text):
    return [i for m in MARKER.finditer(text) for i in re.findall(r"F-\d+", m.group(1))]


def parse(text):
    """Split into lines with context: section (##), block (###), table kind, row cells.

    Ledger markers are stripped, so they never affect the writing checks.
    """
    lines = [strip_markers(line).rstrip() for line in text.splitlines()]
    body_end = len(lines)
    for i, line in enumerate(lines):
        if re.match(r"^##\s+Appendix\s+A\b", line):
            body_end = i
            break
    section, block, table = "", "", None
    out = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            section, block, table = line[3:].strip(), "", None
        elif line.startswith("### "):
            block, table = line[4:].strip(), None
        elif line.startswith("|") and "---" not in line:
            c = cells(line)
            low = [x.lower() for x in c]
            if low and low[0] == "#":
                table = "rule" if len(c) == 2 and low[1] == "rule" else (
                    "criteria" if "given" in low else ("objective" if "objective" in low else "numbered"))
                out.append((i, line, section, block, "header", c, i < body_end))
                continue
            if low and low[0] in ("id",):
                table = "legacy-id"
        elif not line.strip():
            pass
        elif not line.startswith("|"):
            table = None if not line.startswith("**") else table
        kind = "row" if line.startswith("|") and "---" not in line else "text"
        out.append((i, line, section, block, table if kind == "row" else None,
                    cells(line) if kind == "row" else None, i < body_end))
    return out, body_end


def strip_numbering(line, row_cells, table):
    """Remove list markers, # cells, 'Stage n' and 'Rules 1, 2' so only content numbers remain."""
    if row_cells is not None:
        keep = row_cells[1:] if row_cells and re.fullmatch(r"\d+", row_cells[0]) else row_cells
        if table == "criteria" and keep:
            keep = keep[:-1]
        line = " | ".join(keep)
    line = re.sub(r"^\s*(?:\d+\.|[-*])\s+", "", line)
    line = re.sub(r"\b(?:Stage|Stages|Rule|Rules|Criterion|Question|Questions|Objective|Workflow|"
                  r"Section|Appendix|Round)\s+\d+(?:\s*(?:,|and|–|-|to)\s*\d+)*", "", line)
    line = re.sub(r"^#+\s.*$", "", line)
    line = re.sub(r"\b[5-7]\.\d+\b|\b1\.[123]\b", "", line)
    return line


def counts(parsed):
    stages = defaultdict(lambda: {"rules": 0, "criteria": 0})
    oq = 0
    for i, line, section, block, table, row, in_body in parsed:
        if table in ("rule", "criteria") and row is not None and re.fullmatch(r"\d+", row[0] or ""):
            key = block or section
            stages[key]["rules" if table == "rule" else "criteria"] += 1
        if section.lower().startswith("appendix b") and re.match(r"^\s*\d+\.\s", line):
            oq += 1
    return stages, oq


def numbers(parsed):
    found = Counter()
    for i, line, section, block, table, row, in_body in parsed:
        if line.startswith("|") and "---" in line:
            continue
        if table == "header":
            continue
        for m in NUMBER.finditer(strip_numbering(line, row, table)):
            found[m.group(0).replace(",", ".")] += 1
    return found


def defined_names(text):
    """Role and status names the BRD defines: Actors table first cells and bold words in the overview."""
    names, section = set(), ""
    for line in strip_markers(text).splitlines():
        if line.startswith("## "):
            section = line[3:].lower()
        if "actor" in section and line.startswith("|") and "---" not in line:
            first = cells(line)[0]
            if first and first.lower() != "actor":
                names.add(first)
        if "overview" in section:
            names.update(re.findall(r"\*\*([A-Z][\w ]{1,30}?)\*\*", line))
    return {n for n in names if not n.endswith(":")}


def id_texts(text):
    """{F-012: 'content of every row or line carrying that marker'} with numbering and Covers removed."""
    out = defaultdict(list)
    table = None
    for line in text.splitlines():
        if line.startswith("|") and "---" not in line:
            low = [c.lower() for c in cells(strip_markers(line))]
            if low and low[0] == "#":
                table = "criteria" if "given" in low else "other"
        elif not line.startswith("|"):
            table = None
        ids = marker_ids(line)
        if not ids:
            continue
        clean = strip_markers(line)
        if clean.startswith("|"):
            c = cells(clean)
            if c and re.fullmatch(r"\d+", c[0]):
                c = c[1:]
            if table == "criteria" and c:
                c = c[:-1]
            clean = " ".join(c)
        else:
            clean = re.sub(r"^\s*(?:\d+\.|[-*])\s+", "", clean)
        for i in ids:
            out[i].append(clean)
    return {k: " ".join(v) for k, v in out.items()}


def material(text, names):
    """The set of material tokens in a passage (see module docstring)."""
    t = " " + text.lower() + " "
    found = set()
    for label, pattern in MATERIAL:
        if re.search(pattern, t):
            found.add(label)
            t = re.sub(pattern, " ", t)
    for m in ACTION.finditer(text):
        stem = m.group(1).lower()
        found.add("action:" + ACTION_LABEL.get(stem, stem))
    for m in NUMBER.finditer(text):
        found.add("number:" + m.group(0).replace(",", "."))
    for name in names:
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text):
            found.add("name:" + name)
    return found


def meaning_changes(draft_text, final_text, dispositions=None):
    """Returns (fact_changes, meaning_changes, info) comparing marked passages by ledger ID."""
    facts, changes, info = [], [], []
    d_ids, f_ids = id_texts(draft_text), id_texts(final_text)
    if not d_ids:
        info.append("- the draft carries no ledger markers — per-ID meaning check skipped")
        return facts, changes, info
    names = defined_names(draft_text) | defined_names(final_text)
    for fid in sorted(d_ids, key=lambda x: int(x[2:])):
        if fid not in f_ids:
            where = (dispositions or {}).get(fid, "")
            if re.match(r"\s*(oq|impl|excluded)", where, re.I):
                info.append(f"- {fid} left the BRD body; ledger says: {where}")
            else:
                facts.append(f"- {fid} is in the draft but not in the final BRD"
                             + (f" (ledger says: {where})" if where else "") + f" — “{d_ids[fid][:80]}”")
            continue
        before, after = material(d_ids[fid], names), material(f_ids[fid], names)
        lost, gained = sorted(before - after), sorted(after - before)
        if lost or gained:
            changes.append(f"- {fid}: lost {', '.join(lost) or '—'}; gained {', '.join(gained) or '—'} — "
                           f"draft “{d_ids[fid][:70]}” → final “{f_ids[fid][:70]}”")
    new = sorted(set(f_ids) - set(d_ids), key=lambda x: int(x[2:]))
    if new:
        info.append(f"- IDs added after the draft (confirm their evidence): {', '.join(new)}")
    return facts, changes, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("brd")
    ap.add_argument("--draft")
    ap.add_argument("--ledger", help="work/ledger.md — used to explain IDs that left the body")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    raw = open(args.brd, encoding="utf-8").read()
    parsed, body_end = parse(raw)
    body_bytes = len("\n".join(strip_markers(raw).splitlines()[:body_end]).encode("utf-8"))

    errors, warnings, facts, changes, info = [], [], [], [], []

    def err(i, msg):
        errors.append(f"- line {i + 1}: {msg}")

    def warn(i, msg):
        warnings.append(f"- line {i + 1}: {msg}")

    in_steps = False
    for i, line, section, block, table, row, in_body in parsed:
        for m in PREFIXED_ID.finditer(line):
            err(i, f"prefixed ID `{m.group(0)}` — use plain numbering")
        if not in_body:
            continue
        if line.startswith("**Steps"):
            in_steps = True
        elif line.startswith("**") or line.startswith("#"):
            in_steps = False
        stripped = line.strip()
        allowed_doubt = ("Inferred from the existing system" in line
                         or stripped.lower().startswith("business targets"))
        if DOUBT.search(line) and not allowed_doubt:
            err(i, f"doubt in the body: “{DOUBT.search(line).group(0)}” — state what the system does; move the doubt to open questions")
        if BACKTICK.search(line):
            err(i, f"code formatting {BACKTICK.search(line).group(0)}")
        if FILEPATH.search(line):
            err(i, f"file reference {FILEPATH.search(line).group(0)}")
        plain = BACKTICK.sub("", line)
        snake = [s for s in SNAKE.findall(plain) if not s.startswith("http")]
        if snake:
            err(i, f"code identifier(s): {', '.join(sorted(set(snake))[:4])}")
        mech = MECHANISM.findall(plain)
        if mech:
            warn(i, f"mechanism word(s): {', '.join(sorted(set(mech)))}")
        camel = [c for c in CAMEL.findall(plain) if c not in ("iPhone", "eBay", "macOS", "iOS")]
        if camel:
            warn(i, f"CamelCase word(s): {', '.join(sorted(set(camel))[:4])}")

        if stripped.startswith("**Goal:**"):
            n = words(stripped[len("**Goal:**"):])
            if n > 20:
                warn(i, f"goal is {n} words (≤ 20)")

        if table == "rule" and row and re.fullmatch(r"\d+", row[0]):
            rule = row[1] if len(row) > 1 else ""
            n = words(rule)
            if n > 30:
                err(i, f"rule is {n} words (≤ 30) — split it")
            if sentences(rule) > 2:
                warn(i, f"rule has {sentences(rule)} sentences — one idea per rule")
            for m in BAD_ASIDE.finditer(rule):
                err(i, f"bracketed aside “({m.group(1)})” — state it plainly or drop it")
            for m in BRACKET.finditer(rule):
                if words(m.group(1)) > 6 and not BAD_ASIDE.search(m.group(0)):
                    warn(i, f"long bracket “({m.group(1)[:50]}…)”")
            nums = set(NUMBER.findall(rule))
            if len(nums) >= 3 and not rule.lower().startswith("defaults"):
                warn(i, f"rule carries {len(nums)} numbers — consider a table or a 'Defaults:' sentence")

        if table == "criteria" and row and re.fullmatch(r"\d+", row[0]):
            if len(row) >= 5 and not re.search(r"\bRules?\s+\d", row[-1]):
                warn(i, "criterion's Covers cell does not name a rule (\"Rules 1, 2\")")

        if in_steps and re.match(r"^\s*\d+\.\s", line):
            n = words(re.sub(r"^\s*\d+\.\s", "", line))
            if n > 35:
                warn(i, f"step is {n} words (≤ 35) — split or use sub-bullets")
            for m in BAD_ASIDE.finditer(line):
                err(i, f"bracketed aside “({m.group(1)})” in a step")

    stages, oq = counts(parsed)
    for name, c in stages.items():
        if name.lower().startswith("stage"):
            if not 3 <= c["rules"] <= 6:
                warn(0, f"{name}: {c['rules']} rules (target 3–6; overflow goes to Appendix C, never dropped)")
            if not 2 <= c["criteria"] <= 5:
                warn(0, f"{name}: {c['criteria']} criteria (target 2–5)")
    kb = body_bytes / 1024
    if not 25 <= kb <= 38:
        warn(0, f"body is {kb:.1f} KB (target 25–38)")

    if args.draft:
        draft = open(args.draft, encoding="utf-8").read()
        dparsed, _ = parse(draft)
        dstages, doq = counts(dparsed)
        dn, fn = numbers(dparsed), numbers(parsed)
        lost = sorted((dn - fn).items(), key=lambda x: float(x[0]))
        added = sorted((fn - dn).items(), key=lambda x: float(x[0]))
        if lost:
            facts.append("- numbers mentioned less often than in the draft (lost?): "
                         + ", ".join(f"{k} ×{v}" for k, v in lost))
        if added:
            info.append("- numbers mentioned more often than in the draft (confirm their evidence): "
                        + ", ".join(f"{k} ×{v}" for k, v in added))
        dst = {k for k in dstages if k.lower().startswith(("stage", "capability", "5.", "6."))}
        fst = {k for k in stages if k.lower().startswith(("stage", "capability", "5.", "6."))}
        if len(fst) < len(dst):
            facts.append(f"- stage/workflow count dropped: {len(dst)} → {len(fst)}")
        elif len(fst) > len(dst):
            info.append(f"- stage/workflow count grew: {len(dst)} → {len(fst)}")
        for name in sorted(dst & fst):
            for kind in ("rules", "criteria"):
                before, after = dstages[name][kind], stages[name][kind]
                if after < before:
                    facts.append(f"- {name}: {kind} dropped {before} → {after} (splits may add, never drop)")
                elif after > before:
                    info.append(f"- {name}: {kind} {before} → {after}")
        if oq < doq:
            facts.append(f"- open questions in Appendix B dropped: {doq} → {oq}")
        dispositions = None
        if args.ledger:
            from ledger_check import read_ledger  # noqa: PLC0415 — same folder; avoids a circular import
            dispositions = {f["id"]: f["disposition"] for f in read_ledger(args.ledger)[0]}
        f2, c2, i2 = meaning_changes(draft, raw, dispositions)
        facts += f2
        changes += c2
        info += i2

    total_rules = sum(c["rules"] for c in stages.values())
    total_crit = sum(c["criteria"] for c in stages.values())
    print(f"# Polish check — {args.brd}\n")
    print(f"Body {kb:.1f} KB · {len([s for s in stages if s.lower().startswith('stage')])} stages · "
          f"{total_rules} rules · {total_crit} criteria · {oq} open questions in Appendix B\n")
    print("_Formatting and preservation only — passing does not prove completeness or accuracy._\n")
    for title, items in (("Errors (must fix)", errors), ("Fact changes vs draft (must fix)", facts),
                         ("Meaning changes vs draft (fix, or confirm in the quality report)", changes),
                         ("Warnings (judgement)", warnings), ("Information", info)):
        print(f"## {title} ({len(items)})\n")
        print("\n".join(items) if items else "- none")
        print()
    print(f"SUMMARY errors={len(errors)} fact_changes={len(facts)} meaning_changes={len(changes)} "
          f"warnings={len(warnings)}")
    sys.exit(1 if errors or facts else 2 if changes else 0)


if __name__ == "__main__":
    main()
