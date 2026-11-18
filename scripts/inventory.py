"""Quick, language-agnostic inventory of a codebase for BRD reverse-engineering.

Usage: python inventory.py <repo_path> [--max N]

Prints a Markdown report of pointers (file:line) to entry points, schedules, roles,
statuses, config defaults, tables, integrations and AI prompt files. Regex-based: it
over- and under-matches, so treat every hit as a lead to read, not a fact.
Never reads .env files or secrets directories.
"""
import argparse
import os
import re
import sys
from collections import Counter, defaultdict

SKIP_DIRS = {
    ".git", "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build", "out",
    "target", "bin", "obj", ".next", ".nuxt", "coverage", ".idea", ".vscode", "vendor",
    "backups", "backups-secondary", "secrets", ".agents", ".claude", "site-packages",
    "npm-cache", ".pytest_cache", ".mypy_cache",
}
SKIP_FILES = re.compile(r"(^\.env$|^\.env\.(?!example)|\.min\.js$|\.lock$|lock\.json$|\.map$)")
CODE_EXT = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
    ".tsx": "TypeScript", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".rb": "Ruby",
    ".go": "Go", ".php": "PHP", ".rs": "Rust", ".scala": "Scala", ".vue": "Vue",
    ".svelte": "Svelte", ".sql": "SQL", ".vb": "VB", ".cbl": "COBOL", ".cob": "COBOL",
}
TEXT_EXT = set(CODE_EXT) | {".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".xml",
                            ".properties", ".md", ".html", ".example", ".conf", ".prisma"}
MAX_BYTES = 1_500_000

PATTERNS = {
    "HTTP routes / UI routes": [
        r"@(?:app|router|bp|api|blueprint)\.(?:get|post|put|patch|delete|route|websocket)\(\s*['\"]([^'\"]+)",
        r"\b(?:router|app)\.(?:get|post|put|patch|delete|all)\(\s*['\"`]([^'\"`]+)",
        r"@(?:Get|Post|Put|Patch|Delete|Request)Mapping\(\s*(?:value\s*=\s*)?['\"]([^'\"]*)",
        r"@(?:Get|Post|Put|Patch|Delete)\(\s*['\"]([^'\"]*)",
        r"\[(?:Http(?:Get|Post|Put|Delete|Patch)|Route)\(\s*\"([^\"]*)",
        r"\bpath\(\s*['\"]([^'\"]*)['\"]\s*,",
        r"\bpath:\s*['\"`](/[^'\"`]*)",
        r"<Route\s[^>]*path=['\"{]([^'\"}]+)",
    ],
    "Scheduled / background jobs": [
        r"add_job\(|@scheduled_job|CronTrigger|IntervalTrigger|crontab\(|beat_schedule",
        r"@Scheduled\(|cron\s*[=:(]\s*['\"][^'\"]+['\"]|schedule\.every|setInterval\(",
        r"BackgroundScheduler|AsyncIOScheduler|RecurringJob|IHostedService|BackgroundService",
        r"['\"](?:\*|\d+|\*/\d+)(?:\s+(?:\*|\d+|\*/\d+|\d+-\d+)){4}['\"]",
    ],
    "Roles / permissions": [
        r"\b(?:role|roles|is_admin|is_superuser|permission|permissions|require_role|requires_role|has_role|authorize|PreAuthorize|admin_only)\b",
    ],
    "Statuses / lifecycle": [
        r"class\s+\w*(?:Status|State|Stage|Phase)\w*\s*[\(:{]",
        r"enum\s+\w*(?:Status|State|Stage|Phase)\w*",
        r"\b[A-Z][A-Z_]*(?:STATUS|STATE|STAGE)[A-Z_]*\s*=",
    ],
    "Config keys with defaults": [
        r"os\.(?:getenv|environ\.get)\(\s*['\"]([A-Z0-9_]+)['\"]\s*,\s*([^)]+)\)",
        r"process\.env\.([A-Z0-9_]+)\s*(?:\|\||\?\?)\s*([^;,\n]+)",
        r"^\s*([A-Z][A-Z0-9_]{2,})\s*[:=]\s*(\d[\d_.]*|True|False|true|false|['\"][^'\"]{0,60}['\"])\s*(?:#.*)?$",
    ],
    "Database tables / entities": [
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)",
        r"__tablename__\s*=\s*['\"](\w+)",
        r"@Table\(\s*name\s*=\s*\"(\w+)|@Entity\b",
        r"class\s+(\w+)\((?:\w+\.)?Model\)",
        r"class\s+(\w+)\([^)]*\btable\s*=\s*True",                          # SQLModel
        r"class\s+(\w+)\(\s*(?:Base|DeclarativeBase|db\.Model)\s*\)",       # SQLAlchemy / Flask-SQLAlchemy
        r"^\s*model\s+(\w+)\s*\{",                                          # Prisma
        r"\bmongoose\.model\(\s*['\"](\w+)|\bsequelize\.define\(\s*['\"](\w+)",  # Mongoose / Sequelize
        r"class\s+(\w+)\s*<\s*(?:ApplicationRecord|ActiveRecord::Base)",    # Rails
        r"\bDbSet<(\w+)>",                                                  # Entity Framework
    ],
    "External integrations": [
        r"\b(smtp|imap|graph\.microsoft|msal|o365|gmail|sendgrid|twilio|stripe|razorpay|paypal|s3|boto3|azure|gcs|firebase|openai|anthropic|AzureOpenAI|gemini|ollama|tesseract|ocr|teams|outlook|calendar|slack|webhook|kafka|rabbitmq|redis|celery|elasticsearch|ldap|saml|oauth)\b",
    ],
    "Audit / logging of business actions": [
        r"\b(?:audit|activity_log|log_event|record_event|AuditLog|audit_log)\w*\s*\(",
    ],
}
FLAGS = re.IGNORECASE | re.MULTILINE
COMPILED = {k: [re.compile(p, FLAGS if k not in ("Config keys with defaults",) else re.MULTILINE)
                for p in v] for k, v in PATTERNS.items()}
PROMPT_FILE = re.compile(r"(skill\.md$|prompt|system_message|instructions?\.md$)", re.I)
DOC_FILE = re.compile(r"(readme|deploy|install|changelog|release|manual|guide|docs?)[^/\\]*\.(md|txt|rst)$", re.I)
TEST_FILE = re.compile(r"(^|[\\/])(tests?|spec|__tests__)[\\/]|(_test|\.test|\.spec|Test)\.\w+$")


def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for f in filenames:
            if SKIP_FILES.search(f):
                continue
            yield os.path.join(dirpath, f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--max", type=int, default=60, help="max hits shown per category")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        sys.exit(f"Not a directory: {root}")

    langs, hits = Counter(), defaultdict(list)
    docs, prompts, tests, manifests = [], [], [], []
    for path in walk(root):
        rel = os.path.relpath(path, root).replace("\\", "/")
        ext = os.path.splitext(path)[1].lower()
        name = os.path.basename(path).lower()
        if ext in CODE_EXT:
            langs[CODE_EXT[ext]] += 1
        if DOC_FILE.search(rel):
            docs.append(rel)
        if PROMPT_FILE.search(name) and ext in (".md", ".txt", ".py", ".json", ".yaml", ".yml"):
            prompts.append(rel)
        if TEST_FILE.search(rel):
            tests.append(rel)
        if name in ("requirements.txt", "pyproject.toml", "package.json", "pom.xml", "build.gradle",
                    "go.mod", "gemfile", "composer.json", "cargo.toml", "docker-compose.yml",
                    "dockerfile", ".env.example") or ext == ".csproj":
            manifests.append(rel)
        if ext not in TEXT_EXT or os.path.getsize(path) > MAX_BYTES:
            continue
        if ext == ".md" or TEST_FILE.search(rel):
            continue
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, 1):
            if len(line) > 400:
                continue
            for cat, regs in COMPILED.items():
                if any(r.search(line) for r in regs):
                    hits[cat].append(f"{rel}:{lineno}: {line.strip()[:160]}")

    out = [f"# Codebase inventory: `{root}`\n"]
    out.append("## Languages (file counts)\n")
    out += [f"- {l}: {n}" for l, n in langs.most_common()]
    for title, items in (("Docs to read first", docs), ("Manifests / deployment", manifests),
                         ("AI prompt / skill files (the prompt is the rule set)", prompts),
                         ("Tests (mine for acceptance criteria)", tests)):
        out.append(f"\n## {title} ({len(items)})\n")
        out += [f"- {p}" for p in sorted(items)[: args.max]]
        if len(items) > args.max:
            out.append(f"- … {len(items) - args.max} more")
    for cat in PATTERNS:
        items = hits.get(cat, [])
        out.append(f"\n## {cat} ({len(items)} hits)\n")
        if cat in ("Roles / permissions", "External integrations"):
            files = Counter(i.split(":", 1)[0] for i in items)
            out.append("Top files: " + ", ".join(f"{f} ({n})" for f, n in files.most_common(15)))
            if cat == "External integrations":
                terms = Counter(m.lower() for i in items for r in COMPILED[cat]
                                for m in r.findall(i.split(": ", 1)[-1]))
                out.append("\nTerms: " + ", ".join(f"{t} ({n})" for t, n in terms.most_common(25)))
            continue
        out += [f"- {i}" for i in items[: args.max]]
        if len(items) > args.max:
            out.append(f"- … {len(items) - args.max} more (rerun with --max)")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
