"""Offline regression tests for the v6.1 check scripts (no model calls, no network).

Run from the skill folder: python -m pytest scripts/tests -q
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))

import polish_check  # noqa: E402
import render_pdf  # noqa: E402

BRD = """# Demo — Business Requirements Document

## 2. Actors and access

| Actor | Role in the process |
|---|---|
| Admin | Configures the system. |
| Recruiter | Works the pipeline. |

## 3. Process overview

**Candidate status:**
- A candidate is **Active**, then **Rejected** or **Closed**.

## 4. Process stages

### Stage 1 — Applications arrive
**Goal:** Every application enters with its source recorded.

**Steps**
1. The candidate emails a resume.
2. The system stamps the source tag.

**Business rules**
| # | Rule |
|---|---|
| 1 | The system refuses an upload unless the uploader names its source. <!-- F-001 --> |
| 2 | Only an Admin can change the active source tag. <!-- F-002 --> |
| 3 | Candidates closed 30 or more days ago are archived each night. <!-- F-003 --> |

**Acceptance criteria**
| # | Given | When | Then | Covers |
|---|---|---|---|---|
| 1 | An upload with no source | It is submitted | The system refuses it | Rule 1 <!-- F-001 --> |
| 2 | A Recruiter | They change the active tag | The system refuses the change | Rule 2 <!-- F-002 --> |

## Appendix A — Configurable parameters

| Parameter (business name) | What it controls | Shipped default | Who can change it |
|---|---|---|---|
| Archive age | Days after closing before archiving | 30 days | Admin |

## Appendix B — Open questions (summary)

1. Should recruiters be told when a candidate is archived?
"""

TRACE = """# Traceability
- Stage 1 · Rule 1 — F-001 — app/upload.py:3
- Stage 1 · Rule 2 — F-002 — app/tags.py:2
- Stage 1 · Rule 3 — F-003 — app/archive.py:4
- Stage 1 · Criterion 1 — F-001
- Stage 1 · Criterion 2 — F-002
"""

OQ = """# Open questions

**1. Should recruiters be told when a candidate is archived?**
The nightly archive tells no one.
"""

LEDGER = """| ID | Finding | Evidence | Class | Disposition |
|---|---|---|---|---|
| F-001 | Upload needs a source | app/upload.py:3 | business | body: Stage 1 · Rule 1; body: Stage 1 · Criterion 1 |
| F-002 | Only Admin changes active tag | app/tags.py:2 | business | body: Stage 1 · Rule 2 |
| F-003 | Nightly archive after 30 days | app/archive.py:4 | business | body: Stage 1 · Rule 3 |
| F-004 | Archive age default 30 | app/archive.py:1 | parameter | appendix A: Archive age |
| F-005 | Archive tells no one | app/archive.py:5 | business | oq: 1 |
| F-006 | Uses a thread pool | app/archive.py:2 | implementation | impl |
"""


def make_run(tmp_path, brd=BRD, trace=TRACE, oq=OQ, ledger=LEDGER):
    out, work, code = tmp_path / "output", tmp_path / "work", tmp_path / "code" / "app"
    for d in (out, work, code):
        d.mkdir(parents=True, exist_ok=True)
    (out / "Demo_BRD.md").write_text(brd, encoding="utf-8")
    (out / "Demo_traceability.md").write_text(trace, encoding="utf-8")
    (out / "Demo_open-questions.md").write_text(oq, encoding="utf-8")
    if ledger is not None:
        (work / "ledger.md").write_text(ledger, encoding="utf-8")
    for name in ("upload.py", "tags.py", "archive.py"):
        (code / name).write_text("\n".join(f"line {i}" for i in range(1, 8)), encoding="utf-8")
    return out / "Demo_BRD.md", tmp_path / "code"


def run(script, *args):
    done = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", cwd=SCRIPTS)
    assert "Traceback" not in done.stderr, done.stderr
    summary = re.search(r"^SUMMARY (.*)$", done.stdout, re.M).group(1)
    values = dict(kv.split("=") for kv in summary.split())
    values["exit"] = done.returncode
    return values, done.stdout


def ledger_errors(tmp_path, **kw):
    brd, code = make_run(tmp_path, **kw)
    values, out = run("ledger_check.py", brd, "--code", code)
    return int(values["errors"]), out


# ── ledger_check: nothing disappears silently ────────────────────────────────

def test_clean_run_has_no_ledger_errors(tmp_path):
    errors, out = ledger_errors(tmp_path)
    assert errors == 0, out


def test_finding_without_disposition(tmp_path):
    errors, out = ledger_errors(tmp_path, ledger=LEDGER.replace("| business | oq: 1 |", "| business |  |"))
    assert errors >= 1 and "no disposition" in out


def test_finding_dropped_because_target_rule_missing(tmp_path):
    # The ledger says F-003 is Stage 1 · Rule 3, but the rule was removed (e.g. a row limit).
    brd = BRD.replace("| 3 | Candidates closed 30 or more days ago are archived each night. <!-- F-003 --> |\n", "")
    errors, out = ledger_errors(tmp_path, brd=brd)
    assert "Stage 1 · Rule 3 not found" in out


def test_disposition_points_at_row_without_its_marker(tmp_path):
    # Text preserved, but mapped to the wrong finding.
    brd = BRD.replace("each night. <!-- F-003 -->", "each night. <!-- F-002 -->")
    errors, out = ledger_errors(tmp_path, brd=brd)
    assert "does not carry F-003" in out


def test_rule_without_marker(tmp_path):
    errors, out = ledger_errors(tmp_path, brd=BRD.replace("each night. <!-- F-003 --> |", "each night. |"))
    assert "Stage 1 · Rule 3 has no ledger marker" in out


def test_marker_not_in_ledger(tmp_path):
    errors, out = ledger_errors(tmp_path, brd=BRD.replace("<!-- F-003 -->", "<!-- F-003 F-099 -->"))
    assert "F-099, which is not in the ledger" in out


def test_excluded_without_reason(tmp_path):
    errors, out = ledger_errors(tmp_path, ledger=LEDGER.replace("| implementation | impl |", "| implementation | excluded: |"))
    assert "excluded without a reason" in out


def test_business_finding_marked_without_evidence(tmp_path):
    errors, out = ledger_errors(tmp_path, ledger=LEDGER.replace("| app/tags.py:2 |", "| see code |"))
    assert "no file:line evidence" in out


def test_broken_evidence_reference(tmp_path):
    errors, out = ledger_errors(tmp_path, ledger=LEDGER.replace("app/tags.py:2", "app/tags.py:99"))
    assert "out of range" in out


def test_missing_traceability_entry(tmp_path):
    errors, out = ledger_errors(tmp_path, trace=TRACE.replace("- Stage 1 · Rule 2 — F-002 — app/tags.py:2\n", ""))
    assert "Stage 1 · Rule 2 has no entry in the traceability file" in out


def test_open_question_disposition_must_exist(tmp_path):
    errors, out = ledger_errors(tmp_path, ledger=LEDGER.replace("| oq: 1 |", "| oq: 7 |"))
    assert "open question 7 not found" in out


def test_missing_ledger_is_a_failure_not_a_pass(tmp_path):
    brd, _ = make_run(tmp_path, ledger=None)
    values, out = run("ledger_check.py", brd)
    assert values["ledger"] == "missing" and values["errors"] == "1" and values["exit"] == 1
    assert "NOT checked" in out


def test_missing_ledger_can_be_allowed_for_old_runs(tmp_path):
    brd, _ = make_run(tmp_path, ledger=None)
    values, _ = run("ledger_check.py", brd, "--allow-missing-ledger")
    assert values["ledger"] == "missing" and values["exit"] == 0


def test_ledger_found_when_outputs_sit_beside_work(tmp_path):
    # Flat layout: BRD in the working folder, ledger in ./work — given by full path.
    out_dir = tmp_path / "flat"
    (out_dir / "work").mkdir(parents=True)
    (out_dir / "Demo_BRD.md").write_text(BRD, encoding="utf-8")
    (out_dir / "Demo_traceability.md").write_text(TRACE, encoding="utf-8")
    (out_dir / "Demo_open-questions.md").write_text(OQ, encoding="utf-8")
    (out_dir / "work" / "ledger.md").write_text(LEDGER, encoding="utf-8")
    values, out = run("ledger_check.py", (out_dir / "Demo_BRD.md").resolve())
    assert "ledger" not in values and values["findings"] == "6", out


def test_exit_codes_reflect_errors(tmp_path):
    brd, code = make_run(tmp_path)
    clean, _ = run("ledger_check.py", brd, "--code", code)
    assert clean["exit"] == 0
    brd2, code2 = make_run(tmp_path / "bad", ledger=LEDGER.replace("| business | oq: 1 |", "| business |  |"))
    bad, _ = run("ledger_check.py", brd2, "--code", code2)
    assert bad["exit"] == 1
    clean_p, _ = run("polish_check.py", brd, "--draft", brd)
    assert clean_p["exit"] == 0
    brd3, _ = make_run(tmp_path / "doubt", brd=BRD.replace("Works the pipeline.", "Works the pipeline; unclear."))
    bad_p, _ = run("polish_check.py", brd3)
    assert bad_p["exit"] == 1


def test_polish_exit_2_when_only_meaning_changes(tmp_path):
    brd, _ = make_run(tmp_path, brd=BRD.replace("Only an Admin can change", "Any user can change"))
    draft = tmp_path / "draft.md"
    draft.write_text(BRD, encoding="utf-8")
    values, out = run("polish_check.py", brd, "--draft", draft)
    assert values["meaning_changes"] != "0" and values["exit"] == 2, out


# ── polish_check meaning check: same IDs, different meaning ─────────────────

def changes(draft_row, final_row, ledger=None):
    draft = BRD.replace("The system refuses an upload unless the uploader names its source.", draft_row)
    final = BRD.replace("The system refuses an upload unless the uploader names its source.", final_row)
    facts, meaning, _ = polish_check.meaning_changes(draft, final, ledger)
    return facts, meaning


@pytest.mark.parametrize("draft,final,expect", [
    ("The system rejects the upload.", "The system skips the upload.", "action:reject"),
    ("Two records match when at least 2 of 3 details agree.",
     "Two records match when at least 1 of 3 details agree.", "number:2"),
    ("Only an Admin can change the active source tag.", "Any user can change the active source tag.", "only"),
    ("Candidates closed 30 or more days ago are archived.", "Candidates closed 45 or more days ago are archived.", "number:30"),
    ("A failed booking moves the candidate to Rejected.", "A failed booking moves the candidate to Closed.", "name:Rejected"),
    ("Items are refunded unless a supervisor overrides.", "Items are refunded.", "unless"),
    ("The round fails and the system emails the candidate.", "The round fails.", "action:notify"),
    ("Scores above 85 pass.", "Scores of 85 or above pass.", ">"),
])
def test_meaning_change_is_flagged(draft, final, expect):
    facts, meaning = changes(draft, final)
    assert meaning and expect in meaning[0], meaning


@pytest.mark.parametrize("draft,final", [
    ("Scores of 85 or above pass.", "Scores of at least 85 pass."),
    ("The system refuses the upload.", "The upload is refused by the system."),
    ("Each night the system archives closed candidates.", "Every night the system archives closed candidates."),
    ("An Admin may change the tag; a Recruiter may not.", "A Recruiter may not change the tag, but an Admin may."),
])
def test_equivalent_wording_is_not_flagged(draft, final):
    facts, meaning = changes(draft, final)
    assert not meaning and not facts, meaning + facts


def test_rule_split_keeps_marker_and_meaning():
    draft = BRD
    final = BRD.replace(
        "| 3 | Candidates closed 30 or more days ago are archived each night. <!-- F-003 --> |",
        "| 3 | Candidates closed 30 or more days ago are archived. <!-- F-003 --> |\n"
        "| 4 | The archive runs each night. <!-- F-003 --> |")
    facts, meaning, _ = polish_check.meaning_changes(draft, final)
    assert not facts and not meaning


def test_failure_path_removed_in_polish_is_a_fact_change():
    final = BRD.replace("| 3 | Candidates closed 30 or more days ago are archived each night. <!-- F-003 --> |\n", "")
    facts, _, _ = polish_check.meaning_changes(BRD, final)
    assert any("F-003" in f for f in facts)


def test_item_moved_to_open_questions_is_information_not_a_fact_change():
    final = BRD.replace("| 3 | Candidates closed 30 or more days ago are archived each night. <!-- F-003 --> |\n", "")
    facts, _, info = polish_check.meaning_changes(BRD, final, {"F-003": "oq: 4"})
    assert not facts and any("F-003" in i for i in info)


def test_markers_do_not_trip_writing_checks(tmp_path):
    brd, _ = make_run(tmp_path)
    values, out = run("polish_check.py", brd, "--draft", brd)
    assert values["errors"] == "0" and values["fact_changes"] == "0" and values["meaning_changes"] == "0", out


def test_doubt_in_body_is_an_error(tmp_path):
    brd, _ = make_run(tmp_path, brd=BRD.replace("Works the pipeline.", "Works the pipeline; whether this is intended is unclear."))
    values, out = run("polish_check.py", brd)
    assert int(values["errors"]) >= 1 and "doubt in the body" in out


# ── triggers.py: rules hidden in AI instruction files ────────────────────────

def test_instruction_file_rules_are_listed(tmp_path):
    repo = tmp_path / "repo" / "app" / "extraction"
    repo.mkdir(parents=True)
    (repo / "SKILL.md").write_text("# Extraction\nRead the resume.\nDo NOT convert a percentage into a CGPA.\n",
                                   encoding="utf-8")
    (repo / "engine.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPTS / "triggers.py"), str(tmp_path / "repo")],
                          capture_output=True, text=True, encoding="utf-8")
    assert "app/extraction/SKILL.md:3" in done.stdout and "percentage" in done.stdout


def test_user_actions_are_listed_with_guard(tmp_path):
    api = tmp_path / "repo" / "app" / "api"
    api.mkdir(parents=True)
    (api / "batches.py").write_text(
        "from fastapi import APIRouter, Depends\nrouter = APIRouter()\n\n"
        "@router.post(\"/batches/restore\")\ndef restore_batch(user=Depends(require_admin)):\n    return 1\n\n"
        "@router.get(\"/batches\")\ndef list_batches():\n    return []\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPTS / "triggers.py"), str(tmp_path / "repo")],
                          capture_output=True, text=True, encoding="utf-8")
    assert "POST `/batches/restore` → restore_batch · guard: require_admin" in done.stdout
    assert "/batches`" not in done.stdout.split("## User actions")[1].split("## Audit")[0]  # GET is not an action


FASTAPI_USERS = '''from fastapi import APIRouter, Depends
router = APIRouter(prefix="/users")
admin = APIRouter(prefix="/admin", dependencies=[Depends(require_backoffice)])


@router.post(
    "/", dependencies=[Depends(get_current_active_superuser)], response_model=UserPublic
)
def create_user(*, session: SessionDep, user_in: UserCreate) -> Any:
    return 1


@router.patch("/me", response_model=UserPublic)
def update_user_me(*, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser) -> Any:
    return 1


@router.patch(
    "/{user_id}",
    dependencies=[Depends(get_current_active_superuser)],
)
def update_user(*, session: SessionDep, user_id: int) -> Any:
    return 1


@router.post("/signup")
def register_user(session: SessionDep, user_in: UserRegister) -> Any:
    return 1


@admin.delete("/batches/{batch_id}")
def delete_batch(batch_id: int):
    return 1
'''


def user_actions(tmp_path):
    api = tmp_path / "repo" / "app" / "api"
    api.mkdir(parents=True)
    (api / "users.py").write_text(FASTAPI_USERS, encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPTS / "triggers.py"), str(tmp_path / "repo")],
                          capture_output=True, text=True, encoding="utf-8")
    section = done.stdout.split("## User actions")[1].split("## Audit")[0]
    return {m.group(1): m.group(2) for m in re.finditer(r"`(/[^`]*)` → \w+ · guard: (.*)", section)}


def test_multiline_route_decorators_are_found(tmp_path):
    found = user_actions(tmp_path)
    assert {"/", "/{user_id}", "/me", "/signup", "/batches/{batch_id}"} <= set(found), found


def test_guards_are_read_per_route_not_borrowed(tmp_path):
    found = user_actions(tmp_path)
    assert found["/"] == "get_current_active_superuser"
    assert found["/{user_id}"] == "get_current_active_superuser"
    assert found["/me"] == "CurrentUser"                 # Annotated alias style
    assert found["/signup"] == "—"                       # public: nothing borrowed from neighbours
    assert found["/batches/{batch_id}"] == "router: require_backoffice"


def test_sqlmodel_and_other_tables_are_found(tmp_path):
    app = tmp_path / "repo" / "app"
    app.mkdir(parents=True)
    (app / "models.py").write_text(
        "class User(UserBase, table=True):\n    id: int\n\nclass Order(Base):\n    __tablename__ = 'orders'\n",
        encoding="utf-8")
    (tmp_path / "repo" / "schema.prisma").write_text("model Invoice {\n  id Int @id\n}\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPTS / "inventory.py"), str(tmp_path / "repo")],
                          capture_output=True, text=True, encoding="utf-8")
    tables = done.stdout.split("Database tables")[1].split("##")[0]
    assert "class User(UserBase, table=True)" in tables and "model Invoice" in tables and "orders" in tables


def test_examples_follow_the_marker_rule():
    text = (SCRIPTS.parent / "references" / "examples.md").read_text(encoding="utf-8")
    missing, table = [], None
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("| # |"):
            low = line.lower()
            table = "rule" if "| rule |" in low else "criteria" if "given" in low else None
        elif not line.startswith("|"):
            table = None
        elif table and re.match(r"^\|\s*\d+\s*\|", line) and "<!--" not in line:
            missing.append(f"examples.md:{n}")
    assert not missing, missing


def test_browser_search_includes_linux_names(monkeypatch):
    seen = []
    monkeypatch.setattr(render_pdf.shutil, "which", lambda name: seen.append(name) or None)
    monkeypatch.setattr(render_pdf.os.path, "exists", lambda p: False)
    assert render_pdf.find_browser() is None
    assert {"chromium-browser", "google-chrome-stable", "microsoft-edge"} <= set(seen)


def test_other_crawler_formats_get_a_generic_digest(tmp_path):
    graph = tmp_path / "graph.json"
    graph.write_text('{"pages":[{"url":"https://x.test/orders","title":"Orders","buttons":["Refund"]}]}',
                     encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPTS / "crawl_digest.py"), str(graph)],
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and "Traceback" not in done.stderr
    assert "generic" in done.stdout and "/orders" in done.stdout and "Refund" in done.stdout


def test_disposition_to_a_user_workflow_rule(tmp_path):
    brd = BRD.replace("## Appendix A", """## 6. Supporting user workflows

### 6.2 Restore an archived batch
**Business rules**
| # | Rule |
|---|---|
| 1 | Only an Admin can restore a batch. <!-- F-007 --> |

## Appendix A""")
    ledger = LEDGER + "| F-007 | Only Admin restores batches | app/archive.py:6 | business | body: 6.2 · Rule 1 |\n"
    trace = TRACE + "- 6.2 · Rule 1 — F-007 — app/archive.py:6\n"
    errors, out = ledger_errors(tmp_path, brd=brd, ledger=ledger, trace=trace)
    assert errors == 0, out


# ── the skill stays project-neutral ──────────────────────────────────────────

# Words from the project the skill was first tested on. They must never appear in the skill's
# instructions or scripts: they would steer runs on other codebases and leak answers into the
# evaluation of that project. Test fixtures (this folder) are exempt.
# The words are private, so they live in an untracked file next to this one: one term per line,
# lines starting with "#" ignored. Without the file this check is skipped.
PROJECT_TERMS_FILE = Path(__file__).with_name("project_terms.local.txt")
PROJECT_TERMS = ([t.strip().lower() for t in PROJECT_TERMS_FILE.read_text(encoding="utf-8").splitlines()
                  if t.strip() and not t.lstrip().startswith("#")]
                 if PROJECT_TERMS_FILE.exists() else [])


@pytest.mark.skipif(not PROJECT_TERMS, reason="no scripts/tests/project_terms.local.txt")
def test_skill_text_is_project_neutral():
    skill = SCRIPTS.parent
    files = [skill / "SKILL.md", skill / "CHANGELOG.md", *sorted((skill / "references").glob("*.md")),
             *sorted(SCRIPTS.glob("*.py"))]
    hits = []
    for f in files:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            low = line.lower()
            hits += [f"{f.relative_to(skill)}:{n}: {t}" for t in PROJECT_TERMS if t in low]
    assert not hits, "project-specific terms in the skill:\n" + "\n".join(hits)


# ── render_pdf.py: hidden markers never reach the PDF ────────────────────────

def test_markers_are_stripped_before_rendering():
    html_text = render_pdf.build_html(BRD, "Demo")
    assert "F-001" not in html_text and "&lt;!--" not in html_text
    assert "<strong>Given</strong>" in html_text
