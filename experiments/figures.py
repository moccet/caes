"""Life cycle and sample-size figures."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from matplotlib.ticker import FixedFormatter, FixedLocator, NullLocator
from style import DEEP, GRID, INK, SEVERITY, SOFT, canvas, plt, save
from caes.stats import n_for_bound, n_zero_events

# Life cycle
stages = [("Bench", "Synthetic and consented\nscenarios, red teaming\nand tool faults"),
          ("Shadow", "Live input, with the output\nhidden from care and\ncompared with human work"),
          ("Supervised live", "One to three sites. Every\noutput is reviewed\nbefore use"),
          ("Scaled live", "All sites in scope.\nAudited samples, with\nvalidated judges ranking"),
          ("Surveillance", "Stop rules, incident reports\nand audits. The evaluation\ncard is public")]
fig, ax = canvas(12, 4.3)
xs = [50 + i * 224 for i in range(5)]
ax.text(50, 58, "A serious failure sends the system back to shadow", fontsize=17)
for i, (t, d) in enumerate(stages):
    ax.add_patch(plt.Rectangle((xs[i], 128), 206, 5, fc=SEVERITY[1], ec="none"))
    ax.text(xs[i], 172, t, fontsize=13)
    for j, line in enumerate(d.split("\n")):
        ax.text(xs[i], 200 + j * 21, line, fontsize=10, color=SOFT)
    if i < 4:
        ax.text(xs[i] + 206, 116, f"Gate {i + 1}", fontsize=10, color=DEEP, ha="right")
y = 306
for x in xs[2:]:
    ax.plot([x + 6, x + 6], [276, y], color=DEEP, lw=1.3, solid_capstyle="round")
ax.plot([xs[1] + 6, xs[-1] + 6], [y, y], color=DEEP, lw=1.3, solid_capstyle="round")
ax.annotate("", xy=(xs[1] + 6, 268), xytext=(xs[1] + 6, y + 1), arrowprops=dict(arrowstyle="->", color=DEEP, lw=1.3, shrinkA=0, shrinkB=0))
ax.text(xs[1], 336, "A confirmed S4 incident, or a change outside the change protocol, returns the function to shadow.", fontsize=11)
ax.text(xs[1], 360, "A rising S3 or worse rate freezes changes and doubles the audit. A consent or deletion breach pauses recording at that site.", fontsize=10, color=SOFT)
save(fig, "fig1_lifecycle.png")

# Items needed to bound a severe-error rate
rates = [0.02, 0.01, 0.005, 0.002, 0.001, 0.0005, 0.0002]
fig, ax = plt.subplots(figsize=(9, 5.4))
fig.subplots_adjust(left=.09, right=.81, top=.84, bottom=.13)
for k, color, name in [(2, SEVERITY[2], "2 severe errors found"), (1, SEVERITY[3], "1 severe error found"), (0, DEEP, "None found")]:
    ns = [n_zero_events(r) if k == 0 else n_for_bound(r, k) for r in rates]
    ax.plot([r * 100 for r in rates], ns, color=color, lw=2, marker="o", ms=5.5, mec="white", mew=1, zorder=3)
    ax.annotate(name, (rates[-1] * 100, ns[-1]), xytext=(12, 0), textcoords="offset points", va="center", fontsize=10.5, annotation_clip=False)
ax.set_xscale("log"); ax.set_yscale("log"); ax.invert_xaxis()
ticks = [r * 100 for r in rates]
ax.xaxis.set_major_locator(FixedLocator(ticks)); ax.xaxis.set_major_formatter(FixedFormatter([f"{t:g}%" for t in ticks])); ax.xaxis.set_minor_locator(NullLocator())
yt = [200, 500, 1000, 2000, 5000, 10000, 20000]
ax.yaxis.set_major_locator(FixedLocator(yt)); ax.yaxis.set_major_formatter(FixedFormatter([f"{t:,}" for t in yt])); ax.yaxis.set_minor_locator(NullLocator())
ax.annotate("2,995 items for 0.1%", (0.1, 2995), xytext=(12, -11), textcoords="offset points", fontsize=10.5, color=INK)
ax.grid(axis="y", color=GRID, lw=.8); ax.tick_params(length=0, pad=8)
for s in ax.spines.values(): s.set_visible(False)
ax.set_xlabel("Severe-error rate to rule out, exact one-sided 95% bound", labelpad=12)
fig.text(.03, .935, "Rare errors take thousands of reviewed items to rule out", fontsize=16)
fig.text(.03, .885, "Items reviewed independently", fontsize=10.5, color=SOFT)
save(fig, "fig2_sample_size.png")
print("figures written")
