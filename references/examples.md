# Examples — target style, density and numbering

Imaginary systems. Copy the shape, level and tone — not the content.

## A journey stage done right (returns-handling system)

### Stage 3 — Inspect the returned item
**Goal:** Every returned item is checked before money goes back to the customer.

| Trigger | Who | Output |
|---|---|---|
| A parcel is scanned in at the warehouse, or an inspector clicks "Start inspection" | Warehouse inspector; System | An inspection result: accepted, partly accepted, or rejected |

**Steps**
1. The inspector opens the return and records the item's condition.
2. The system compares the item with what the customer said they were returning.
3. The result is one of these:
   - **Accepted:** the return moves to refund.
   - **Partly accepted:** a supervisor decides the refund amount.
   - **Rejected:** the item is sent back to the customer.
4. The customer is emailed the outcome.

**Business rules**
| # | Rule |
|---|---|
| 1 | Items returned more than 30 days after delivery are rejected, unless a supervisor overrides. <!-- F-021 --> |
| 2 | An item that differs from the order is never refunded automatically; a supervisor decides. <!-- F-022 --> |
| 3 | Only a supervisor can override an inspection result. Every override records who and why. <!-- F-023 F-024 --> |
| 4 | If the customer cannot be emailed, the result still stands and the support team is alerted. <!-- F-025 --> |

**Acceptance criteria**
| # | Given | When | Then | Covers |
|---|---|---|---|---|
| 1 | A kettle delivered 10 days ago, unused and in its box | It is inspected | It moves to refund and the customer is emailed | Rule 1 <!-- F-021 --> |
| 2 | A kettle delivered 31 days ago | It is inspected | It is rejected, unless a supervisor overrides | Rules 1, 3 <!-- F-021 F-023 --> |
| 3 | A toaster returned against an order for a kettle | It is inspected | It waits for a supervisor; no refund is issued | Rule 2 <!-- F-022 --> |

The hidden `<!-- F-0nn -->` markers tie each row to its ledger finding(s); they never show in
the PDF. Matching ledger rows:

| ID | Finding | Evidence | Class | Disposition |
|---|---|---|---|---|
| F-021 | Returns after 30 days rejected unless overridden | returns/inspect.py:88 | business | body: Stage 3 · Rule 1 |
| F-026 | Inspection photo limit 10 MB | returns/config.py:12 | parameter | appendix A: Inspection photo size |
| F-027 | Photos stored with a hashed file name | returns/storage.py:40 | implementation | impl |

## A band table inside the steps

2. Each return gets a refund route from its Return Score:

   | Return Score | Refund route |
   |---|---|
   | 80 or above | Instant refund |
   | 50 or above | Refund after inspection |
   | Below 50 | Supervisor review |

## Polish — before and after

| Before (draft) | After (polished) | Why |
|---|---|---|
| Items with a receipt, a photo or an order number are accepted as returnable (configurable). Items without one are judged by automated screening; if screening is unavailable, they are accepted only when the order is under 90 days old. | **Rule 1:** A return with a receipt, a photo or an order number is always accepted. **Rule 2:** A return without one is accepted only if the AI check finds proof of purchase. If the AI is unavailable, the order must be under 90 days old. | One idea per rule; no bracketed aside |
| Refunds are sent without review only when auto-refund is on; whether this is intended for high-value items is an open question. | Refunds wait for a person to approve them, unless auto-refund is on. | Doubt moved to the open-questions file |
| The return is filed as processed (status RET_DONE). | The return moves to the "Completed" folder. | Screen word, no internal code |
| A daily scheduled run, or an on-demand run. | Daily at 02:00 CET, or when someone clicks "Run returns batch". | Concrete trigger |
| Given an item exceeding the window, when inspected, then rejected. | Given a kettle delivered 31 days ago, when it is inspected, then it is rejected. | Concrete criterion |

## Section 5 — automatic and exception workflows

These run in the background or start from outside the main screens.

| Workflow | Runs when | What it does | Who is told | Covered in |
|---|---|---|---|---|
| Courier tracking sync | Every 2 hours | Marks returns delivered when the courier confirms it | No one | Stage 2 |
| Unclaimed return clean-up | Nightly at 01:00 CET | Closes returns whose parcel never arrived within 21 days | Customer, by email | 5.1 |
| Courier changes a pickup | When the courier reschedules in its own system | Updates the pickup time on the return | No one | 5.2 |

### 5.2 Courier changes a pickup
**Goal:** A pickup changed outside the system is reflected on the return.

**Steps**
1. The sync finds a pickup whose time changed in the courier's system.
2. The system updates the return's pickup time and records the change in its history.

**Business rules**
| # | Rule |
|---|---|
| 1 | A changed pickup time replaces the old one; the old time stays in the return's history. <!-- F-045 --> |

**Acceptance criteria**
| # | Given | When | Then | Covers |
|---|---|---|---|---|
| 1 | A pickup booked for Monday 10:00 | The courier moves it to Tuesday 14:00 | The return shows Tuesday 14:00 and its history records the change | Rule 1 <!-- F-045 --> |

(The fact that the customer is not told goes to the open questions, not here.)

## Section 6 — a supporting user workflow

| Workflow | Who | Starts from | What it achieves | Covered in |
|---|---|---|---|---|
| Restore an archived batch | Operations admin | Archive screen | Brings a closed batch of returns back into the live lists | 6.1 |
| Manage couriers | Operations admin | Settings → Couriers | Adds, edits or retires a courier | 6.2 |

### 6.1 Restore an archived batch
**Goal:** An archived batch can be brought back without losing its history. **Who:** Operations
admin; supervisors and inspectors cannot.

**Steps**
1. The admin opens the Archive screen and picks a batch.
2. They click "Restore batch" and confirm.
3. The returns and their history reappear in the live lists.

**Business rules**
| # | Rule |
|---|---|
| 1 | Only an Operations admin can restore a batch. <!-- F-041 --> |
| 2 | A restored return keeps its original inspection result and history. <!-- F-042 --> |

**Acceptance criteria**
| # | Given | When | Then | Covers |
|---|---|---|---|---|
| 1 | An archived batch of 25 returns | An Operations admin restores it | All 25 reappear with their history | Rules 1, 2 <!-- F-041 F-042 --> |
| 2 | A supervisor | They try to restore a batch | The system refuses | Rule 1 <!-- F-041 --> |

## Too technical (avoid)

> Rule 1 — `if (now - order.delivered_at).days > RETURN_WINDOW_DAYS` (default 30) set
> `inspection.status = "REJ_LATE"` and return HTTP 422; SKU match uses Levenshtein ≥ 0.9 and
> retries the warehouse API 3 times.

Variable names, an internal status code, an HTTP code, a similarity threshold and retry
mechanics. Business content: the 30-day window (body); the threshold (Appendix A); the rest
(traceability only).

## An Appendix A row

| Parameter (business name) | What it controls | Shipped default | Who can change it |
|---|---|---|---|
| Return window | Days after delivery within which a return is accepted | 30 days | Operations admin |

## An Actors row

| Actor | Role in the process |
|---|---|
| Supervisor | Everything an inspector does, plus overriding results and approving partial refunds. |

## An NFR row

| Area | Requirement |
|---|---|
| Auditability | Every approval, override and refund records who did it and when, and users cannot change that record. |
