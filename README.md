# Smart Green Corridor

A terminal program that plays out emergencies in Noida during rush hour.
For each call it sends the closest free ambulance, turns traffic lights green
just before the ambulance reaches them, picks the best hospital, and shows the
roads taken (in the terminal, and as a map picture).

What's new: an ML model predicts a *range* for when the ambulance will reach
each light ("between 42 and 58 s, 90% sure"), and each green window is sized
from that range. Sure → short green. Unsure → longer green.

See [PLAN.md](PLAN.md) for the idea and scope.

## Setup (once)

```bash
pip install -r requirements.txt
python setup_model.py      # about 25 minutes: map, traffic data, model, calibration
```

The trained model for Noida is already in `data/models/noida/`, so you can
skip `setup_model.py` unless you change the map or traffic settings.

## Run

```bash
python main.py             # plays out data/scenario.json (about 5 minutes)
python -m pytest -q        # tests
```

Edit `data/scenario.json` to change the ambulance stations, hospitals or the
emergency calls. A full example run is in `report/sample_output.txt`.

```
8:30:00  CALL 1   cardiac at Sector 18 market (priority P1)
8:30:00  DISPATCH AMB-2 from Station Sector 15 to call 1 (about 4.1 min away)
            route: Lieutenant Vijyant Thapar Marg 1.7 km -> small road 0.4 km (2.3 km)
8:33:51  YELLOW   light on Vishwakarma Road -> green for AMB-4 8:33:53 to 8:34:12
8:35:12  AT SCENE AMB-2 reached call 1, 5.2 min after the call
8:38:12  HOSPITAL choice for call 1 (cardiac):
            Kailash Hospital, Sector 27    drive 2.3 min + wait 6.0 min = 8.3 min
            Metro Hospital, Sector 12      drive 8.0 min + wait 5.0 min = 13.0 min
            -> Kailash Hospital, Sector 27
...
Summary
  #   kind     place                 called  waited   at scene  hospital                     stops at red
  1   cardiac  Sector 18 market      8:30    0.0 min  5.2 min   Kailash Hospital, Sector 27  0
  ...
Map of every route saved to output/scenario_map.png
```

## Files

| File | What it does |
|---|---|
| `main.py` | the terminal demo: plays out the scenario |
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
| `simulation/scenario_run.py` | plays out the emergencies in SUMO (ambulance lifecycle) |
| `ml/features.py` | what the model sees for one road |
| `ml/make_dataset.py` | records training rows |
| `ml/train_eta.py` | trains three LightGBM quantile models |
| `ml/predict_eta.py` | arrival range for every road on a route |
| `ml/route_guesses.py`, `ml/calibrate.py` | calibration of route ranges |
| `signals/green_corridor.py` | when each light should be green, and switching it (yellow → green → normal) |
| `dispatch/scenario.py` | loads `data/scenario.json` (stations, hospitals, calls) |
| `dispatch/dispatcher.py` | waiting queue, closest free ambulance, hospital choice |
| `dispatch/show_routes.py` | route text for the terminal, and the map picture |
| `report/` | the presentation and the script that builds it |
| `tests/` | tests, including the hand-traced 3×3 example from the first report |

## Code style

Plain loops, small functions, clear names, and a comment on every function.
Libraries only for the map download, simulator, ML training and charts.
All the algorithms are written by us.
