# Smart Green Corridor

An emergency response system for a real Indian city (Noida). It picks the
best ambulance and hospital, finds the fastest road, and turns traffic
signals green just before the ambulance arrives. Its main new idea is that
an ML model predicts a *range* for each arrival time, and each green window
is sized from that range.

See [PLAN.md](PLAN.md) for the full plan, the novelty, and the folder layout.

## Status

| Week | What | State |
|---|---|---|
| 1 | Real map → graph, Dijkstra, A*, KD-tree, tests, experiment E3 | done |
| 2 | Traffic simulator (SUMO) + arrival-time ML model | next |
| 3–6 | Green windows, many emergencies, experiments, dashboard | planned |

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python -m city.load_map              # download the Noida map once (saved to data/map/)
python main.py                       # one route from an incident to a hospital
python -m experiments.e3_search_speed   # Dijkstra vs A* on 200 random pairs
python -m pytest -q                  # all tests
```

If the map can't be downloaded, `main.py` falls back to a made-up 20×20 grid
city so you can still see it run.

## What's in each folder (so far)

| File | What it does |
|---|---|
| `config.py` | every tunable number |
| `main.py` | runs one route end to end |
| `city/road_graph.py` | `Intersection`, `Road`, `RoadGraph` (forward + reverse adjacency lists) |
| `city/load_map.py` | downloads OpenStreetMap data with OSMnx and converts it to our graph |
| `city/nearest_node.py` | KD-tree that snaps a GPS point to the nearest intersection |
| `city/grid_city.py` | a small made-up grid city for tests |
| `city/geo.py` | distance helpers |
| `search/dijkstra.py` | Dijkstra with a min-heap (forward or backwards) |
| `search/astar.py` | A* with a straight-line-distance heuristic |
| `experiments/e3_search_speed.py` | compares Dijkstra and A* |
| `tests/` | tests, including the hand-traced 3×3 example from the first report |

## Code style

Plain loops, small functions, clear names, and a comment on every function.
We use libraries only for downloading the map, charts, and (later) the
simulator, ML training and web server. All the algorithms are written by us.
