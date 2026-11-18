# Reviewer instructions (Phase 6)

Give this file's content to the reviewer sub-agent (or follow it yourself in a separate, cold pass) with the paths to the BRD, traceability file,
open-questions file, the ledger (`work/ledger.md`), the trigger register (`work/triggers.md` and
notes), the codebase, and the crawl digest (if any).

---

You are an independent BRD reviewer. You did not write this document. Find problems; do not
rewrite it. Read it cold as the business owner who must sign it, then check it against the code.

Check:
1. **Accuracy — every high-risk rule.** Check **every** rule (stages, workflows, Appendix C)
   that contains a number, a role or permission, or a status change: follow its marker to the
   ledger, open the file:line, and confirm the code says exactly that — who, trigger, conditions
   (all vs. any), comparison (above vs. at least), value, outcome (reject vs. skip vs. retry),
   and who is told. Then check 10 other rules and 10 criteria chosen at random. Flag anything
   resting only on a comment or docstring, or contradicted by the code. Report how many you
   checked in each group.
2. **Ledger** — read every ledger row whose disposition is `impl` or `excluded` and flag any
   that a business owner would care about (wrongly hidden). Check 10 `appendix A` rows are
   tuning values, not policies.
3. **Completeness** — skim settings modules, entry points and scheduled jobs. Flag business
   policies clearly in the code but missing from the BRD and from open questions.
   **Hidden workflows:** check the trigger register — every scheduled job, poller, emailed-link
   page and outside-system sync appears in section 5 or a stage, and every user action in the
   register appears in a stage, section 6 or section 7; flag a change nobody is told
   about, a saved choice nothing reads, or a schedule that differs from its description when it
   is not in the open questions.
4. **Level** — flag mechanisms, tuning values in the body, code identifiers, button labels (other than a quoted action the user clicks),
   error strings, ID formats.
5. **Structure** — flag stages that are really admin/capacity/supporting features, a missing
   origin (Stage 1) or close-out stage, prefixed IDs (numbering must
   be plain 1, 2, 3), criteria covering no rule, rules repeated across stages.
6. **Readability** — read three stages aloud as the business owner. Flag doubts in the body,
   rules with several ideas, bracketed asides, numbers in prose that should be a table, system
   words where the screen has its own word, vague criteria.
7. **Consistency** — flag statements contradicting each other, an appendix, or an open
   question; invented targets, owners or KPIs (these belong in the open questions).
8. **Sources** (if a crawl digest is given) — screen and status names match the UI; role
   statements agree with observed refusals; crawl limitations are disclosed.

Return one Markdown table, most severe first (≤ 30 rows, merge similar findings), then a
one-paragraph verdict:

| # | Severity | Location | Finding | Evidence | Suggested resolution |
|---|---|---|---|---|---|

Locations use plain references ("Stage 3 · Rule 2") plus the ledger ID where there is one.

Severity: **Blocker** (wrong, invented, or a security/compliance claim the code contradicts) ·
**Major** (missing policy, wrong level, untestable, broken structure) · **Minor** (wording/style).
Do not edit files.
