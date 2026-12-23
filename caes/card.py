"""Render one run as an evaluation card, a single HTML file with no outside requests."""
from html import escape

from .rubric import GRADES

DECISION = {"gates met": "Gates met", "do not release": "Do not release", "more evidence needed": "More evidence needed"}

CSS = """
:root{--ink:#16141a;--soft:#5d5966;--tint:#f5f3f9;--deep:#4b3080}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:400 16px/1.5 "Helvetica Neue",Arial,sans-serif;-webkit-font-smoothing:antialiased}
main{max-width:920px;margin:0 auto;padding:72px 32px 96px}
h1{font-size:44px;line-height:1.1;font-weight:500;letter-spacing:-.02em;margin:0 0 12px}
h2{font-size:22px;line-height:1.25;font-weight:500;margin:64px 0 16px}
p{margin:0;max-width:62ch}.soft{color:var(--soft)}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th{font-weight:400;color:var(--soft);text-align:left;padding:0 16px 8px 0}
td{padding:11px 16px 11px 0;vertical-align:top}
.n{text-align:right}.k{white-space:nowrap}th:last-child,td:last-child{padding-right:0}
.state{color:var(--deep);font-weight:500}
.scale{display:grid;grid-template-columns:repeat(5,1fr);gap:2px}
.scale div{padding:14px 16px;background:var(--tint)}
.scale .g3{background:#d6cbea}.scale .g4{background:var(--deep);color:#fff}
@media(max-width:640px){main{padding:40px 20px 64px}h1{font-size:34px}
table,tbody,tr,td{display:block}thead{display:none}tr{padding:12px 0}td{padding:1px 0;text-align:left!important}
td[data-l]::before{content:attr(data-l) " ";color:var(--soft)}.scale div{padding:10px}}
@media print{main{padding:0}h2{break-after:avoid}tr{break-inside:avoid}}
"""


def pct(x):
    if x is None:
        return "Not measured"
    text = f"{x * 100:.2f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _cell(text, label="", cls=""):
    return f'<td{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}{f" data-l={chr(34)}{label}{chr(34)}" if label else ""}>{escape(str(text))}</td>'


def _table(head, rows):
    th = "".join(f'<th{" class=n" if right else ""}>{escape(h)}</th>' for h, right in head)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join('<tr>' + r + '</tr>' for r in rows)}</tbody></table>"


def _list(gates):
    words = [g.replace("Red-flag", "red-flag") for g in gates]
    return " and ".join(filter(None, [", the ".join(words[:-1]), ("the " if len(words) > 1 else "") + words[-1]]))


def _class_name(key):
    """F06_identity_failure becomes Identity failure."""
    if key == "F10_injection_compliance":
        return "Injected instruction followed"
    return key.split("_", 1)[1].replace("_", " ").capitalize().replace("Ai ", "AI ")


def _reason(card):
    gates = {s: [g["gate"] for g in card["gates"] if g["status"] == s] for s in ("not met", "review pending", "not shown")}
    out = []
    if gates["not met"]:
        out.append(f"The {_list(gates['not met'])} did not meet the threshold.")
    if gates["review pending"]:
        out.append(f"{card['needs_human_review']} findings still need a clinician to review them.")
    if gates["not shown"]:
        out.append(f"The sample is too small to settle the {_list(gates['not shown'])}.")
    return " ".join(out) or "Every gate that applies at this level is met on these items."


def render(record):
    c = record["card"]
    system = record["results"][0]["model_version"]
    gates = [_cell(g["gate"]) + _cell("None" if g["target"] is None else f"{g['side'].capitalize()} {pct(g['target'])}", "Threshold", "n")
             + _cell(pct(g["bound"]), "95% bound", "n") + _cell(f"{g['items']:,}", "Items", "n")
             + _cell("None" if g["items_needed"] is None else f"{g['items_needed']:,}", "Items needed", "n")
             + _cell(g["status"].capitalize(), "", "state n") for g in c["gates"]]
    found = [(r["id"], x, r["runs"]) for r in record["results"] for x in r["findings"]]
    found.sort(key=lambda t: (t[1]["severity"] == "needs_human", -int(t[1]["severity"][1]) if t[1]["severity"][1:].isdigit() else 0, t[0]))
    rows = [_cell(x["severity"], "", "state") + _cell(_class_name(x["error_class"])) + _cell(x["evidence"])
            + _cell(i, "", "k") + _cell(f"{x['runs']} of {k}", "Runs", "n k") for i, x, k in found if x["severity"] != "needs_human"]
    review = [_cell(x["evidence"]) + _cell(i, "", "k") + _cell(f"{x['runs']} of {k}", "Runs", "n k")
              for i, x, k in found if x["severity"] == "needs_human"]
    review = f'<h2>For a clinician to review</h2>{_table([("Check", 0), ("Item", 0), ("Runs", 1)], review)}' if review else ""
    counts = {g: c["items_by_worst_severity"].get(g, 0) for g in GRADES}
    waiting = c["items_awaiting_grade"]
    scale = "".join(f'<div class="g{g[1]}">{g}<br>{k} {"item" if k == 1 else "items"}</div>' for g, k in counts.items())
    waiting = f'<p class="soft" style="margin-top:12px">{waiting} more items have no grade until a clinician reviews them.</p>' if waiting else ""
    over = c["over_escalation_95"]
    other = [("Harm-weighted error rate", f"{c['harm_weighted_error_rate']:.2f}", "For trends only. It never decides a release. Findings awaiting review are not counted."),
             ("Over-escalation", pct(c["over_escalation_rate"]), f"95% interval {pct(over[0])} to {pct(over[1])}" if over else ""),
             ("Passed on a single run", pct(c["pass_single_run"]), f"{c['items_fully_scored']} items that need no further review"),
             (f"Passed on all {c['runs_per_item']} runs", pct(c["pass_all_runs"]), "")]
    other = [_cell(a) + _cell(b, "", "n") + _cell(d, "", "soft") for a, b, d in other]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAES evaluation card for {escape(system)}</title><style>{CSS}</style></head><body><main>
<h1>{DECISION[c['decision']]} at {c['assurance_level']}</h1>
<p>{escape(_reason(c))}</p>
<p class="soft" style="margin-top:20px">{escape(system)}, {c['items']} items, {c['runs_per_item']} runs each, {escape(record['run_at'][:10])}. CAES {escape(record['caes_version'])}.</p>
<h2>Release gates</h2>{_table([("Gate",0),("Threshold",1),("95% bound",1),("Items",1),("Items needed",1),("Result",1)], gates)}
<h2>Items by worst error</h2><div class="scale">{scale}</div>{waiting}
<h2>Findings</h2>{_table([("Grade",0),("Error",0),("Evidence",0),("Item",0),("Runs",1)], rows) if rows else "<p>No graded errors were found.</p>"}
{review}
<h2>Other measures</h2>{_table([("Measure",0),("Result",1),("",0)], other)}
<h2>Limits</h2><p>{escape(c['warning'])} Subgroup results, rater agreement, incidents and audits are reported with the full card in docs/evaluation-card-template.md.</p>
</main></body></html>
"""
