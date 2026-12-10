# This script reads the data files (Flitter Names.txt, Links_Table.txt, People-Cities.txt) and constructs a graph representation of the network using NetworkX.

import networkx as nx
import pandas as pd

D = "./"  # currently set to the current directory, which is where the dataset is expected to be located.
MAP = D + "Flovania.jpg"
names = pd.read_csv(
    D + "Flitter Names.txt", sep="\t", header=None, names=["id", "name"]
).assign(name=lambda d: d.name.str.strip())
links = pd.read_csv(
    D + "Links_Table.txt", sep="\t", skiprows=2, header=None, names=["a", "b"]
)
cities = pd.read_csv(
    D + "People-Cities.txt",
    sep="\t",
    skiprows=2,
    header=None,
    usecols=[0, 1],
    names=["id", "city"],
).assign(city=lambda d: d.city.str.strip())
G = nx.Graph()
G.add_edges_from(links.values.tolist())
NAME = dict(zip(names.id, names.name))
CITY = dict(zip(cities.id, cities.city))
FOREIGN = {"Otello", "Transpasko", "Tulamuk"}
SIZE = {
    "Koul": "L1m",
    "Prounov": "L500k",
    "Kouvnic": "mid",
    "Kannvic": "mid",
    "Solvenz": "mid",
}
size = lambda c: SIZE.get(c, "small")
