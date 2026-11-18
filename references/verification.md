# Verification (Phase 6) — record results in `<Product>_quality-report.md`

## 0. Ledger (run `scripts/ledger_check.py <BRD> --code <CODE>` — 0 errors required)
- [ ] Every finding has a class and a disposition; "excluded" findings give a reason.
- [ ] Every business and parameter finding cites file:line evidence that resolves.
- [ ] Every rule, criterion and Appendix C row carries a marker whose IDs are in the ledger,
      and every disposition points to a row that exists and carries that ID.
- [ ] Every rule and criterion has a traceability entry.
- [ ] Every must / never / only line from the AI instruction files in `work/triggers.md` is a
      ledger finding or is listed in the quality report as checked and not applicable.

## 1. Evidence
- [ ] Every numbered item (objective, rule, criterion, NFR row, parameter) has file:line + code
      line in traceability, referenced as "Stage 3 · Rule 2" etc.
- [ ] No rule rests only on a comment, docstring, README or help text.
- [ ] Every number in the body and appendix matches the code default (re-grep each).
- [ ] Every status and role named exists in code; every permission claim matches a guard.
- [ ] Disabled features, demo paths and legacy switches are excluded or labelled.

## 2. Level and polish
- [ ] `polish_check.py --draft … --ledger …` reports 0 errors and 0 fact changes; every
      meaning change is fixed or confirmed in the quality report with the reason.
- [ ] No mechanism words (AI model names, OCR engine, regex, hash, token, queue, cron, JSON,
      API, endpoint, database, table, session, HTTP codes) or code identifiers in the body.
- [ ] Only business-decision values in the body; tuning values in Appendix A.
- [ ] Names for screens, statuses and scores match the UI (crawl digest or frontend text).

## 3. Structure
- [ ] Organising principle matches the codebase type; 6–10 stages (or capabilities).
- [ ] Stage 1 covers where the object originates (channels, source, referrer); close-out covered.
- [ ] No admin/capacity/backup stages.
- [ ] Sections near their targets in output-template.md (body 25–38 KB); overflow rules are in
      Appendix C, never dropped.
- [ ] Each stage: goal, trigger table, steps, rules, numbered criteria, each criterion covering
      at least one rule.
- [ ] Plain numbering only; no prefixed IDs; no rule repeated across stages.

## 4. Hidden workflows
- [ ] Every line in the trigger register is assigned: stage step, section 5 workflow,
      supporting feature, or "left out because …" (in the quality report).
- [ ] Every scheduled job, poller and emailed-link page (customer / supplier / external
      reviewer) appears in section 5's table.
- [ ] Gap checks, each gap → an open question:
  - a change that affects the business object or an external party but **tells no one**;
  - a choice users can save (opt-in, preference, flag) that **no decision reads**;
  - a schedule or interval whose description (comment, UI text, docs) **differs** from the
    configured value;
  - a background job that can **fail silently** (errors only logged).

## 4b. User workflows
- [ ] Every user action in `work/triggers.md` §User actions (and every crawl form or button that
      changes something) is assigned: stage step, section 6 workflow, supporting feature, or
      "left out because …" in the quality report (e.g. internal test endpoint, legacy switch off).
- [ ] Every 6.k block names who may do it and has a criterion for a role that may not.
- [ ] A user action with no guard found next to it is checked for router-level guards; if none,
      it is an open question (who may do this?).

## 5. Consistency
- [ ] No body statement presents as fact what an open question says is missing, broken or
      unenforced.
- [ ] Appendix B numbers match the open-questions file.
- [ ] Every crawl limitation that matters is disclosed in the open-questions file.
- [ ] Coverage: every settings module and inbound channel maps to a rule, a parameter, a
      supporting feature, or an open question saying it was left out.

## Metrics for the quality report

| Metric | Target |
|---|---|
| Body size | 25–38 KB |
| Rules (stages + workflows) | 30–55 |
| Rules covered by ≥ 1 acceptance criterion | ≥ 80% |
| Items with verified evidence | 100% |
| Trigger register lines assigned | 100% |
| User actions assigned | 100% |
| polish_check errors / fact changes | 0 / 0 |
| Meaning changes not fixed or confirmed | 0 |
| ledger_check errors | 0 |
| Findings with no disposition | 0 |
| polish_check warnings | ≤ 10 |
| Contradictions with open questions | 0 |
