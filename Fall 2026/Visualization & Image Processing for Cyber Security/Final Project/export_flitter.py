from cells import A
from load import *

COUNTRY = {"Otello": "Posana", "Transpasko": "Transak", "Tulamuk": "Trium"}
rows = [
    (A["emp"], "Employee"),
    *[(h, "Handler") for h in A["hand"]],
    (A["mid"][0], "Middleman (Boris)"),
    (1612, "Middleman's other contact"),
    (A["lead"], "Fearless Leader"),
]
rows += [
    (f, "Leader's international contact")
    for f in sorted(G[A["lead"]])
    if CITY.get(f) in COUNTRY
]
with open("Flitter.txt", "w") as fh:
    fh.write("ID\tFlitterName\tRole\tCity\tCountry\tLinks\n")
    fh.writelines(
        f"{i}\t{NAME[i]}\t{r}\t{CITY[i]}\t{COUNTRY.get(CITY[i], 'Flovania')}\t{G.degree(i)}\n"
        for i, r in rows
    )
print(len(rows), "rows")
