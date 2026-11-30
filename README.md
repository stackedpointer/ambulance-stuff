# Smart Green Corridor

A terminal program that sends an ambulance across Noida in rush-hour
traffic and turns traffic lights green just before it arrives.

What's new: an ML model predicts a *range* for when the ambulance will reach
each light ("between 42 and 58 s, 90% sure"), and each green window is sized
from that range. Sure → short green. Unsure → longer green.

See [PLAN.md](PLAN.md) for the idea, scope and folder layout.

## Setup (once)

```bash
pip install -r requirements.txt
python setup_model.py      # about 25 minutes: map, traffic data, model, calibration
```

The trained model for Noida is already in `data/models/noida/`, so you can
skip `setup_model.py` unless you change the map or traffic settings.

## Run

```bash
python main.py             # the demo (about 7 minutes)
python -m pytest -q        # tests
```

`main.py` sends the same ambulance three ways at once (ours, fixed timing,
no help), prints a live log for ours, then a comparison table:

```
8:30:00  SENT    AMB-1: A* route with ... road pieces and ... traffic lights
8:31:12  YELLOW  light on Sector 18 Road -> green for AMB-1 8:31:15 to 8:31:40
8:31:33  normal  light on Sector 18 Road (held 21 s)
...
Same ambulance, same traffic:
                    trip time   waiting at red lights   lights held
  ours (90% range)     ...
  fixed timing         ...
  no help              ...
```

## Files

| File | What it does |
|---|---|
| `main.py` | the terminal demo |
| `setup_model.py` | one-time setup: map → traffic data → model → calibration |
| `config.py` | every tunable number |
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
| `simulation/corridor_run.py` | ambulance + green corridor in SUMO |
| `ml/features.py` | what the model sees for one road |
| `ml/make_dataset.py` | records training rows |
| `ml/train_eta.py` | trains three LightGBM quantile models |
| `ml/predict_eta.py` | range for every road on a route |
| `ml/route_guesses.py`, `ml/calibrate.py` | calibration of route ranges |
| `signals/windows.py` | when each light should be green (none / fixed / ours) |
| `signals/green_corridor.py` | switches the lights: yellow → held green → release |
| `report/` | the presentation and the script that builds it |
| `tests/` | tests, including the hand-traced 3×3 example from the first report |

## Code style

Plain loops, small functions, clear names, and a comment on every function.
Libraries only for the map download, simulator, ML training and charts.
All the algorithms are written by us.
