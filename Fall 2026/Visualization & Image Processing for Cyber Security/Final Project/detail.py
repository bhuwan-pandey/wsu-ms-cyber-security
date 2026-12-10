from load import *

deg = dict(G.degree())


def info(n, role):
    nb = list(G[n])
    fc = sum(CITY.get(x) in FOREIGN for x in nb)
    print(
        f"{role:10} {n:5} {NAME.get(n):14} deg={deg[n]:3} city={CITY.get(n)}({size(CITY.get(n, ''))}) foreign_contacts={fc}"
    )


def mid_detail(m, hs):
    others = [x for x in G[m] if x not in hs]
    print(
        f"   mid {m} links→ handlers {[h for h in G[m] if h in hs]}, others {[(o, NAME[o], deg[o]) for o in others]}"
    )


print("=== Scenario A")
info(100, "employee")
for h in (194, 261, 563):
    info(h, "handler")
info(4994, "middleman")
mid_detail(4994, (194, 261, 563))
info(4, "leader")
print("=== Scenario B")
info(156, "employee")
for h in (71, 172, 215):
    info(h, "handler")
for m in (4752, 5154, 5429, 5459):
    info(m, "middleman")
    mid_detail(m, (71, 172, 215))
info(5, "leader")
