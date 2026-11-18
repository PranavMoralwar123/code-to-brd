# code-to-brd — change log

Formerly `brd-generator-v6`; renamed for sharing. Version numbers continue from it.

## 6.2 (2026-11-02)

Fixes from an outside review, each with a regression test (44 tests).

- **The completeness check can no longer "pass" without checking.** `ledger_check.py` looks for
  `work/ledger.md` beside the BRD, one level up and in the current folder; a missing ledger is
  now a failure (exit 1, "completeness NOT checked") unless `--allow-missing-ledger` is given.
- **Exit codes.** `ledger_check.py`: 0 clean, 1 errors. `polish_check.py`: 0 clean, 1 errors or
  lost facts, 2 only meaning changes to confirm. SKILL.md tells the agent to treat non-zero as a
  failed check.
- **One output layout.** SKILL.md, README and BRD Studio agree: `output/` and `work/` side by
  side in the working directory.
- **Route scanner** (`triggers.py`): reads route decorators spread over several lines (missed
  admin routes before), reads guards only from the route's own decorator and signature (it used
  to borrow the next route's guard), recognises `Security(...)`, `current_user: CurrentUser`-style
  parameters, Nest/Spring/ASP.NET guard annotations and router-level guards
  (`APIRouter(dependencies=[...])`).
- **Tables** (`inventory.py`): SQLModel `table=True`, SQLAlchemy `Base`, Prisma, Mongoose,
  Sequelize, Rails and Entity Framework models.
- **PDF browser search** (`render_pdf.py`): adds `chromium-browser`, `microsoft-edge`,
  `google-chrome-stable` and the usual Linux and macOS paths.
- **Crawl input** (`crawl_digest.py`): any other crawler's JSON gets a generic digest (page
  addresses and labels) instead of a crash; the supported full format is named in the docs.
- **Examples** follow the marker rule (the 5.2 example had no finding ID); a test now checks it.

## 6.1 (2026-10-30)

Why: two outside reviews and a reference run on 2026-10-28 showed that nothing checked whether
every finding reached the BRD, and the polish check could not see meaning changes. The run's
notes held 227 findings, about 50 with a destination; one rule was never found because it
lived in an AI instruction file rather than in code.

### Added
- **Findings ledger** (`work/ledger.md`): one row per finding with ID, evidence, class and
  disposition. BRD rows carry hidden `<!-- F-012 -->` markers.
- **`scripts/ledger_check.py`**: fails when a finding has no disposition, a disposition points
  to a row that doesn't exist or doesn't carry the finding, a rule/criterion has no marker,
  evidence is missing or doesn't resolve (`--code`), or a rule/criterion has no traceability
  entry. Prints coverage counts.
- **Meaning check** in `scripts/polish_check.py` (`--draft`, `--ledger`): compares each marked
  passage before and after polishing for actions, negations, quantifiers, "or", comparisons
  (normalised), numbers, and role/status names.
- **AI instruction files** in `scripts/triggers.py`: lists SKILL / prompt / instruction files
  and their must / never / only lines.
- `--out` for `triggers.py` and `crawl_digest.py`, so full outputs land in `work/` (headless
  runs can't use `>`).
- **Appendix C — Additional rules**: overflow rules go here instead of being dropped.
- `scripts/tests/` — 34 offline tests (pytest).

- **Supporting user workflows** (new BRD section 6): `triggers.py` lists every route that
  changes something (§User actions, with handler and nearby guard); actions are grouped into
  workflows and each lands in a stage step, a 6.k block (who may / may not, steps, rules,
  criteria), a supporting feature, or "left out because …". Supporting features become
  section 7 and NFRs section 8.

- **Project-neutral text.** Examples in the references come from a neutral returns-handling
  system; a test fails if words from the first test project appear in the skill.

### Changed
- Count limits in `output-template.md` are now targets, not caps.
- Open-questions file sorted by importance; Appendix B shows its first 12, numbered 1–12.
- Reviewer checks **every** rule with a number, role or status change (plus a random sample),
  and reviews `impl` / `excluded` ledger rows.
- Editor keeps every marker and every meaning-carrying word; a doubt is removed without losing
  the fact it contained.
- Writing rule: state the definition a rule depends on; keep every condition.
- Polish check: additions after the draft are information, not "fact changes"; "exception" is
  no longer flagged as a mechanism word.
- `render_pdf.py` strips ledger markers.

### Compatibility
- Output files, names and PDF layout are unchanged. Runs made before 6.1 have no ledger:
  `ledger_check.py` reports "ledger=missing" and exits cleanly; `polish_check.py` skips the
  per-ID meaning check when the draft has no markers.

### Limits (what the checks do not prove)
- The ledger only covers what was **found**. A rule nobody discovered can't be in it; discovery
  scripts list leads, not proof of completeness.
- The meaning check compares the draft with the final text, not the BRD with the code. Wrong
  findings are caught only by the reviewer and the evidence check.
- Material-word matching is lexical: a synonym swap ("refuse" → "decline") or a changed
  condition expressed with new words can slip through, and some harmless rewordings get flagged
  for confirmation.

## How to run the checks by hand

```bash
python scripts/triggers.py <CODE> --out work/triggers.md
python scripts/ledger_check.py output/<Product>_BRD.md --code <CODE>
python scripts/polish_check.py output/<Product>_BRD.md --draft work/<Product>_BRD.draft.md --ledger work/ledger.md
python scripts/render_pdf.py output/*.md
python -m pytest scripts/tests -q
```
