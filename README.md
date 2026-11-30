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
| 1 | Real map → graph, Dijkstra, A*, KD-tree, tests, experiment E3 | done (real Noida map still to download) |
| 2 | Traffic simulator (SUMO) + arrival-time ML model + live range check | done on grid city |
| 3 | Calibrate route ranges, green windows, one ambulance in SUMO | next |
| 4–6 | Many emergencies, experiments, dashboard | planned |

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

# Week 2 (each step takes a few minutes)
python -m ml.make_dataset               # run SUMO 3 times, record how long every road took
python -m ml.train_eta                  # train low / middle / high models, test on a new run
python -m experiments.eta_range_check   # check whole-route ranges live in SUMO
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
| `simulation/sumo_network.py` | turns our graph into a SUMO network (adds traffic lights) |
| `simulation/make_traffic.py` | everyday car trips, quiet → rush hour → easing |
| `simulation/road_watcher.py` | snapshots of every road every 30 s |
| `simulation/sumo_runner.py` | start / stop SUMO |
| `ml/features.py` | what the model sees for one road |
| `ml/make_dataset.py` | records training rows from SUMO |
| `ml/train_eta.py` | trains the three LightGBM quantile models |
| `ml/predict_eta.py` | range for one road, and for a whole route |
| `experiments/eta_range_check.py` | live check: do route ranges hold up? |
| `tests/` | tests, including the hand-traced 3×3 example from the first report |

## Week 2 results (grid city, until the Noida map downloads)

Per road, tested on a simulator run the model never saw
(`experiments/results/eta_model_grid20.txt`):

- Typical error: **20.8 s** with empty-road time (what v1 used), **6.4 s** with our model.
- The 10–90% range contained the real time **79.8%** of the time (aim: 80%).

Whole routes, checked live (`experiments/results/eta_range_check_grid20.txt`):

- Up to 2 minutes ahead, the ranges are about right (75–82%).
- Further ahead, simply adding road ranges is too wide (94%), and the
  square-root rule is too narrow (39%). Real trips also run slower than
  the middle guess far ahead (+56 s at 8+ min), because rush-hour traffic
  builds after the snapshot is taken.
- Fix planned for week 3: a calibration step that measures these errors
  on a separate run and stretches/shifts the ranges to match.

## Code style

Plain loops, small functions, clear names, and a comment on every function.
We use libraries only for downloading the map, charts, and (later) the
simulator, ML training and web server. All the algorithms are written by us.
