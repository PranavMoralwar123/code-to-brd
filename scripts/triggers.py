"""Trigger inventory for finding hidden workflows in a codebase.

Usage: python triggers.py <repo_path> [--max N]

Screens show only what users click. This lists everything that can start behaviour without
a staff screen: schedules, pollers/consumers, emailed or token links, outbound messages,
status writes, audit event names, outside-system syncs, and saved choices that no condition
seems to read. Regex-based: every hit is a lead to confirm in code, not a fact.
Never reads .env files or secrets directories.
"""
import argparse
import os
import re
import sys
from collections import defaultdict

SKIP_DIRS = {
    ".git", "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build", "out",
    "target", "bin", "obj", ".next", ".nuxt", "coverage", ".idea", ".vscode", "vendor",
    "backups", "backups-secondary", "secrets", ".agents", ".claude", "site-packages",
    "npm-cache", ".pytest_cache", ".mypy_cache", "tests", "test", "__tests__",
}
SKIP_FILES = re.compile(r"(^\.env$|^\.env\.(?!example)|\.min\.js$|\.lock$|lock\.json$|\.map$|^test_|_test\.|\.test\.|\.spec\.)")
BACKEND_EXT = {".py", ".java", ".kt", ".cs", ".rb", ".go", ".php", ".rs", ".scala", ".sql",
               ".vb", ".cbl", ".cob", ".js", ".ts"}
FRONTEND_EXT = {".jsx", ".tsx", ".vue", ".svelte"}
MAX_BYTES = 1_500_000

CATEGORIES = {
    "Schedules": [
        r"add_job\(|@scheduled_job|CronTrigger|IntervalTrigger|crontab\(|beat_schedule",
        r"@Scheduled\(|schedule\.every|RecurringJob\.|cron\.schedule\(|node-cron",
        r"IHostedService|BackgroundService|@periodic_task|setInterval\(",
    ],
    "Pollers, consumers and webhooks": [
        r"\bdef\s+\w*(?:poll|consume|listen|webhook|subscriber)\w*\s*\(",
        r"@KafkaListener|@RabbitListener|@SqsListener|\.subscribe\(|on_message|webhook",
    ],
    "Emailed / token links (external parties)": [
        r"""['"`][^'"`\n]*[{<:]\s*(?:token|invite_token|link_token|code)\s*[}>]?[^'"`\n]*['"`]""",
        r"\b(?:magic_link|one_time_code|otp|request[-_]code|verify[-_]code)\b",
    ],
    "Outbound messages": [
        r"\b(?:send_email|send_mail|sendMail|send_message|send_notification|smtp|SendGrid|sendmail)\w*\s*\(",
        r"\b(?:notify|notifications?)\.(?:\w*(?:create|add|push|send|emit)\w*)\s*\(",
    ],
    "Outside-system sync": [
        r"\b(?:sync|reconcile|reconciliation)\w*\s*\(",
        r"\b(?:get_event|delete_event|update_event|calendar)\w*\s*\(",
    ],
    "Status writes": [
        r"""\bstatus\s*=\s*['"][A-Za-z][\w ]*['"]""",
        r"""SET\s+status\s*=""",
        r"""\.status\s*=\s*['"A-Z]""",
    ],
}
# User actions: every route that changes something is something a person can do. Each must end up
# in a stage step, a supporting user workflow, a supporting feature, or be excluded with a reason.
# The start of a route declaration. The path may sit on a later line (multi-line decorators), so
# the full declaration is read until its brackets balance.
USER_ACTION_START = [
    re.compile(r"""@\w+\.(post|put|patch|delete)\s*\(""", re.I),                 # FastAPI / Flask / Starlette
    re.compile(r"""\b(?:router|app|api|server)\.(post|put|patch|delete)\s*\(""", re.I),  # Express / Fastify / Koa
    re.compile(r"""@(Post|Put|Patch|Delete)Mapping\b"""),                         # Spring
    re.compile(r"""@(Post|Put|Patch|Delete)\s*\("""),                             # NestJS
    re.compile(r"""\[Http(Post|Put|Patch|Delete)\b"""),                           # ASP.NET
]
ROUTER_DEF_RE = re.compile(r"\s*(\w+)\s*=\s*(?:APIRouter|Blueprint|express\.Router|Router)\s*\(")
PATH_RE = re.compile(r"""['"`]([^'"`]*)['"`]""")
GUARD_RE = re.compile(
    r"(?:Depends|Security)\(\s*(\w+)"                                    # FastAPI dependency / security
    r"|@(PreAuthorize\([^)]*\)|Secured\([^)]*\)|RolesAllowed\([^)]*\)|Authorize\b(?:\([^)]*\))?"
    r"|login_required|permission_required\([^)]*\)|roles_required\([^)]*\)|UseGuards\([^)]*\))"
    r"|\b(require_\w+|require[A-Z]\w*|isAuthenticated|authenticate\w*|ensure\w*Auth\w*)\b"
    r"|\b(?:current_user|current_admin|current_account|principal|auth_user|admin_user)\s*:\s*([A-Za-z_][\w\[\]., ]*)")
HANDLER_RE = re.compile(r"\b(?:def|function|async\s+def|public\s+[\w<>\[\], ]+?)\s+(\w+)\s*\(")


def read_declaration(lines, start, limit=12):
    """(text, number of lines) of a decorator/call starting at lines[start], until its brackets balance."""
    text, depth, used = "", 0, 0
    for line in lines[start:start + limit]:
        text += line.strip() + " "
        used += 1
        depth += line.count("(") + line.count("[") - line.count(")") - line.count("]")
        if depth <= 0:
            break
    return text, used


def read_signature(lines, start, limit=15):
    """From just after a decorator: stacked decorators plus the handler signature, nothing beyond."""
    text = ""
    for line in lines[start:start + limit]:
        stripped = line.strip()
        if stripped.startswith("@") and HANDLER_RE.search(text):
            break                                   # the next route's decorator
        text += stripped + " "
        if HANDLER_RE.search(text) and (stripped.endswith(":") or stripped.endswith("{")
                                        or stripped.endswith("=>") or ") ->" in stripped):
            break
    return text
AUDIT_RE = re.compile(r"""\b(?:step|event|action|event_type)\s*=\s*['"]([a-z][a-z0-9_]{2,60})['"]""")
AUDIT_CALL_RE = re.compile(r"\b(?:audit|audit_log|log_event|write_event|record_event)\w*\s*\(")
SAVED_CHOICE_RE = [
    re.compile(r"\bdef\s+set_([a-z][a-z0-9_]{3,40})\s*\("),
    re.compile(r"""\bSET\s+([a-z][a-z0-9_]{3,40})\s*=\s*%s""", re.I),
]
INSTRUCTION_NAME = re.compile(
    r"(?i)(?:skill|prompt|instruction|system[_-]?message|guideline|rubric)[\w.-]*\."
    r"(?:md|txt|ya?ml|json|j2|jinja2?|prompt|py|ts|js)$|\.prompt$")
RULE_LINE = re.compile(r"(?i)\b(?:never|must(?: not)?|do not|don't|only|always|at least|at most|"
                       r"no more than|not allowed|forbidden|required|unless)\b")
CONDITION_RE = r"(?:\bif\b|\belif\b|\bwhile\b|\bwhen\b|\bWHERE\b|\bAND\b|\bOR\b|==|!=|\?\s|\bfilter\b|\bnot\b)"


def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            if SKIP_FILES.search(name):
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext not in BACKEND_EXT and ext not in FRONTEND_EXT:
                continue
            path = os.path.join(dirpath, name)
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    continue
                with open(path, encoding="utf-8", errors="ignore") as fh:
                    yield path, ext, fh.read().splitlines()
            except OSError:
                continue


def walk_instructions(root):
    """AI instruction / prompt files: their must / never / only lines are business rules in disguise."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            if not INSTRUCTION_NAME.search(name) or SKIP_FILES.search(name):
                continue
            path = os.path.join(dirpath, name)
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    continue
                with open(path, encoding="utf-8", errors="ignore") as fh:
                    yield path, fh.read().splitlines()
            except OSError:
                continue


def is_comment(line):
    s = line.strip()
    return s.startswith(("#", "//", "*", "/*", '"""', "'''", "--"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--max", type=int, default=40, help="max hits per category")
    ap.add_argument("--out", help="write the inventory to this file instead of printing it")
    args = ap.parse_args()
    root = os.path.abspath(args.repo)
    if not os.path.isdir(root):
        sys.exit(f"not a directory: {root}")

    compiled = {k: [re.compile(p) for p in v] for k, v in CATEGORIES.items()}
    hits = defaultdict(list)
    audit = defaultdict(list)
    choices = {}
    actions = []
    files = []

    for path, ext, lines in walk(root):
        rel = os.path.relpath(path, root).replace("\\", "/")
        files.append((rel, ext, lines))
        # Guards attached to a whole router (FastAPI APIRouter(dependencies=[...]), Nest @UseGuards on a class).
        router_guards = {}
        for j, line in enumerate(lines):
            rm = ROUTER_DEF_RE.match(line)
            if rm:
                rdecl, _ = read_declaration(lines, j)
                router_guards[rm.group(1)] = sorted({next(x for x in g.groups() if x).strip()
                                                     for g in GUARD_RE.finditer(rdecl)})
        if ext in FRONTEND_EXT:
            continue
        for i, line in enumerate(lines, 1):
            if is_comment(line):
                continue
            for cat, pats in compiled.items():
                if any(p.search(line) for p in pats):
                    hits[cat].append((rel, i, line.strip()[:140]))
                    break
            for rx in USER_ACTION_START:
                m = rx.search(line)
                if m:
                    decl, used = read_declaration(lines, i - 1)
                    after = decl.find(m.group(0))
                    path_m = PATH_RE.search(decl, after + len(m.group(0)) if after >= 0 else 0)
                    sig = read_signature(lines, i - 1 + used)
                    handler_m = HANDLER_RE.search(sig) or HANDLER_RE.search(decl)
                    guards = sorted({next(x for x in g.groups() if x).strip()
                                     for g in GUARD_RE.finditer(decl + " " + sig)})
                    owner = re.match(r"\s*@?(\w+)\.", line)
                    guards += [f"router: {g}" for g in router_guards.get(owner.group(1) if owner else "", [])]
                    actions.append((rel, i, m.group(1).upper(), path_m.group(1) if path_m else "/",
                                    handler_m.group(1) if handler_m else "?", guards))
                    break
            if AUDIT_CALL_RE.search(line) or "step=" in line or "event=" in line:
                for m in AUDIT_RE.finditer(line):
                    audit[m.group(1)].append(f"{rel}:{i}")
            for rx in SAVED_CHOICE_RE:
                for m in rx.finditer(line):
                    choices.setdefault(m.group(1), f"{rel}:{i}")

    instructions = []
    for path, lines in walk_instructions(root):
        rel = os.path.relpath(path, root).replace("\\", "/")
        rules = [(i, line.strip()[:160]) for i, line in enumerate(lines, 1)
                 if RULE_LINE.search(line) and len(line.strip()) > 12]
        if rules:
            instructions.append((rel, rules))

    # Saved choices: written somewhere, but never appearing in a condition in backend code.
    unread = []
    for name, where in sorted(choices.items()):
        word = re.compile(rf"\b{re.escape(name)}\b")
        cond = re.compile(rf"{CONDITION_RE}.*\b{re.escape(name)}\b|\b{re.escape(name)}\b.*{CONDITION_RE}")
        used, in_condition = 0, False
        for rel, ext, lines in files:
            if ext in FRONTEND_EXT:
                continue
            for line in lines:
                if word.search(line) and not is_comment(line):
                    used += 1
                    s = line.strip()
                    if cond.search(s) and not re.search(r"\b(?:SET|UPDATE|INSERT|SELECT)\b", s, re.I) \
                            and not s.startswith(("def ", "class ")):
                        in_condition = True
        if not in_condition:
            unread.append((name, where, used))

    out = [f"# Trigger inventory — {os.path.basename(root)}", "",
           "Leads only: confirm each in code. For every real trigger record "
           "*what starts it → who or what acts → what changes → who is told*.", ""]
    for cat in CATEGORIES:
        rows = hits.get(cat, [])
        out.append(f"## {cat} ({len(rows)})")
        out.append("")
        for rel, i, text in rows[: args.max]:
            out.append(f"- `{rel}:{i}` — {text}")
        if len(rows) > args.max:
            by_file = defaultdict(int)
            for rel, _, _ in rows[args.max:]:
                by_file[rel] += 1
            more = ", ".join(f"{f} ({n})" for f, n in sorted(by_file.items(), key=lambda x: -x[1])[:15])
            out.append(f"- … {len(rows) - args.max} more in: {more}")
        out.append("")

    action_files = defaultdict(list)
    for rel, i, method, path, handler, guards in actions:
        action_files[rel].append((i, method, path, handler, guards))
    out.append(f"## User actions — routes that change something ({len(actions)} in {len(action_files)} files)")
    out.append("")
    out.append("Each is something a person (staff or an outside party with a link) can do. Every one must "
               "map to a stage step, a supporting user workflow, a supporting feature, or be excluded "
               "with a reason. \"guard: —\" means none was found next to the route — check router-level "
               "guards before calling it open.")
    out.append("")
    for rel, rows in sorted(action_files.items()):
        out.append(f"### `{rel}` ({len(rows)})")
        out.append("")
        for i, method, path, handler, guards in rows:
            out.append(f"- `{rel}:{i}` {method} `{path}` → {handler} · guard: {', '.join(guards) or '—'}")
        out.append("")

    out.append(f"## Audit event names ({len(audit)})")
    out.append("")
    out.append("Each name is a business event the developers chose to record. "
               "Every one should map to a stage step, a workflow or a supporting feature.")
    out.append("")
    for name, locs in sorted(audit.items()):
        out.append(f"- `{name}` ×{len(locs)} — {locs[0]}")
    out.append("")

    total_rules = sum(len(r) for _, r in instructions)
    out.append(f"## AI instruction files and their rule lines ({len(instructions)} files, {total_rules} lines)")
    out.append("")
    out.append("The AI is told to follow these. Each is a possible business rule: check the code applies "
               "the AI's output, then record it as a ledger finding (or excluded with a reason).")
    out.append("")
    per_file = max(10, args.max // 2)
    for rel, rules in instructions:
        out.append(f"### `{rel}` ({len(rules)} rule lines)")
        out.append("")
        for i, text in rules[:per_file]:
            out.append(f"- `{rel}:{i}` — {text}")
        if len(rules) > per_file:
            out.append(f"- … {len(rules) - per_file} more — read the file")
        out.append("")

    out.append(f"## Saved choices that no condition seems to read ({len(unread)})")
    out.append("")
    out.append("Written by a setter or an UPDATE, but never found in an if/where/comparison. "
               "Possible dead options — check before documenting them as live.")
    out.append("")
    for name, where, used in unread:
        out.append(f"- `{name}` — written at {where}; {used} backend mention(s)")
    sys.stdout.reconfigure(encoding="utf-8")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")
        print(f"wrote {args.out} ({os.path.getsize(args.out) // 1024} KB)")
    else:
        print("\n".join(out))


if __name__ == "__main__":
    main()
