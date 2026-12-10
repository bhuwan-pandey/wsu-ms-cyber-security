"""
This file generates assets (cells.json, flovania.jpg) for the Flitter Explorer web interface.
It uses the data from cells.py and load.py to create a JSON representation of the network graph
for both scenarios A and B, which can be used by the web interface to visualize the relationships
between employees, handlers, middlemen, and leaders. The generated files are placed in the
explorer/ directory, which is expected to be in the same directory as this script.
The script also copies the flovania.jpg image to the explorer/ directory for use in the web interface.
"""

import json
import os
import shutil

from cells import A, B
from load import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "explorer")
os.makedirs(OUT, exist_ok=True)
COUNTRY = {"Otello": "Posana", "Transpasko": "Transak", "Tulamuk": "Trium"}


def build(c):
    R = {c["emp"]: "Employee", c["lead"]: "Fearless Leader"}
    R.update({h: "Handler" for h in c["hand"]})
    R.update({m: "Middleman" for m in c["mid"]})
    ctx = set()
    for n in [c["emp"], *c["hand"], *c["mid"]]:
        ctx |= set(G[n])
    ctx |= {f for f in G[c["lead"]] if CITY.get(f) in COUNTRY}
    ns = set(R) | ctx
    nodes = [
        {
            "id": int(n),
            "name": NAME[n],
            "city": CITY[n],
            "country": COUNTRY.get(CITY[n], "Flovania"),
            "links": G.degree(n),
            "role": R.get(n, "Contact"),
        }
        for n in sorted(ns)
    ]
    edges = [[int(u), int(v)] for u, v in G.subgraph(ns).edges]
    return {"nodes": nodes, "edges": edges}


json.dump(
    {"A": build(A), "B": build(B)},
    open(os.path.join(OUT, "cells.json"), "w"),
    separators=(",", ":"),
)
shutil.copy(MAP, os.path.join(OUT, "flovania.jpg"))
d = json.load(open(os.path.join(OUT, "cells.json")))
print({k: (len(v["nodes"]), len(v["edges"])) for k, v in d.items()})
