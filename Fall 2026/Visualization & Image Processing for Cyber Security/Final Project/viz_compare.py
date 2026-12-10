import matplotlib

from cells import A, B
from load import *

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt

deg = dict(G.degree())
COL = {
    "emp": "#2563eb",
    "hand": "#dc2626",
    "mid": "#f59e0b",
    "lead": "#7c3aed",
    "x": "#94a3b8",
}


def roles(c):
    r = {c["emp"]: "emp", c["lead"]: "lead"}
    r.update({h: "hand" for h in c["hand"]})
    r.update({m: "mid" for m in c["mid"]})
    return r


def layout(c):
    p = {c["emp"]: (0, 0), c["lead"]: (0, 3)}
    for i, h in enumerate(c["hand"]):
        p[h] = (i - 1, 1)
    n = len(c["mid"])
    for i, m in enumerate(c["mid"]):
        p[m] = ((i - (n - 1) / 2) * 0.8, 2)
    return p


def panel(ax, c, title, verdict, good):
    R = roles(c)
    P = layout(c)
    core = set(R)
    # middlemen's extra (noncell) contacts, drawn as grey stubs
    for m in c["mid"]:
        extra = [x for x in G[m] if x not in core]
        for k, x in enumerate(extra):
            xy = (P[m][0] - 0.25 + 0.12 * k, 1.55)
            ax.plot(*zip(P[m], xy), c=COL["x"], lw=1, ls=":")
            ax.scatter(*xy, s=25, c=COL["x"], zorder=3)
    for u, v in G.subgraph(core).edges:
        ax.plot(*zip(P[u], P[v]), c="#111827", lw=1.8, zorder=1)
    for n, r in R.items():
        ax.scatter(*P[n], s=600, c=COL[r], edgecolors="white", lw=2, zorder=4)
        ax.annotate(
            f"{NAME[n]}\n{deg[n]} links\n{CITY[n]}",
            P[n],
            xytext=(20, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=7.5,
            zorder=5,
            bbox={"fc": "white", "ec": "none", "alpha": 0.9, "pad": 1.5},
        )
    ax.set_title(title, fontsize=13, weight="bold", pad=10)
    ax.text(
        0.5,
        -0.04,
        verdict,
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=9.5,
        color="#166534" if good else "#991b1b",
        wrap=True,
    )
    ax.set_xlim(-2, 2)
    ax.set_ylim(-0.7, 3.4)
    ax.axis("off")


fig, axs = plt.subplots(1, 2, figsize=(15, 8.5))
panel(
    axs[0],
    A,
    "Scenario A candidate best fit",
    "3 unlinked handlers share ONE middleman (@good, 5 links).\n@good's only other contacts: the leader + 1 more (brief: 'one or two others').\nMiddleman in a midsized city; leader has 256 links, 14 abroad.",
    True,
)
panel(
    axs[1],
    B,
    "Scenario B candidate weaker fit",
    "Each handler has its own low degree contact linked to @jantke (449 links),\nbut every 'middleman' talks to 4 others, not 'one or two',\nand they live in Koul/Prounov (big cities), not smaller nearby towns.",
    False,
)
for r, l in [
    ("emp", "Employee"),
    ("hand", "Handler"),
    ("mid", "Middleman"),
    ("lead", "Fearless Leader"),
    ("x", "Middleman's other contacts"),
]:
    axs[1].scatter([], [], c=COL[r], s=90, label=l)
fig.legend(loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 0.96))
fig.suptitle(
    "Which social structure does the Flitter data match?", fontsize=15, y=0.995
)
fig.tight_layout(rect=(0, 0.06, 1, 0.93))
fig.savefig("Comparison_of_AB.png", dpi=150)

# map for B
XY = {
    "Koul": (398, 386),
    "Prounov": (430, 358),
    "Kouvnic": (372, 128),
    "Kannvic": (291, 280),
    "Solvenz": (434, 227),
    "Ryzkland": (567, 99),
    "Otello": (236, 224),
    "Tulamuk": (569, 287),
    "Solank": (415, 451),
    "Pasko": (340, 521),
    "Transpasko": (277, 491),
    "Sresk": (454, 632),
}
img = mpimg.imread(MAP)
fig, axs = plt.subplots(1, 2, figsize=(16, 7.5))

import collections

for ax, c, t in [
    (
        axs[0],
        A,
        "Scenario A: handlers with employee, middleman in a\nnearby midsized city, leader further away",
    ),
    (
        axs[1],
        B,
        "Scenario B: cell scattered including abroad, middlemen\nin the two biggest cities (contradicts brief)",
    ),
]:
    ax.imshow(img[:700, :800])
    ax.axis("off")
    R = roles(c)
    cnt = collections.Counter()
    P = {}
    for n in R:
        k = cnt[CITY[n]]
        cnt[CITY[n]] += 1
        bx, by = XY[CITY[n]]
        P[n] = (bx + 28 * (k % 3) + 18, by + 28 * (k // 3) - 10)
    for u, v in G.subgraph(R).edges:
        ax.plot(*zip(P[u], P[v]), c="#111827", lw=1.4, alpha=0.8)
    for n, r in R.items():
        ax.scatter(*P[n], s=170, c=COL[r], edgecolors="white", lw=1.5, zorder=3)
    ax.set_title(t, fontsize=11)
for r, l in [
    ("emp", "Employee"),
    ("hand", "Handler"),
    ("mid", "Middleman"),
    ("lead", "Fearless Leader"),
]:
    axs[1].scatter([], [], c=COL[r], s=90, label=l)
fig.legend(loc="lower center", ncol=4, frameon=False)
fig.tight_layout(rect=(0, 0.05, 1, 0.97))
fig.savefig("Geography_of_AB.png", dpi=150)
