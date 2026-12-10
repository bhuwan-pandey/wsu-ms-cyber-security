"""
This script performs a search for specific patterns in the network graph constructed from the Flitter dataset.
It identifies employees with a certain degree range, finds handler trios connected to these employees, and checks for middlemen with low degrees that are linked to the handlers.
The script then categorizes the findings into two scenarios based on the presence of common middlemen and leaders with high degrees.
The results are printed to the console for further analysis.
"""

import itertools

from load import *

print(
    "nodes",
    G.number_of_nodes(),
    "edges",
    G.number_of_edges(),
    "dup/self:",
    len(links) - G.number_of_edges(),
)
deg = dict(G.degree())
print(pd.Series(deg).describe())
emp = [n for n in G if 37 <= deg[n] <= 43]
res = []
for e in emp:
    H = [h for h in G[e] if 30 <= deg[h] <= 40]
    for trio in itertools.combinations(H, 3):
        if any(G.has_edge(x, y) for x, y in itertools.combinations(trio, 2)):
            continue
        # middlemen: low degree (<=5ish), linked to handler
        mids = [[m for m in G[h] if m != e and deg[m] <= 5] for h in trio]
        if not all(mids):
            continue
        res.append((e, trio, mids))
print("candidate (employee,handler-trio) combos:", len(res))

# common middleman for Scenario A: distinct middlemen sharing a leader with deg>100
A = []
for e, trio, mids in res:
    common = set(mids[0]) & set(mids[1]) & set(mids[2])
    for b in common:
        bosses = [f for f in G[b] if f not in trio and deg[f] > 100]
        if bosses:
            A.append((e, trio, b, bosses))
print("Scenario A hits:", len(A))
for x in A[:20]:
    print(x)

# distinct middlemen sharing a leader with deg>100 for Scenario B
B = []
for e, trio, mids in res:
    for combo in itertools.product(*mids):
        if len(set(combo)) < 3:
            continue
        lead = set.intersection(*[{f for f in G[m] if deg[f] > 100} for m in combo])
        if lead:
            B.append((e, trio, combo, lead))
print("Scenario B hits:", len(B))
for x in B[:20]:
    print(x)
