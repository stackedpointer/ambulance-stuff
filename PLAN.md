# Smart Green Corridor — Project Plan (v2, slimmed)

## The one-line idea

When an ambulance is on its way, the system picks the ambulance and the
hospital, finds the fastest road, then turns traffic signals green just before
it arrives. **What's new:** an ML model predicts not just *when* the ambulance
will reach each signal but *how sure* it is ("between 42 and 58 seconds"). Each
green window is sized from that range, so the ambulance rarely hits a red and
cross traffic doesn't wait longer than it needs to.

## Novelty (what we claim)

1. **Uncertainty-aware green windows (headline).** Fixed systems use the same
   "turn green 10 s early" rule everywhere. We size every window from a
   calibrated arrival range and re-plan every 5 s as the ambulance gets closer.
   We show a trade-off curve: ambulance waiting at reds vs. delay to others.
2. **Survival-aware priority.** When two emergencies need the same junction,
   the one that loses more expected survival by waiting goes first.
3. **Time to treatment, not time to hospital.** Hospital = travel time + how
   busy it is + whether it can treat this case.

Supporting findings along the way (week 2–3):
- An ambulance with greens doesn't wait at reds, so the model learns
  "ambulance-style" times (red-light waits removed).
- Per-road ranges don't add up into honest route ranges; we measured this
  and fixed it with conformal calibration.

Honest framing: research papers exist on probabilistic ETA for signal
preemption. Our claim is the combination, with the trade-off measured in a
real traffic simulator.

## Scope decisions

- **Terminal only.** No dashboard and no experiment scripts. `main.py` plays out
  a fixed emergency scenario, prints a live log and a summary, and saves a map
  picture of the routes.
- **Dropped:** dashboard, experiments folder, ALT landmarks, Hungarian method.
- Dispatch uses backwards Dijkstra (already written).
- Map: Noida from OpenStreetMap when it can be downloaded; a 20×20 grid city
  until then.
- Free tools only. Same ADSSA rubric, so the DSA parts stay visible.
- Target size: about 3,500 lines including tests and comments.

## Coding rules (easy to explain)

- Plain `for` and `while` loops. No clever one-liners.
- Small functions that each do one job, with a comment saying what it does.
- Clear names. All tunable numbers in `config.py`.
- Every algorithm we write has a small test.
- Libraries only for: map download, traffic simulator, ML training, charts.

## Folder structure

```
ambulance-stuff/
├── README.md, PLAN.md, requirements.txt
├── config.py              every tunable number
├── main.py                terminal demo: plays out data/scenario.json
├── setup_model.py         one-time setup: map, traffic data, model, calibration
│
├── data/
│   ├── map/               downloaded OpenStreetMap map
│   ├── models/            trained ETA models + calibration table
│   ├── sumo/              simulator files (regenerated, not in git)
│   └── training/          recorded road times (regenerated, not in git)
│
├── city/                  road_graph, load_map, nearest_node (KD-tree), grid_city, geo
├── search/                dijkstra, astar
├── simulation/            sumo_network, make_traffic, sumo_runner,
│                          road_watcher, car_watcher, corridor_run
├── ml/                    features, make_dataset, train_eta, predict_eta,
│                          route_guesses, calibrate
├── signals/               green_corridor (when + switching lights, priority at clashes)
├── dispatch/              scenario (stations, hospitals, calls), dispatcher (queue,
│                          closest ambulance, hospital choice), show_routes (text + map)
├── report/                presentation + build script
└── tests/
```

## DSA used (and where)

| Topic | Where |
|---|---|
| Graph (forward + reverse adjacency lists) | `city/road_graph.py` |
| Dijkstra + min-heap (forward and backwards) | `search/dijkstra.py` |
| A* + admissible heuristic | `search/astar.py` |
| KD-tree | `city/nearest_node.py` |
| Hash maps / sets | everywhere |
| Sorting + percentiles | `ml/calibrate.py` |
| Priority queue (heap) | `dispatch/dispatcher.py` (waiting calls) |
| Backwards Dijkstra (closest ambulance in one search) | `dispatch/dispatcher.py` |
| Complexity analysis | report |

## ML used

| Model | Job |
|---|---|
| LightGBM quantile regression (low / mid / high) | ambulance-style time range per road |
| Conformal calibration | turns road ranges into honest route ranges at any confidence |

## Plan

| Week | Done when |
|---|---|
| 1 | Graph, Dijkstra, A*, KD-tree, tests — done |
| 2 | SUMO traffic, dataset, ETA model, live range check — done |
| 3 | Ambulance-style target, calibration, green windows, Noida map, terminal demo — done |
| 4 | Many emergencies: waiting queue, dispatch, hospital choice, priority at shared lights — done |
| 5–6 | Report and presentation |
