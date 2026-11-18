# Output template (with readability targets)

The counts below are **readability targets, not caps**. When a stage has more rules than its
target, keep the most important in the stage and move the rest to **Appendix C — Additional
rules**. Nothing is ever dropped to meet a target: the ledger (`work/ledger.md`) records where
every finding went, and `scripts/ledger_check.py` fails on any finding without a destination.
**Target body size: 25–38 KB of Markdown (about 12–18 pages).** The body is everything before
Appendix A.

## Choosing the organising principle

- **Journey (default)** — when one business object moves through statuses (application,
  order, claim, ticket). Stages follow that object from origin to close-out.
- **Capability** — when there is no single flow (CRUD/business apps, APIs, libraries, batch
  feeds). Replace "Process stages" with "Capabilities" (same block structure, no stage order).

### Stage rules (journey)

- 6–10 stages, in the order the business object experiences them.
- **Stage 1 is where the object originates**: who sends or creates it, through which
  channels, and how its source, referrer or campaign is recorded. Intake processing (mail
  screening, file checks) follows as its own stage.
- Always include how work is **closed** (archive / retention / closure) if the system has it.
- One stage = one business outcome. An ordered sub-list in code (onboarding steps, rounds, a
  checklist) is **one** stage.
- **Not stages:** capacity planning, configuration, admin screens, monitoring, backups — these
  go in *Process overview → Before the process starts* or *Supporting features*.
- Name stages as business actions ("Customer requests a return", "Parcel intake", "Inspect the item"),
  never after modules.

## Numbering

Plain numbers only — no prefixes such as BO-, R, AC-, OQ-.

| Item | Numbering | Referred to elsewhere as |
|---|---|---|
| Objectives | `#` column 1, 2, 3 … | Objective 2 |
| Stage rules | `#` column 1, 2, 3 …, restarting in each stage | Stage 3 · Rule 2 |
| Stage acceptance criteria | `#` column 1, 2, 3 …, restarting in each stage; Covers = "Rules 1, 3" | Stage 3 · Criterion 1 |
| Automatic workflow rules / criteria (5.k) | Same, restarting in each workflow | 5.2 · Rule 1 |
| User workflow rules / criteria (6.k) | Same, restarting in each workflow | 6.3 · Rule 1 |
| Supporting-feature criteria | `#` column 1, 2, 3 … | Feature criterion 4 |
| Additional rules (Appendix C) | `#` column 1, 2, 3 … with a Stage column | Appendix C · 3 |
| Open questions | 1, 2, 3 … in order of importance — the same numbers in Appendix B and the open-questions file | Question 7 |

The "referred to as" form is used only in the traceability, open-questions and quality-report
files. The BRD body itself never cross-references rule numbers outside a Covers column.

**Ledger markers.** Every rule, criterion (stage, 5.k and 6.k workflow, and supporting-feature) and Appendix C
row ends with a hidden marker naming its ledger findings, inside the last cell:
`| 2 | Only a supervisor can override an inspection result. <!-- F-014 --> |`. Several IDs are
allowed (`<!-- F-014 F-015 -->`). Markers are invisible in the PDF and never edited away.

---

# <Product> — Business Requirements Document

## Index
Numbered list of sections and stages.

## 1. Executive summary
One lead sentence, then ≤ 8 bullets walking the journey in plain words. Finish with one bullet
on what is recorded (audit). No numbers from Appendix A.

### 1.1 Business problem
3–5 problems: **bold statement.** + one or two concrete sentences (name the actual kinds of
input, mistakes or delays the code guards against). Label the section
"*Inferred from the existing system.*"

### 1.2 Objectives
| # | Objective | How the product delivers it |
|---|---|---|
| 1 | <outcome, not feature> | <mechanism in plain words> (Stage n) |

5–8 rows. The stage reference in brackets is the only cross-reference allowed here. One line
after the table: "Business targets for these objectives are listed in the open questions."

### 1.3 Scope
**In scope:** ≤ 10 bullets. **Out of scope:** only what a reader might wrongly assume (≤ 5).

## 2. Actors and access
| Actor | Role in the process |
|---|---|

One row per role, external party and the System (background jobs). ≤ 3 sentences per row; lead
with what is distinctive and express roles as contrasts ("Everything an inspector does, plus …").
Describe what each role can do; access gaps go to open questions.

## 3. Process overview
**Before the process starts:** ≤ 6 numbered setup steps (who configures what), sub-bullets allowed.
**<Business object> status:** ≤ 8 bullets: start state, active stages, end states, what can be
reversed, holding/exception states. Optional Mermaid flowchart (≤ 15 nodes).

## 4. Process stages
Repeat per stage:

### Stage <n> — <business action>
**Goal:** one sentence, ≤ 20 words — the outcome this stage guarantees.

| Trigger | Who | Output |
|---|---|---|
| <concrete event / time and timezone / "clicks 'Start batch'"> | <actors> | <what exists afterwards> |

**Steps** — 3–7 numbered steps. When a step has several outcomes, list them as sub-bullets
with a bold label ("**New customer:** a customer record is created."). A band or mapping table
(score → action, round → verdict options, part → weight) may sit inside the steps.

**Business rules**
| # | Rule |
|---|---|
| 1 | <one testable policy, ≤ 30 words> |

Target 3–6 rules per stage; the rest go to Appendix C.

**Acceptance criteria**
| # | Given | When | Then | Covers |
|---|---|---|---|---|
| 1 | <concrete state, with real example values> | <action> | <observable business outcome> | Rules 1, 2 |

Target 2–5 criteria per stage: one happy path, one refusal/permission, one failure or
threshold edge. Every rule with a number, a role restriction or a status change has at least
one criterion in its stage — including rules moved to Appendix C (Covers: "Appendix C · 3").

## 5. Automatic and exception workflows
One framing sentence: "These run in the background or start from outside the main screens."

| Workflow | Runs when | What it does | Who is told | Covered in |
|---|---|---|---|---|
| <business name> | <schedule / event / link opened> | <effect in plain words> | <people notified, or "No one"> | Stage n / 5.k |

Every business-relevant trigger from the trigger register appears in this table (4–12 rows).
Workflows already fully described in a stage just point to it. For each workflow **not**
covered by a stage, add a block:

### 5.<k> <workflow name>
**Goal:** one sentence.
**Steps** — 2–5 numbered steps.
**Business rules** — `#` table, 1–4 rows.
**Acceptance criteria** — `#` table, 1–3 rows (same columns as stages).

A gap the code reveals (nobody told, a saved choice nothing uses) is stated factually in the
table ("No one") and explained in the open questions — not discussed here.

## 6. Supporting user workflows
One framing sentence: "These are things people do in the system outside the <object>'s journey."

| Workflow | Who | Starts from | What it achieves | Covered in |
|---|---|---|---|---|
| <business name, e.g. "Restore an archived batch"> | <roles> | <screen, or emailed link> | <outcome> | 6.k / Stage n / Section 7 |

Built from the **user-action register** (every route or form that changes something,
`work/triggers.md` §User actions, plus the crawl's forms and buttons). Group related actions
into one workflow ("Manage couriers" = add, edit, retire a courier, set its pickup days). Every
group not already a stage step appears in this table. A workflow with rules of its own —
permissions, limits, confirmations, refusals, what happens on failure, who is told — gets a block
(target 4–12 blocks):

### 6.<k> <workflow name>
**Goal:** one sentence. **Who:** the roles that may do it (and who may not, when the code refuses them).
**Steps** — 2–6 numbered steps, in the screen's words.
**Business rules** — `#` table, with markers.
**Acceptance criteria** — `#` table, same columns as stages, including one refusal for a role
that may not do it.

Typical examples: managing users and passwords, an outside party's own portal (customer, supplier, reviewer),
configuring scoring or schedules, bulk actions (archive, restore, delete a batch), approvals and
overrides, exports, backups and restores, upgrades, feedback. Screens that only show or look
things up stay in Section 7.

## 7. Supporting features
One framing sentence: "These sit alongside the <object>'s journey; it does not pass through them."
Display, search and reporting features, plus one row per 6.k workflow for completeness.
Target ≤ 14 rows (merge only true duplicates).

| Feature | What it does | Who |
|---|---|---|

### 7.1 Acceptance criteria for supporting features
| # | Feature | Given | When | Then |
|---|---|---|---|---|

At least one per feature where the code has a testable rule and no 6.k block covers it
(target ≤ 16 rows).

## 8. Non-functional requirements
| Area | Requirement |
|---|---|

Target ≤ 8 rows, business level: human control, auditability, security and access, privacy,
reliability, recoverability, configurability (+ performance only if the code sets limits the
business cares about). State only what the code shows.

## Appendix A — Configurable parameters (`brd+params`)
| Parameter (business name) | What it controls | Shipped default | Who can change it |
|---|---|---|---|

Tuning values only (weights, scores, size caps, timeouts, retries, bands). Every parameter
finding in the ledger appears here, however many rows that takes.

## Appendix B — Open questions (summary)
The first 12 questions of the open-questions file — which is sorted by importance, most
important first — as one-line items numbered 1–12 exactly as there. One closing line says how
many more the file holds.

## Appendix C — Additional rules
Only when some stages have more rules than their target. One framing sentence: "These rules
apply in the stages shown; they are listed here to keep the stages short."

| # | Stage | Rule |
|---|---|---|
| 1 | Stage 3 — Inspect the item | <rule, same writing rules as in the stages> <!-- F-031 --> |
