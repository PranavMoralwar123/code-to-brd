# Discovery — where business facts live

## Reading order
1. `inventory.py` output (pointer list — leads, not facts).
2. README, `docs/`, deploy notes, manuals, decks, release notes (intent and vocabulary).
3. `.env.example`, settings/config modules, `docker-compose` (shipped defaults). Never `.env` or `secrets/`.
4. Dependency manifest (integrations: mail, calendar, payments, AI, storage).
5. Schema / migrations / ORM models (business objects, statuses).
6. Entry points: route registration, scheduled jobs, queue/mail consumers, CLI commands.
7. UI navigation and screen text (vocabulary; or the crawl digest if given).

Skip vendored code, build output, backups and generated files.

## Codebase types → organising principle

| Type | Signals | Organise by |
|---|---|---|
| Workflow / pipeline | One business object with a status lifecycle; schedulers; guarded transitions | **Journey stages** |
| Business app (CRUD) | Many entities with forms, validations, role menus, reports | Capabilities |
| API / platform | Mostly routes and contracts; API keys; rate limits | Capabilities offered to consumers |
| Batch / data / ETL | Jobs, SQL, mappings, file drops | Data flows (source → rules → output), as stages |
| Library / SDK | Public functions; usage docs; no deployable app | Capabilities for consumers |
| Legacy (COBOL, stored procs, Forms, VB6, RPG) | JCL, copybooks, transactions, screen maps | Business functions as users know them |
| Front-end / mobile only | Screens; logic in a remote API | User goals (note: client-side rules are not guarantees) |

A mixed system: primary type for the main structure, plus one supporting-feature row or extra
stage per secondary type.

## Where each kind of fact hides

| Fact | Look in |
|---|---|
| Business object & statuses | Schema, status enums/constants, every assignment to the status field |
| Actors & permissions | Auth module, guards/decorators/middleware, router-level dependencies, role seeds, frontend route guards; token/magic-link routes ⇒ external actors |
| Rules | Guard clauses and refusals with user-facing messages, validation schemas, DB constraints, comparisons with numbers, idempotency checks and locks |
| Values / defaults | Where a setting is **defined** (dict defaults, constants, env defaults) — not just where it is read |
| Failure behaviour | Retry loops, fallbacks, try/except that continues, dead-letter/exhausted states |
| Schedules | Cron strings, schedulers (APScheduler, Celery beat, Quartz, Hangfire, @Scheduled), compose/env |
| Audit | Audit/log writes and which actions they record |
| Notifications | Email templates, notification services (who is told what, when) |
| AI behaviour | Prompt, SKILL and instruction files (listed with their must / never / only lines by `triggers.py`) — the prompt is the rule set when the code applies the AI's output. Each such line becomes a ledger finding: business rule, open question (e.g. code and prompt disagree), or excluded with a reason. |
| Acceptance criteria | Existing tests and fixtures; otherwise thresholds and refusals |

## Per-stack entry points

| Stack | Look for |
|---|---|
| FastAPI / Flask | `@router.get/post`, `APIRouter(prefix=…, dependencies=…)`, `Depends(...)` guards |
| Django | `urls.py`, views, admin, management commands, signals |
| Express / Nest | `router.get/post`, `@Controller`, guards, middleware |
| Spring | `@RestController`, `@PreAuthorize`, `@Scheduled`, `@KafkaListener` |
| ASP.NET | `[Route]`, `[Authorize(Roles=…)]`, hosted services |
| Rails | `routes.rb`, `before_action`, jobs, schedules |
| COBOL / mainframe | JCL streams, CICS transactions, BMS maps, copybooks, EVALUATE/IF blocks |
| Stored procedures | Procedure/trigger bodies, RAISERROR messages, agent jobs |
| Data platforms | DAG schedules, model SQL filters/calculations, data-quality tests |

## Hidden workflows — build the trigger register

Screens show only what users click. Much of a system's behaviour starts elsewhere. Follow
**triggers**, not screens. `scripts/triggers.py` lists leads in each category; confirm each in code.

| Trigger kind | Where to look | Typical business workflow |
|---|---|---|
| Schedules | Scheduler registrations, cron strings, interval jobs, startup hooks | Nightly runs, reminders, auto-close, archive, sync, backups |
| Pollers and consumers | Polling loops, mailbox/queue consumers, webhooks, listeners | Mail intake, external system updates |
| Emailed / token links | Routes with a token in the path, magic-link and one-time-code flows | Outside parties acting: booking, approving, giving feedback |
| Outbound messages | Email/notification send calls, templates | Who is told what, and when |
| Status writes | Every assignment of the business object's status | Automatic transitions nobody clicks |
| Audit events | Names passed to the audit/log writer | A catalogue of business events the developers chose to record |
| Sync with outside systems | Calendar, mailbox, storage reconciliation | What happens when someone changes data outside the app |
| Saved choices | Flags/preferences users can set | Opt-ins and preferences — check something reads them |

For each trigger, note: **what starts it → who or what acts → what changes → who is told**.
The crawl digest's "endpoints never reached from the UI" list is a second checklist: every
file in it must be explained (background job, emailed link, admin action not clicked, or dead code).

Ask of every trigger:
- What happens when the outside party changes something directly (deletes a calendar event,
  replies to a mail, edits a shared file)? Is anyone told?
- Does every user choice saved on an emailed-link page change a later decision?
- Does the configured interval match what comments, UI text and docs claim?

## User workflows — build the user-action register

Stages follow the business object, so things people do *around* it are easy to miss: managing
users, their own portal, settings that change outcomes, bulk actions, approvals, exports,
backups. `triggers.py` lists every route that changes something (§User actions) with its
handler and nearby guard; the crawl adds forms and buttons that people actually see.

For each action, note: **who may do it → from where → what changes → what is refused → who is
told**. Group actions that serve one goal into one workflow. Assign each group to a stage step,
a section 6 workflow, a section 7 feature row, or "left out because …". An action the code
lets anyone signed in perform, while the screen shows it only to some roles, is an open question.
