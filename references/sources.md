# Combining sources (code, crawl, code graph, docs)

Code is required; the others are optional and only ever confirm, name or locate — they never
replace code evidence for a rule.

## What each source is good for

| Source | Strong for | Blind to |
|---|---|---|
| Code | Rules, values, permissions, background processing | Users' vocabulary; what is actually live |
| Crawl digest | Screen names and wording, live features, role refusals observed at runtime, UI → endpoint → handler links | Back-end rules, jobs, anything not clicked or needing data |
| Code graph | Module clusters, call paths, coverage of large codebases | Conditions and values inside functions |
| Docs | Intent, terminology | Whether it is still true |

## Confidence (traceability file only)

| Label | Meaning | In the BRD body? |
|---|---|---|
| **Confirmed** | Code enforces it and the crawl observed it (screen, refusal, or UI text with the same value) | Yes |
| **Code-only** | Code enforces it; not observed (background, unvisited screen, no data) | Yes |
| **UI-only** | Shown in the UI, no enforcing code found | Only as a capability; any implied rule → open question |
| **Inferred** | From structure, names, docs or a graph cluster alone | No — open question |

## Conflicts

| Conflict | Resolution |
|---|---|
| UI text or a document states a value; code enforces another | BRD states the code's value; open question records the mismatch |
| Code guard restricts a role; crawl shows that role succeeding (or the reverse) | Look for router-level or middleware guards; unresolved → open question |
| Code has a feature the crawl never reached | Code-only, after checking it isn't behind a disabled flag |
| Values differ between config files (code default vs deployment files) | Use the deployed value, name it "as shipped", record the conflict |

## Using a crawl
- Read the digest's *Crawl quality* first. Partial crawls, unusable role probes and empty data
  become a scope caveat in the BRD's process overview or NFR notes, and open questions — never
  silent gaps.
- Crawl areas suggest stages/capabilities and give their names.
- **Screen vocabulary:** take names for screens, folders, statuses, counters, queues and action
  labels from the digest's controls and features; prefer them over code names in the BRD.
- **Unreached endpoints:** feed the digest's "never reached from the UI" list into the trigger
  register (discovery.md §Hidden workflows); each file must be explained.
- **Observed refusals** confirm role statements; "guard: none found" on a changing action is a
  lead for an access open question.
- Start code reading from the handler file:line the digest lists for each screen.

## Making the next crawl useful (tell the user if missing)
Working logins for every role · realistic sample data in several statuses · enough budget to
reach every route · external-actor links as start URLs · form tasks enabled · same source
revision as the analysed code.
