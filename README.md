# Smart Green Corridor

A terminal-based emergency response system. It finds the fastest road for an
ambulance and turns traffic signals green just before it arrives. Its main
new idea: an ML model predicts a *range* for each arrival time ("42–58 s,
90% sure"), and each green window is sized from that range.

See [PLAN.md](PLAN.md) for the novelty, scope and folder layout.

## Status

| Week | What | State |
|---|---|---|
| 1 | Map → graph, Dijkstra, A*, KD-tree, tests, E3 | done (real Noida map still to download) |
| 2 | Traffic simulator (SUMO), arrival-time ML model | done on grid city |
| 3 | Ambulance-style times, calibration, green corridor, terminal demo, E1 | done on grid city |
| 4 | Many emergencies: queue, dispatch, hospital choice, survival-aware clashes | next |
| 5–6 | Several seeds, real map, report | planned |

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python main.py                 # demo: one ambulance with our green corridor, live log
python main.py fixed           # same trip, fixed margins
python main.py none            # same trip, no help
python -m pytest -q            # all tests
```

To rebuild everything from scratch (each step a few minutes):

```bash
python -m city.load_map                 # download the Noida map (falls back to a grid city)
python -m ml.make_dataset               # run SUMO 3 times, record how long every road took
python -m ml.train_eta                  # train low / middle / high models, test on a new run
python -m ml.calibrate                  # calibrate whole-route ranges on another run
python -m experiments.eta_range_check   # check the calibrated ranges on yet another run
python -m experiments.e1_corridor       # main experiment: none vs fixed vs ours
python -m experiments.e3_search_speed   # Dijkstra vs A*
```

## Files

| File | What it does |
|---|---|
| `config.py` | every tunable number |
| `main.py` | terminal demo |
| `city/road_graph.py` | `Intersection`, `Road`, `RoadGraph` (forward + reverse adjacency lists) |
| `city/load_map.py` | downloads OpenStreetMap data and converts it to our graph |
| `city/nearest_node.py` | KD-tree: GPS point → nearest intersection |
| `city/grid_city.py` | made-up grid city (tests, and backup map) |
| `search/dijkstra.py`, `search/astar.py` | shortest paths |
| `simulation/sumo_network.py` | our graph → SUMO network with traffic lights |
| `simulation/make_traffic.py` | everyday car trips, quiet → rush hour → easing |
| `simulation/sumo_runner.py` | start SUMO; gives lights realistic random offsets |
| `simulation/road_watcher.py` | snapshot of every road every 30 s |
| `simulation/car_watcher.py` | reports each road a car finishes |
| `simulation/corridor_run.py` | ambulances + green corridor in SUMO |
| `ml/features.py` | what the model sees for one road |
| `ml/make_dataset.py` | records training rows |
| `ml/train_eta.py` | trains three LightGBM quantile models |
| `ml/predict_eta.py` | range for a road, and for a whole route |
| `ml/route_guesses.py` | collects route predictions vs real times |
| `ml/calibrate.py` | conformal calibration of route ranges |
| `signals/windows.py` | when each light should be green (none / fixed / ours) |
| `signals/green_corridor.py` | switches the lights: yellow → held green → release |
| `experiments/` | E1 corridor, E3 search speed, range check; `results/` |
| `tests/` | tests, including the hand-traced 3×3 example from the first report |

## Code style

Plain loops, small functions, clear names, and a comment on every function.
Libraries only for the map download, simulator, ML training and charts.
All the algorithms are written by us.
