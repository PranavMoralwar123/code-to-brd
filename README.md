# code-to-brd

An agent skill that reverse-engineers a **Business Requirements Document (BRD)** from an existing
or legacy codebase that has little or no documentation. It writes for the business owner who
signs the document off, and backs every statement with code evidence kept in a separate file.

It follows the open **Agent Skills** format: a folder with a `SKILL.md` (name, description,
instructions) plus reference files and scripts. Any agent that supports that format can use it.
Agents that don't can still follow it as a plain instruction file (see *Using it* below).

## What you get

For a codebase you point it at, in an `output/` folder in the working directory:

| File | Content |
|---|---|
| `<Product>_BRD.md` + `.pdf` | The BRD: summary, objectives, actors, process stages (goal, steps, numbered rules, acceptance criteria), automatic workflows, supporting user workflows, supporting features, non-functional requirements, parameters and additional-rules appendices |
| `<Product>_traceability.md` + `.pdf` | Every numbered rule and criterion → finding ID → file:line in the code |
| `<Product>_open-questions.md` + `.pdf` | Unknowns, conflicts and gaps, most important first |
| `<Product>_quality-report.md` + `.pdf` | Coverage, check results, reviewer findings and limitations |

Working files (findings ledger, notes, draft) go in `work/`.

## Requirements

- An agent that can read and write files and run shell commands.
- **Python 3.9+** on the PATH. The analysis scripts use only the standard library.
- For PDF output: `pip install -r requirements.txt` (markdown-it-py) and Microsoft Edge or
  Google Chrome installed. Without them you still get the Markdown files.

## Using it

**Agents that support Agent Skills:** copy the whole `code-to-brd` folder into that agent's
skills directory, keeping the folder name. For example:

| Agent | Where the folder goes |
|---|---|
| Claude Code | `<project>/.claude/skills/code-to-brd/`, or `~/.claude/skills/code-to-brd/` for all projects |
| Other agents with skill support | Their skills directory: see the agent's documentation |

Then ask: *"Generate a BRD for the codebase at `<path>`"*, or call the skill by name, e.g.
`/code-to-brd <path>` in Claude Code.

**Agents without skill support:** put the folder anywhere in the project and add a line to the
agent's instruction file (e.g. `AGENTS.md`):

> For BRD or business-requirements tasks, read and follow `code-to-brd/SKILL.md`.

**Inputs:** the codebase path is required. Optional: a UI crawl and existing documents. The
crawl is fully used when it is an observed-UI knowledge graph (`graph.json` with typed `nodes`
and `edges`, as written by azure-playwright-explorer): screen names, observed role refusals and
screen → code links. Any other crawler's JSON is read best-effort for page addresses and visible
labels only.

**Check scripts and exit codes:** `ledger_check.py` exits 1 on any error, including when it
cannot find `work/ledger.md` (nothing was checked). `polish_check.py` exits 1 on errors or lost
facts and 2 when only meaning changes remain to be confirmed. Both exit 0 when clean.

## How it works

1. **Prepare.** Scripts map the codebase (`inventory.py`), list hidden triggers, user actions
   and AI instruction files (`triggers.py`), and condense a crawl if given (`crawl_digest.py`).
2. **Map.** The agent works out the business object, its statuses, actors and 6–10 stages.
3. **Extract.** Every rule, value, permission, schedule and failure path becomes a row in a
   findings ledger with file:line evidence. Sub-agents are used per stage when available.
4. **Classify.** Each finding is business (main text), parameter (Appendix A), implementation
   (traceability only) or an open question, and gets a recorded destination.
5. **Write.** The BRD, traceability and open questions. Each rule carries a hidden marker
   linking it to its findings (invisible in the PDF).
6. **Polish.** A separate editor pass improves wording. `polish_check.py` blocks lost facts and
   flags meaning changes (reject→skip, "2 of 3"→"1 of 3", "only an Admin"→"anyone").
7. **Verify and review.** A checklist, an independent review against the code, and
   `ledger_check.py`, which fails if any finding has no real destination or evidence.
8. **Render** the PDFs (`render_pdf.py`) and hand over with a quality report.

## Folder contents

| Path | Purpose |
|---|---|
| `SKILL.md` | Entry point: rules, inputs, outputs, workflow |
| `references/` | Loaded per phase: discovery, sources, output template, writing rules, examples, editor and reviewer briefs, verification checklist |
| `scripts/` | Deterministic helpers (no AI): `inventory.py`, `triggers.py`, `crawl_digest.py`, `ledger_check.py`, `polish_check.py`, `render_pdf.py` |
| `scripts/tests/` | Offline tests: `python -m pytest scripts/tests -q` (needs pytest) |
| `requirements.txt` | Optional packages for PDF output and tests |
| `CHANGELOG.md` | Version history and known limits |

## Limits

- The checks prove that everything **found** was kept and kept its meaning. A rule the agent
  never found cannot be checked; discovery scripts list leads, not proof of completeness.
- Route and job discovery uses text patterns for common stacks (Python, JS/TS, Java, C#, Ruby,
  Go, SQL). Unusual frameworks or dynamic routes may need manual pointers.
- Business targets, owners and KPIs can't come from code; they appear as open questions.
- A full run on a medium codebase is long (tens of minutes) and uses a lot of model capacity;
  a smaller model is cheaper but may find fewer rules.
- The document can run long on large systems; overflow rules go to Appendix C rather than
  being dropped.
