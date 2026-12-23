"""Shared look for the figures. White ground, one violet ramp for severity and emphasis, no boxes."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures")
INK, SOFT, GRID, DEEP = "#16141a", "#5d5966", "#e9e6ef", "#4b3080"
SEVERITY = ["#f1edf8", "#d6cbea", "#ad99d1", "#7a5cb0", "#4b3080"]
plt.rcParams.update({"font.family": ["Helvetica Neue", "Arial", "Liberation Sans", "DejaVu Sans"], "font.size": 11,
                     "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                     "figure.facecolor": "white", "axes.facecolor": "white"})
import logging
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


def canvas(width, height):
    """A blank figure whose units are hundredths of an inch, with the origin at the top left."""
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width * 100); ax.set_ylim(height * 100, 0); ax.axis("off")
    return fig, ax


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name), dpi=220)
    plt.close(fig)
