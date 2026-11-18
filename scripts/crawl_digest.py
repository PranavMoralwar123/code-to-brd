"""Condense an observed-UI knowledge graph (`graph.json` with typed nodes and edges, as written by
azure-playwright-explorer) into a compact Markdown digest for BRD writing. Any other JSON crawl
gets a generic digest instead: page addresses and visible labels only.

Usage: python crawl_digest.py <graph.json> [--max N] > crawl-digest.md

The graph records what a browser crawl actually saw: screens, features, controls, form
fields, the API requests each action caused (with status codes and roles), the backend
route + guard + handler each request maps to, and crawl limitations. The digest keeps the
business-relevant parts and drops UI chrome repeated on every screen.
"""
import argparse
import os
import json
import re
import sys
from collections import Counter, defaultdict

CHROME_SHARE = 0.4      # a label on >= 40% of routes is global chrome (chat widget, theme, sidebar)
POLICY_RE = re.compile(
    r"(\d+\s*(?:day|days|hour|hours|hr|minute|minutes|min|%|of\s+\d+|mb|kb|pages?)\b"
    r"|\bauto[- ]?\w+|\bafter\b|\bonly\b|\boptional\b|\brequired\b|\bmandatory\b|\bmax(?:imum)?\b"
    r"|\bmin(?:imum)?\b|\blimit\b|\bexpire|\breject|\bremind|\bapprov|\bcannot\b|\bnot allowed\b)",
    re.I,
)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def is_observed_ui_graph(g):
    """The full format: an observed-UI knowledge graph with typed nodes and edges."""
    return (isinstance(g, dict) and isinstance(g.get("nodes"), list) and isinstance(g.get("edges"), list)
            and all(isinstance(n, dict) and "id" in n and "type" in n for n in g["nodes"][:50]))


ROUTE_KEYS = {"url", "path", "route", "href", "pathname", "page", "location"}
LABEL_KEYS = {"title", "label", "name", "text", "heading", "aria-label", "arialabel", "placeholder",
              "button", "buttons", "link", "links", "caption"}


def generic_digest(g, args):
    """Best effort for any other crawler's JSON: page addresses and visible labels only."""
    routes, labels = Counter(), Counter()

    def walk(node, key=""):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, str(k).lower())
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str):
            text = node.strip()
            if not text or len(text) > 120:
                return
            if key in ROUTE_KEYS and (text.startswith(("/", "http://", "https://")) or "/" in text):
                routes[re.sub(r"^https?://[^/]+", "", text) or "/"] += 1
            elif key in LABEL_KEYS and len(text) <= 80:
                labels[text] += 1

    walk(g)
    out = ["# Crawl digest (generic)", "",
           "**Format not recognised as an observed-UI knowledge graph** (an object with typed `nodes` "
           "and `edges`). This digest lists only page addresses and visible labels found anywhere in "
           "the file. Not available: role refusals, actions → API calls, and screen → code links. Use "
           "it for screen vocabulary only; take every rule and permission from the code.", "",
           f"## Pages / routes ({len(routes)})", ""]
    out += [f"- `{r}`" + (f" ×{n}" if n > 1 else "") for r, n in sorted(routes.items())[: args.max * 3]]
    out += ["", f"## Visible labels ({len(labels)}, most frequent first)", ""]
    out += ["; ".join(t for t, _ in labels.most_common(args.max * 5))]
    text = "\n".join(out) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.out} ({os.path.getsize(args.out) // 1024} KB, generic format)")
    else:
        print(text)


def first(*vals):
    for v in vals:
        if v:
            return v
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("--max", type=int, default=40, help="max items per list")
    ap.add_argument("--out", help="write the digest to this file instead of printing it")
    args = ap.parse_args()
    g = load(args.graph)
    M = args.max
    if not is_observed_ui_graph(g):
        generic_digest(g, args)
        return

    nodes = {n["id"]: n for n in g["nodes"]}
    by_type = defaultdict(list)
    for n in g["nodes"]:
        by_type[n["type"]].append(n)
    out_edges = defaultdict(list)
    in_edges = defaultdict(list)
    for e in g["edges"]:
        out_edges[e["from"]].append(e)
        in_edges[e["to"]].append(e)

    def outs(nid, etype):
        return [nodes[e["to"]] for e in out_edges[nid] if e["type"] == etype and e["to"] in nodes]

    def ins(nid, etype):
        return [nodes[e["from"]] for e in in_edges[nid] if e["type"] == etype and e["from"] in nodes]

    prov = g.get("provenance", {})
    runs = prov.get("runs", {})
    run_role = {rid: r.get("role") for rid, r in runs.items()}

    def user_role(node):
        """The crawled user role (admin/manager/...), from the run the observation belongs to.
        Node 'role' properties are ARIA roles (button, page), not user roles."""
        p = node.get("properties", {})
        for key in ("observationId", "recordedStepId"):
            rid = str(p.get(key) or "").split(":")[0]
            if rid in run_role:
                return run_role[rid]
        for o in p.get("observations") or []:
            if isinstance(o, dict) and o.get("runId") in run_role:
                return run_role[o["runId"]]
        return None

    # ── endpoint template -> route declaration -> guards + handler ───────────────
    def endpoint_info(tpl):
        decl = outs(tpl["id"], "DECLARED_BY")
        guards, handler = set(), None
        for d in decl:
            guards |= {gd["label"] for gd in outs(d["id"], "GUARDED_BY")}
            p = d["properties"]
            if p.get("file"):
                handler = f"{p.get('handler', '?')} ({p['file']}:{p.get('line', '?')})"
        return sorted(guards), handler

    # ── requests: status per template and per role (role via the action that caused it) ──
    tpl_of_endpoint = {}
    for ep in by_type["ApiEndpoint"]:
        t = outs(ep["id"], "INSTANCE_OF_TEMPLATE")
        if t:
            tpl_of_endpoint[ep["id"]] = t[0]["id"]
    status_by_tpl = defaultdict(Counter)
    denied = defaultdict(set)  # template label -> roles denied
    for rq in by_type["ApiRequest"]:
        eps = outs(rq["id"], "REQUESTED_ENDPOINT")
        tpl_id = tpl_of_endpoint.get(eps[0]["id"]) if eps else None
        if not tpl_id:
            continue
        status = rq["properties"].get("status")
        roles = set()
        actions = [nodes[e["to"]] for e in out_edges[rq["id"]]
                   if e["type"] == "REQUEST_OBSERVED_DURING_ACTION" and e["to"] in nodes]
        actions += [nodes[e["from"]] for e in in_edges[rq["id"]]
                    if e["type"] == "CAUSED_REQUEST" and e["from"] in nodes]
        for a in actions:
            r = user_role(a)
            if r:
                roles.add(r)
        status_by_tpl[tpl_id][status] += 1
        if status in (401, 403):
            denied[nodes[tpl_id]["label"]] |= roles or {"(role not attributed)"}

    # ── screens -> area, endpoints used ─────────────────────────────────────────
    area_of_screen, screen_route = {}, {}
    for e in g["edges"]:
        if e["type"] == "IN_AREA" and e["from"].startswith("Screen") and e["to"] in nodes:
            area_of_screen[e["from"]] = nodes[e["to"]]["label"]
    for sid in {e["from"] for e in g["edges"] if e["from"].startswith("Screen")} | {
            e["to"] for e in g["edges"] if e["to"].startswith("Screen")}:
        n = nodes.get(sid, {})
        p = n.get("properties", {})
        screen_route[sid] = first(p.get("route"), p.get("path"), p.get("pattern"), n.get("label"), sid)
    for e in g["edges"]:
        if e["type"] == "ACCESS" and e["to"] in screen_route:
            url = e["properties"].get("url", "")
            m = re.match(r"https?://[^/]+(/[^?#]*)", url)
            if m and screen_route[e["to"]].startswith("Screen"):
                screen_route[e["to"]] = m.group(1)

    endpoints_by_area = defaultdict(set)
    for e in g["edges"]:
        if e["type"] == "USED_ON" and e["to"] in nodes:
            area = area_of_screen.get(e["from"], screen_route.get(e["from"], "?"))
            endpoints_by_area[area].add(e["to"])

    # ── features, controls, form fields by route; chrome filtering ──────────────
    routes_of_label = defaultdict(set)
    controls_by_route = defaultdict(set)
    for c in by_type["Control"]:
        r = c["properties"].get("route") or "?"
        lab = (c["label"] or "").strip()
        if lab:
            routes_of_label[lab].add(r)
            controls_by_route[r].add(lab)
    all_routes = {r for rs in routes_of_label.values() for r in rs}
    chrome = {l for l, rs in routes_of_label.items() if len(rs) >= max(3, CHROME_SHARE * len(all_routes))}

    features_by_route = defaultdict(list)
    fields_by_route = defaultdict(list)
    for f in by_type["Feature"]:
        p = f["properties"]
        r = p.get("route") or "?"
        name = p.get("businessName") or f["label"]
        if f["label"] in chrome or name in chrome:
            continue
        features_by_route[r].append(f"{f['label'][:70]}" + (f" ({p.get('kind')})" if p.get("kind") else ""))
        for ff in outs(f["id"], "HAS_FIELD"):
            fp = ff["properties"]
            rules = fp.get("rules") or {}
            fields_by_route[r].append(
                f"{fp.get('label', ff['label'])[:60]} — {fp.get('type', '?')}"
                f"{', required' if fp.get('required') else ''}"
                f"{', ' + json.dumps(rules) if rules else ''}"
                f"{' → ' + ', '.join(fp.get('commits') or []) if fp.get('commits') else ''}"
            )

    area_routes = defaultdict(set)
    for a in by_type["Area"]:
        key = a["properties"].get("key")
        name = f"{a['label']} ({key})" if key and key != a["label"] else a["label"]
        if key and key.startswith("/"):
            area_routes[name].add(key)
    area_name_by_label = {}
    for a in by_type["Area"]:
        key = a["properties"].get("key")
        area_name_by_label[a["label"]] = f"{a['label']} ({key})" if key and key != a["label"] else a["label"]
    endpoints_by_area = {area_name_by_label.get(k, k): v for k, v in endpoints_by_area.items()}

    def routes_under(prefix, pool):
        return [r for r in pool if r == prefix or r.startswith(prefix.rstrip("/") + "/")]

    def route_area(route):
        for area, rs in area_routes.items():
            if any(routes_under(r, [route]) for r in rs):
                return area
        return None

    # ── output ───────────────────────────────────────────────────────────────────
    sink = open(args.out, "w", encoding="utf-8") if args.out else sys.stdout
    w = sink.write
    cs = prov.get("crawlSummary", {})
    access_states = Counter(e["properties"].get("state") for e in g["edges"] if e["type"] == "ACCESS")
    flows_v = Counter(f.get("verification") for f in g.get("flows", []))
    w("# Crawl digest\n\n")
    w(f"Schema: {g.get('schemaVersion')} · application: {g.get('applicationId')}\n\n")
    w("## Crawl quality — read before trusting anything below\n\n")
    w(f"- Crawl status: **{cs.get('status')}** (budget exhausted: {cs.get('budgetExhausted')}, "
      f"interrupted: {cs.get('interrupted')})\n")
    w(f"- Partial routes: {cs.get('partialRoutes')}\n- Pending (never explored): {cs.get('pendingRoutes')}\n")
    w(f"- Roles crawled: {sorted(set(run_role.values()))}\n")
    w(f"- Role access probes: {dict(access_states)}"
      + ("  ⚠ **no usable role-access data — use observed authorization denials below instead**\n"
         if access_states and set(access_states) <= {"unknown"} else "\n"))
    w(f"- Action outcomes: {dict(flows_v)} (observed ≠ proof of business success)\n")
    w(f"- Exhaustive coverage proven: {prov.get('exhaustiveCoverageProven')}; "
      f"backend execution proven: {prov.get('runtimeBackendExecutionProven')}\n")
    w("- Limitations stated by the crawler:\n")
    for lim in g.get("limitations", []):
        w(f"  - {lim}\n")
    zero = [l for l in routes_of_label if re.match(r"^0\s+\w", l)]
    if len(zero) >= 5:
        w(f"- ⚠ Many counters read 0 (e.g. {', '.join(sorted(zero)[:6])}): the environment held little or "
          "no business data, so data-dependent behaviour was not exercised.\n")

    w("\n## Observed authorization denials (runtime role evidence)\n\n")
    if denied:
        w("| Endpoint | Denied for roles |\n|---|---|\n")
        for tpl, roles in sorted(denied.items())[:M * 2]:
            w(f"| `{tpl}` | {', '.join(sorted(roles))} |\n")
    else:
        w("None observed.\n")

    w("\n## Areas (business capabilities as users see them)\n")
    areas_sorted = sorted(area_routes, key=lambda a: a.lower())
    for area in areas_sorted:
        routes = sorted(r for r in area_routes[area] if r)
        w(f"\n### {area}\n\n- Screens: {', '.join(routes)}\n")
        feats, ctrls, fields = [], set(), []
        for r in routes:
            feats += features_by_route.get(r, [])
            ctrls |= {c for c in controls_by_route.get(r, set()) if c not in chrome}
            fields += fields_by_route.get(r, [])
        if feats:
            w(f"- Features ({len(feats)}): " + "; ".join(sorted(set(feats))[:M]) + "\n")
        if ctrls:
            w(f"- Controls ({len(ctrls)}): " + "; ".join(sorted(ctrls)[:M]) + "\n")
        if fields:
            w("- Form fields:\n" + "".join(f"  - {x}\n" for x in sorted(set(fields))[:M]))
        tpls = sorted(endpoints_by_area.get(area, set()), key=lambda t: nodes[t]["label"])
        if tpls:
            w("- Backend calls seen on these screens:\n")
            for t in tpls[:M]:
                guards, handler = endpoint_info(nodes[t])
                st = dict(status_by_tpl.get(t, {}))
                w(f"  - `{nodes[t]['label']}` — guard: {', '.join(guards) or 'none found'}"
                  f"{' — handler: ' + handler if handler else ''}{' — statuses: ' + str(st) if st else ''}\n")

    w("\n## Policy-bearing UI text (labels that state a rule, limit or timing)\n\n")
    seen = set()
    for lab, rs in sorted(routes_of_label.items()):
        if POLICY_RE.search(lab) and lab not in chrome and lab not in seen and not re.fullmatch(r"\d+\s*\w*", lab):
            seen.add(lab)
            area = next((route_area(r) for r in rs if route_area(r)), None)
            w(f"- \"{lab[:140]}\" — {area or ', '.join(sorted(rs))[:60]}\n")
    for f in by_type["FormField"]:
        lab = f["properties"].get("label", f["label"])
        if POLICY_RE.search(lab) and lab not in seen:
            seen.add(lab)
            w(f"- Field: \"{lab[:140]}\"\n")

    w("\n## Backend endpoints declared in code but never reached from the UI\n\n")
    w("Possible background jobs, external-party links (customer, reviewer, applicant), admin-only "
      "actions not clicked, or dead code. Verify in code before treating as live.\n\n")
    unreached = defaultdict(list)
    for t in by_type["ApiEndpointTemplate"]:
        if t["properties"].get("reachedFromUi") is False:
            guards, handler = endpoint_info(t)
            file = handler.split("(")[-1].split(":")[0] if handler else "?"
            unreached[file].append(f"{t['label']}{' [' + ', '.join(guards) + ']' if guards else ''}")
    for file, eps in sorted(unreached.items(), key=lambda kv: -len(kv[1])):
        w(f"- `{file}` ({len(eps)}): " + "; ".join(sorted(eps)[:12]) + (" …" if len(eps) > 12 else "") + "\n")

    w("\n## Guards (from code, linked by the crawler)\n\n")
    for gd in by_type["Guard"]:
        routes = ins(gd["id"], "GUARDED_BY")
        p = gd["properties"]
        w(f"- **{gd['label']}** ({p.get('file')}:{p.get('line')}) protects {len(routes)} routes\n")

    w(f"\n## Global UI chrome (filtered out above, on ≥{int(CHROME_SHARE * 100)}% of screens)\n\n")
    w("; ".join(sorted(chrome)[:M]) + "\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
