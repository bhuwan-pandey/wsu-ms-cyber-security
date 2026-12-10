import matplotlib

from load import *

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt

deg = dict(G.degree())
EMP, HAND, MID, LEAD = 100, [194, 261, 563], 4994, 4
ROLE = {
    EMP: "Employee",
    MID: "Boris (middleman)",
    LEAD: "Fearless Leader",
    **{h: "Handler" for h in HAND},
}
COL = {
    "Employee": "#2563eb",
    "Handler": "#dc2626",
    "Boris (middleman)": "#f59e0b",
    "Fearless Leader": "#7c3aed",
    "other": "#cbd5e1",
}
# NETWORK
core = [EMP, *HAND, MID, LEAD]
ctx = set()
for n in [EMP, *HAND]:
    ctx |= set(G[n])
ctx |= {1612}
S = G.subgraph(set(core) | ctx)
pos = nx.spring_layout(S, seed=7, k=0.25)
fixed = {
    EMP: (0, 0),
    194: (-1, 1),
    261: (0, 1.1),
    563: (1, 1),
    MID: (0, 2),
    LEAD: (0, 3),
}
pos = nx.spring_layout(S, pos={**pos, **fixed}, fixed=list(fixed), seed=7, k=0.18)
fig, ax = plt.subplots(figsize=(11, 10))
others = [n for n in S if n not in ROLE]
nx.draw_networkx_edges(S, pos, ax=ax, edge_color="#e2e8f0", width=0.4)
ce = [(u, v) for u, v in S.edges if u in ROLE and v in ROLE]
nx.draw_networkx_edges(S, pos, edgelist=ce, ax=ax, edge_color="#111827", width=2.2)
nx.draw_networkx_nodes(
    S, pos, nodelist=others, node_size=12, node_color=COL["other"], ax=ax
)
for n in core:
    nx.draw_networkx_nodes(
        S,
        pos,
        nodelist=[n],
        node_size=520,
        node_color=COL[ROLE[n]],
        edgecolors="white",
        linewidths=2,
        ax=ax,
    )
    ax.annotate(
        f"{NAME[n]}\n{deg[n]} links · {CITY[n]}",
        pos[n],
        xytext=(14, -4),
        textcoords="offset points",
        fontsize=9,
        weight="bold",
    )
for r in ["Employee", "Handler", "Boris (middleman)", "Fearless Leader"]:
    ax.scatter([], [], c=COL[r], s=120, label=r)
ax.scatter([], [], c=COL["other"], s=20, label="Other contacts of employee/handlers")
ax.legend(loc="lower right", frameon=False)
ax.set_title(
    "Flitter: suspected espionage cell (Scenario A)\nHandlers share no links with each other; all three report to one middleman",
    fontsize=13,
)
ax.axis("off")
fig.tight_layout()
fig.savefig("Scenario_A_network.png", dpi=150)
# GEOGRAPHY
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
fig, ax = plt.subplots(figsize=(10, 8))
ax.imshow(img[:700, :800])
ax.axis("off")
off = {
    EMP: (45, 40),
    194: (40, -35),
    261: (110, -5),
    563: (120, 60),
    MID: (0, 0),
    LEAD: (0, 0),
}
P = {n: (XY[CITY[n]][0] + off[n][0], XY[CITY[n]][1] + off[n][1]) for n in core}
for u, v in G.subgraph(core).edges:
    ax.plot(*zip(P[u], P[v]), c="#111827", lw=1.6, alpha=0.8)
for n in core:
    ax.scatter(*P[n], s=260, c=COL[ROLE[n]], edgecolors="white", lw=2, zorder=3)
    ax.annotate(
        f"{ROLE[n].split(' (')[0]}\n{NAME[n]}",
        P[n],
        xytext=(10, 8),
        textcoords="offset points",
        fontsize=8,
        weight="bold",
        bbox={"fc": "white", "ec": "none", "alpha": 0.8, "pad": 1},
    )
# leader's foreign reach
for f in [x for x in G[LEAD] if CITY.get(x) in FOREIGN]:
    ax.plot(
        *zip(P[LEAD], XY[CITY[f]]), c=COL["Fearless Leader"], lw=0.6, ls="--", alpha=0.5
    )
ax.set_title(
    "Geography: cell in Prounov, middleman in Kannvic, leader in Kouvnic\n(dashed = Fearless Leader's links to the 3 foreign cities)",
    fontsize=11,
)
fig.tight_layout()
fig.savefig("Scenario_A_geography.png", dpi=150)
