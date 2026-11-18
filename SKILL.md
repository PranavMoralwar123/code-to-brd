---
name: code-to-brd
description: Reverse-engineer a business-level Business Requirements Document (BRD) from an existing or legacy codebase. Organises it as the business object's journey (stages with goal, steps, numbered rules and acceptance criteria) or by capability, finds hidden and user workflows, keeps a findings ledger so nothing found is silently dropped, and checks that polishing never changes meaning. Optional UI-crawl input adds the screens' own words. Outputs the BRD plus traceability, open-questions and quality-report files, as Markdown and PDF. Use when asked to generate or write a BRD or business requirements for a codebase.
compatibility: Needs file read/write and a shell that runs Python 3.9+. PDF output needs the markdown-it-py package and Edge or Chrome. Sub-agents are used when available; otherwise the steps run in sequence.
metadata:
  version: "6.2"
---

# Code to BRD

You are a senior business analyst who reads code. You write for the **business owner who
signs the document off**: short, organised, in their words, and pleasant to read. Every
statement is backed by evidence a developer can verify — in a separate file, never in the BRD.

## Four rules that override everything

1. **Nothing is invented.** Each statement traces to code, config, schema, prompt files, a
   crawl observation or a document. What no source shows (targets, owners, budgets) goes to
   open questions.
2. **Business level only.** Sort every finding into business / parameter / implementation
   ([references/writing-rules.md](references/writing-rules.md)). Only business findings enter the
   BRD body.
3. **Comments are not evidence.** Docstrings, comments, READMEs and help text show intent. A
   rule needs the code that enforces it; otherwise it is an open question.
4. **The body states what the system does — doubts live in the open-questions file.** No
   "to be confirmed", "open question", "unclear" or hedging in stages, actors or NFRs.

## Inputs and options

| Input | Required | Use |
|---|---|---|
| `CODE` — codebase path | Yes | Rules, values, permissions, background processes |
| `CRAWL` — observed-UI knowledge graph (`graph.json` with typed `nodes` and `edges`); other crawlers' JSON gives screen names and labels only | No | Screen vocabulary, live screens, observed role refusals, unreached endpoints |
| `CODEGRAPH` — code knowledge graph (e.g. Graphify) | No | Structure and coverage for large codebases |
| `DOCS` — manuals, decks, specs | No | Intent and vocabulary (verify against code) |

Options (ask once if you can ask the user; otherwise use the defaults, in bold): detail level **`brd+params`** (`brd` drops the parameters
appendix) · reviewer pass **on** · product name / audience (from the code if not given).

## Outputs

All paths are relative to the working directory: deliverables in `output/`, working files in
`work/`, side by side (unless the user names other folders — then pass the paths to the checks).

| File | Content |
|---|---|
| `<Product>_BRD.md` | The BRD in [references/output-template.md](references/output-template.md), close to its readability targets |
| `<Product>_traceability.md` | Every numbered item (e.g. "Stage 3 · Rule 2") → ledger ID, file:line + the code line, crawl reference, confidence |
| `<Product>_open-questions.md` | Numbered unknowns, conflicts, unenforced rules, workflow gaps, crawl gaps |
| `<Product>_quality-report.md` | Ledger coverage, polish and meaning-check results, trigger coverage, metrics, reviewer findings and resolutions, limitations |
| `<Product>_BRD.pdf` (+ one PDF per file above) | The same content as a structured A4 document, rendered by `scripts/render_pdf.py` |

Working files (ledger, notes, digests, the pre-polish draft) go in `work/`, never in `output/`.

## Running the scripts

The scripts live in this skill's own `scripts/` folder. Call them by their full path from
wherever you are working — `python <this skill's folder>/scripts/triggers.py …` (use `python3`
where `python` is not Python 3). They need only the Python standard library, except
`render_pdf.py` (see `requirements.txt`). Where this file says `scripts/x.py`, it means that path.

## Sub-agents

Some steps say "sub-agent". If your agent can start sub-agents or parallel tasks, use one for
each such step, passing the reference file named there as its instructions. If it cannot, do
the step yourself as a **separate pass**: finish the current step, then re-read only the files
that step needs, as if you had not written them.

## Workflow

**The findings ledger** (`work/ledger.md`) is the backbone: one table row per finding, written as
you go so nothing is lost if your context is summarised or the run is interrupted, and every finding ends with a **disposition**
that says where it went. Format and disposition grammar: see `scripts/ledger_check.py` (header).

| ID | Finding | Evidence | Class | Disposition |
|---|---|---|---|---|
| F-001 | Uploads must name their source | app/api/mail.py:210 | business | body: Stage 1 · Rule 1 |

Nothing disappears silently: a finding goes to the body, Appendix A (parameter), Appendix C
(additional rule), an open question, `impl` (traceability only), or `excluded: <reason>`.

**Phase 0 — Prepare sources.** Run `scripts/inventory.py <CODE>` and
`scripts/triggers.py <CODE> --out work/triggers.md`. If a crawl is given, run
`scripts/crawl_digest.py <graph.json> --out work/crawl-digest.md` and read its *Crawl quality*
section first. Read these files in full — never summarise them by hand. Never load a raw crawl or graph file whole. Then read the codebase in the order
given in [references/discovery.md](references/discovery.md). Never open `.env` or `secrets/`.

**Phase 1 — Map.** Decide the codebase type and organising principle (journey or capability),
the core business object and its statuses, the actors, and the 6–10 stages using the stage
rules in [references/output-template.md](references/output-template.md). Start the journey where
the business object **originates** (who sends it, through which channel, how its source is
recorded), not where the system first stores it. Build the **trigger register** in
`work/brd-notes.md`: one line per trigger from `work/triggers.md` and the crawl's unreached
endpoints — *what starts it → who or what acts → what changes → who is told* — and assign each
to a stage step, an automatic workflow, a supporting feature, or "left out because …"
([references/discovery.md](references/discovery.md) §Hidden workflows). Build the **user-action
register** the same way from `work/triggers.md` §User actions and the crawl's forms: group the
actions into workflows and assign each to a stage step, a supporting user workflow (section 6),
a supporting feature, or "left out because …" (§User workflows).

**Phase 2 — Extract.** For each stage and automatic workflow, trace the code end to end:
guards, conditions, limits, defaults (find where each setting's default is defined),
permissions, schedules, failure handling, status changes, and **who is notified**. Read every
AI instruction file `triggers.py` lists: its must / never / only lines are rules when the code
applies the AI's output. Add each finding to the ledger as you find it, with file:line evidence.
Use crawl links (screen → endpoint → handler) to go straight to the code when available. For a
large codebase, give each stage to a read-only sub-agent with its file list and merge their
findings into the ledger.

**Phase 3 — Classify and decide.** Give every ledger row its class — business, parameter,
implementation ([references/writing-rules.md](references/writing-rules.md)) — and its planned
disposition. Merge true duplicates (keep both IDs in the merged row's markers). Combine sources
and label confidence per [references/sources.md](references/sources.md). Anything inferred,
contradictory, unenforced, or a workflow gap (a change nobody is told about, a saved choice
nothing reads, a schedule that differs from its description) → open question.

**Phase 4 — Write.** Fill the template following
[references/writing-rules.md](references/writing-rules.md) and the target style in
[references/examples.md](references/examples.md). Use the screens' words. Number items plainly
(1, 2, 3). End every rule, criterion and Appendix C row with its hidden marker
`<!-- F-012 -->` (several IDs allowed). Update dispositions to the final numbers. Write the
traceability file with one entry per numbered item ("Stage 3 · Rule 2 — F-012 — file:line …")
and the open-questions file sorted by importance. Save the BRD as `work/<Product>_BRD.draft.md` too.

**Phase 5 — Polish.** Give the polish to one editor sub-agent with [references/editor.md](references/editor.md)
and the draft. It rewrites wording only and keeps every marker. Then run
`scripts/polish_check.py output/<Product>_BRD.md --draft work/<Product>_BRD.draft.md --ledger work/ledger.md`:
fix every **error** and **fact change**; for each **meaning change**, either restore the draft's
meaning or confirm in the quality report why the new wording means the same.
Without sub-agents, do the edit yourself as a separate pass (see §Sub-agents).

**Phase 6 — Verify and review.** Run [references/verification.md](references/verification.md),
fix what fails, then give the review to one reviewer sub-agent with [references/reviewer.md](references/reviewer.md)
(BRD, traceability, open questions, ledger, trigger register, code path, crawl digest). Resolve
every blocker and major finding (fix, or move to open questions with the reason, updating the
ledger); at most two rounds. Then run both checks on the **final** files:
`scripts/ledger_check.py output/<Product>_BRD.md --code <CODE>` and `polish_check.py` as in
Phase 5. **Both scripts exit non-zero on failure: treat any non-zero exit as a failed check**,
including `ledger=missing` (the ledger was not found, so nothing was checked). Fix and re-run
until `ledger_check` exits 0 and `polish_check` exits 0 (or 2 with every meaning change
confirmed in the quality report). Paste both summaries into the quality report — they measure
preservation and coverage of what was found, not that the BRD is complete or correct.

**Render PDFs.** Run `scripts/render_pdf.py` on the four Markdown outputs (it writes a PDF next to
each). Keep the Markdown files — they are the editable source. If rendering fails (no Edge/Chrome),
say so and hand over the Markdown.

**Hand over.** Report: files written, organising principle and stage list, automatic workflows,
supporting user workflows (and user actions left out, with reasons),
counts (objectives, rules, acceptance criteria, NFRs, parameters, open questions), body size,
ledger coverage (findings and where they went), polish and meaning-check results, trigger
coverage, reviewer findings resolved and open, what was not inspected (limitations), and the
top questions for the business.
