"""Overview of CAES: error classes and severity, gates by assurance level, stages and stop rules."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from style import DEEP, INK, SEVERITY, SOFT, canvas, plt, save
from caes.rubric import LEVELS, load
from caes.stats import n_zero_events

R = load()
fig, ax = canvas(12, 6.3)
def T(x, y, s, size=11, color=INK, va="baseline", **k):
    for i, line in enumerate(s.split("\n")):       # one line at a time, so the spacing is even
        ax.text(x, y + (14 if va == "top" else 0) + i * 21, line, fontsize=size, color=color, **k)
pct = lambda v: f"{v * 100:g}%"
A, B, C = 50, 440, 845

T(A, 62, "Grade every error", 17)
T(A, 104, "11 classes for ambient notes", 11.5)
T(A, 124, "Fabrication, omission, wrong speaker,\nreversed negation, number dose or side,\ntiming, unsupported inference, context bleed,\nstigmatising language, misplacement, upcoding", 10, SOFT, va="top")
T(A, 250, "12 classes for the front desk", 11.5)
T(A, 270, "Missed red flag, wrong triage, booking error,\nno answer, misinformation, identity failure,\nno AI disclosure, distress mishandled,\nunauthorised action, injected instruction,\nprivacy leak, unsafe containment", 10, SOFT, va="top")
T(A, 424, "Severity and harm weight", 11.5)
for i in range(5):
    x = A + i * 62
    ax.add_patch(plt.Rectangle((x, 442), 60, 58, fc=SEVERITY[i], ec="none"))
    T(x + 30, 477, f"S{i}", 12.5, "white" if i >= 3 else INK, ha="center")
    T(x + 30, 522, str(R["weights"][f"S{i}"]), 10.5, SOFT, ha="center")
T(A, 562, "Graded by the harm that could follow if\nnobody corrected the error.", 10, SOFT, va="top")

T(B, 62, "Set the bar by assurance level", 17)
cols = [B + 192 + i * 50 for i in range(4)]
g = [R["gates"][l] for l in LEVELS]
rows = [("S4 errors below", [pct(v["S4_upper"]) for v in g]),
        ("Items with no S4 error", [f"{n_zero_events(v['S4_upper']):,}" for v in g]),
        ("S3 or worse below", [pct(v["S3plus_upper"]) for v in g]),
        ("Red flags caught", ["Not set" if v["redflag_sensitivity_lower"] is None else pct(v["redflag_sensitivity_lower"]) for v in g]),
        ("Judge sensitivity", [pct(v["judge_s3plus_sensitivity_lower"]) for v in g])]
for x, l in zip(cols, LEVELS): T(x, 104, l, 11, SOFT, ha="right")
for r, (name, vals) in enumerate(rows):
    y, hot = 152 + r * 52, r == 1
    T(B, y, name, 10.5, DEEP if hot else INK)
    for x, v in zip(cols, vals): T(x, y, v, 11, DEEP if hot else INK, ha="right")
T(B, 424, "How a level is set", 11.5)
T(B, 442, "Worst plausible harm, how often the function\nacts, and how often a trained person catches\nits errors.", 10, SOFT, va="top")
T(B, 562, "Exact one-sided 95% bounds. Judge sensitivity\nis for errors graded S3 or worse.", 10, SOFT, va="top")

T(C, 62, "Release in stages", 17)
stages = [("Bench", "Test scenarios only"), ("Shadow", "Live input, output hidden"), ("Supervised", "Every output reviewed"),
          ("Scaled", "Audited sample reviewed"), ("Surveillance", "Watched for drift")]
for i, (s, d) in enumerate(stages):
    y = 100 + i * 46
    T(C, y + 4, s, 11.5); T(C + 112, y + 4, d, 10, SOFT)
T(C, 340, "When it has to stop", 11.5)
stops = [("An S4 error reaches a person", "Suspend within 24 hours"), ("The S3 or worse rate rises", "Freeze changes and double the audit"),
         ("A change outside the protocol", "Return to shadow"), ("A consent or deletion breach", "Pause recording at that site")]
for i, (a, b) in enumerate(stops):
    y = 368 + i * 46
    T(C, y, a, 10.5); T(C, y + 18, b, 10, DEEP)
T(C, 562, "A tripling of the S3 or worse rate is found in\n521 audited items on average.", 10, SOFT, va="top")
save(fig, "fig0_overview.png")
print("ok")
