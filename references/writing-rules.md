# Writing rules

## Sort every finding into one of three classes

| Class | Test | Goes to |
|---|---|---|
| **Business** | A business owner would recognise it, care about it, and sign it off | BRD body (rule, step, criterion, NFR) |
| **Parameter** | A tuning value an engineer or admin sets: weights, similarity scores, size caps, timeouts, retry counts, score bands | Appendix A (business name + what it controls + default) |
| **Implementation** | How it is built: libraries, AI models, OCR engines, regex, hashes, queues, tables, endpoints, internal status codes, ID formats, codenames, error strings | Traceability only |

Keep in the body only business-decision values: deadlines, response windows, retention,
counts the business chose ("two reminders", "archived after 30 days"), approval limits, and
score bands the business acts on (shown as a small table).

## Say the outcome, not the mechanism

| Don't (implementation) | Do (business) |
|---|---|
| An ML classifier with a keyword fallback routes support tickets. | Every ticket reaches a queue, even when automatic routing is unavailable. |
| Address similarity ≥ 0.9 plus a matching postcode. | Two customer records are merged only when the address and the postcode both match. |
| Order IDs from ORD-10001; codes XQ-#####. | *(omit)* |
| Refused with HTTP 409 "an export is already running". | Only one export runs at a time; a second is refused. |
| Job marked DEAD_LETTER after 3 retries. | A failed job is retried up to 3 times, then handed to a person with its reason. |

## Polish rules (checked by `scripts/polish_check.py`)

1. **No doubts in the body.** Never write "to be confirmed", "TBC", "open question", "unclear",
   "not yet", "appears to", "seems", "it is not known" in sections 2–7. State what the system
   does; put the doubt in the open-questions file. Allowed only: the "*Inferred from the existing
   system.*" label in 1.1 and the one targets line under 1.2.
2. **One idea per rule.** ≤ 30 words, ≤ 2 sentences. Split a rule with a condition, an
   exception and a fallback into separate rules.
3. **No asides in brackets.** No "(configurable)", "(see Appendix A)", "(thresholds below)",
   "(e.g. …)" in rules or steps. Brackets only for a short list of examples (≤ 6 words), e.g.
   "a file share (Drive, OneDrive, SharePoint, Dropbox)". State changeable values once, plainly:
   "Defaults: 2 reminders, 3 days apart, closed after 14 days."
4. **Numbers that map to outcomes go in a table.** Score bands, weights, options per level:
   a two-column table inside the steps. Not in a sentence.
5. **The screens' own words.** Use the UI's names for screens, folders, statuses, queues and
   scores (e.g. "Awaiting Inspection", "Exceptions queue", "Return Score"). Define a product term
   once, the first time it appears. An action label may be quoted when it is what the user
   clicks: "clicks 'Start batch'". Never use an internal term the UI does not show.
6. **Branching steps use labelled sub-bullets.** "**Same parcel scanned twice:** marked as a Duplicate."
7. **Concrete triggers.** Give the time and timezone, the interval, or the action label —
   "every 15 minutes; processed nightly at 01:00 CET or when someone clicks 'Start batch'".
8. **Concrete criteria.** Use realistic values: "a batch of 3 valid orders and 1 with a missing
   address", "a kettle delivered 31 days ago", "a Return Score of 72".
9. **Short goals.** ≤ 20 words, stating the outcome: "Accept only complete orders, and keep
   exactly one record per customer."
10. **Active voice, named actor.** "The system archives …", "A supervisor approves …". Avoid
    "is processed", "gets handled" without a subject.
11. **Steps ≤ 35 words each.** If longer, split or use sub-bullets.
12. **Framing sentences.** Sections 5, 6 and 7 start with one sentence saying how they relate to
    the journey.

## Vocabulary
- Products users see (Outlook, Teams, Excel, Microsoft 365) are fine; libraries and SDKs are not.
- "AI" is fine as a business word ("the AI suggests a category"); model names are not.

## Requirements quality
Each rule is necessary, unambiguous, singular, verifiable, and correct against the code.
Replace "valid", "appropriate", "quickly" with the actual condition.

**State the definition a rule depends on.** "A customer with a qualifying history is a Gold
member" is untestable; "Customers with 5 or more orders in the last 12 months are Gold
members; refunded orders never count" is.
When code and an AI instruction define the term differently, state the code's definition and
record the conflict as an open question.

**Keep every condition.** A rule that the code applies "only when", "unless", "for each" or
"at least n of m" keeps that condition in the BRD, word for word in meaning. Merging two rules
must keep every condition and exception of both.

## Numbering
Plain numbers in a `#` column, restarting per stage / workflow (see output-template.md
§Numbering). No prefixed IDs anywhere in the visible BRD. The only IDs are the hidden ledger
markers (`<!-- F-012 -->`) at the end of rule, criterion and Appendix C rows. Evidence and file
references never appear in the BRD.

## Unknowns
Code cannot show business targets, KPIs, owners, budgets or risk probabilities. They go to the
open-questions file; the BRD says so once, under 1.2.

## Don'ts
- Don't document dead code, disabled switches or demo/test paths as live behaviour.
- Don't copy README claims unless the code backs them.
- Don't repeat a rule in two stages — put it where the business object meets it first.
- Don't quote secrets, real personal data, or anything from `.env` / `secrets/`.
