# Smart Green Corridor — Project Plan (v2)

## The one-line idea

When an ambulance is on its way, the system picks the best ambulance, the best
hospital and the fastest road, then turns traffic signals green just before it
arrives. **What's new:** an ML model predicts not just *when* the ambulance
will reach each signal but *how sure* it is ("between 42 and 58 seconds"). Each
green window is sized from that range, so the ambulance rarely hits a red and
cross traffic doesn't wait longer than it needs to.

## Novelty (what we claim)

1. **Uncertainty-aware green windows (headline).** Fixed systems use the same
   "turn green 10 s early" rule everywhere. We size every window from a
   predicted ETA range and tighten it as the ambulance gets closer. We show a
   trade-off curve: chance of hitting a red vs. seconds of civilian delay.
2. **Survival-aware priority.** Instead of fixed P1/P2/P3, delay is converted
   into "expected survival lost" using published survival-vs-time curves. When
   two emergencies need the same junction, the order that loses less goes first.
3. **Time to treatment, not time to hospital.** Hospital = travel time + how
   busy it is + whether it can treat this case (cardiac, trauma, general).

Honest framing: research papers exist on probabilistic ETA for signal
preemption. Our claim is the combination, on a real Indian city map, with the
trade-off measured in a real traffic simulator.

## Assumptions (change these if wrong)

- Real map: Noida / Delhi NCR from OpenStreetMap
- Free tools only (no paid APIs)
- Web map dashboard for the demo
- About 6 weeks
- Same ADSSA rubric, so the DSA parts stay visible

## Coding rules (easy to explain)

- Plain `for` and `while` loops. No clever one-liners, no list comprehensions
  doing three things at once, no decorators or metaclasses.
- Small functions (aim for under ~30 lines) that each do one job.
- Clear names: `travel_time`, `best_hospital`, not `tt`, `bh`.
- A comment above every function saying what it does in plain English.
- All numbers that can be tuned live in `config.py`.
- Every algorithm we write ourselves has a small test next to it.
- Libraries are used only where writing it ourselves adds nothing (map
  download, traffic simulator, the ML model training, web server).

## Folder structure

```
ambulance-stuff/
├── README.md              how to install and run everything
├── PLAN.md                this file
├── requirements.txt       Python libraries we use
├── config.py              every tunable number in one place
├── main.py                runs one full emergency scenario end to end
│
├── data/
│   ├── map/               downloaded OpenStreetMap road map (cached)
│   ├── sumo/              road network + traffic files for the simulator
│   ├── training/          CSV of recorded trips used to train the ML model
│   └── hospitals.json     hospitals: location, beds, what they can treat
│
├── city/                  the road map as a graph
│   ├── load_map.py        download map with OSMnx, turn it into our graph
│   ├── road_graph.py      RoadGraph class: adjacency list, forward + reverse
│   └── nearest_node.py    KD-tree: GPS point -> nearest intersection
│
├── search/                shortest paths (written by us, plain loops)
│   ├── dijkstra.py        Dijkstra with a min-heap
│   ├── astar.py           A* with a straight-line heuristic
│   └── landmarks.py       ALT: A* sped up with precomputed landmark distances
│
├── dispatch/              who goes where
│   ├── request_queue.py   waiting emergencies, ordered with a heap
│   ├── assign.py          match ambulances to emergencies (Hungarian method,
│   │                      plus our own brute-force checker for small cases)
│   └── hospital_choice.py pick hospital by time to treatment
│
├── ml/                    the "how sure are we" part
│   ├── make_dataset.py    run the simulator, record how long roads really take
│   ├── train_eta.py       train LightGBM to predict low / middle / high time
│   └── predict_eta.py     give ETA range for each signal on a route
│
├── signals/               turning lights green
│   ├── signal.py          one traffic signal and its normal cycle
│   ├── windows.py         ETA range -> green window at each signal
│   ├── survival.py        survival-vs-delay curves per emergency type
│   └── scheduler.py       resolve clashes at junctions (sorted list +
│                          binary search; greedy, survival-aware order)
│
├── simulation/
│   └── run_sumo.py        main loop: move vehicles in SUMO, re-predict every
│                          few seconds, update green windows, set the lights
│
├── experiments/           every number in the report comes from here
│   ├── e1_trip_time.py        no help vs. fixed windows vs. our windows
│   ├── e2_civilian_cost.py    extra waiting for everyone else (measured)
│   ├── e3_search_speed.py     Dijkstra vs. A* vs. ALT on the real map
│   ├── e4_many_emergencies.py 2, 4, 6 emergencies at once
│   ├── e5_confidence_curve.py THE headline graph: red-light risk vs. delay
│   ├── e6_greedy_vs_best.py   our scheduler vs. brute-force best order
│   ├── eta_range_check.py     live check of whole-route arrival ranges
│   └── results/               saved tables and charts
│
├── dashboard/             the live demo
│   ├── server.py          FastAPI: sends live state to the browser
│   └── static/
│       ├── index.html
│       ├── map.js         Leaflet map drawing
│       └── style.css
│
├── tests/                 one test file per module we wrote
└── report/                the new project report
```

## What the demo looks like

One web page, map of Noida in the middle:

- **Red pin** where the emergency is. **Ambulance icons** moving on the roads.
- **Blue line** for the route, **white line** for the hospital leg.
- **Signal dots** on the route: grey (normal), yellow (getting ready), green
  (held for the ambulance). Hover a dot to see "arrives in 42–58 s".
- **Left panel:** list of active emergencies with type, priority score and
  expected survival, plus which hospital was picked and why.
- **Bottom bar:** live counters — ambulance time saved, civilian seconds lost.
- **Confidence slider** (80% / 90% / 95% / 99%): drag it and watch windows
  get wider or narrower and the counters change.
- **Button:** "Add emergency" — click the map to drop a new one.

## How one emergency flows (simple words)

1. A call comes in: location + type (cardiac / trauma / fire / other).
2. It's snapped to the nearest intersection (KD-tree) and put in the waiting
   queue (heap), most urgent first.
3. Free ambulances are matched to waiting emergencies (Hungarian method).
4. The route is found with A* (or ALT for speed).
5. The ML model gives an ETA range for every signal on the route.
6. Each range becomes a green window at that signal.
7. If two vehicles want the same junction, the scheduler orders them by
   survival lost, keeping a 3 s yellow and a minimum green for cross traffic.
8. Every few seconds: the ambulance's real position comes from SUMO, ETAs
   are re-predicted, ranges shrink, windows are tightened.
9. After the scene, the hospital leg is planned the same way using the
   best "time to treatment" hospital.
10. When the vehicle passes, the signal returns to normal, giving the waiting
    direction its turn first.

## DSA used (and where)

| Topic | Where |
|---|---|
| Graph (adjacency list) | `city/road_graph.py` |
| Dijkstra + min-heap | `search/dijkstra.py` |
| A* + admissible heuristic | `search/astar.py` |
| ALT landmarks (triangle inequality) | `search/landmarks.py` |
| KD-tree | `city/nearest_node.py` |
| Priority queue | `dispatch/request_queue.py` |
| Assignment problem (Hungarian + brute force check) | `dispatch/assign.py` |
| Sorted list + binary search (intervals) | `signals/scheduler.py` |
| Greedy scheduling | `signals/scheduler.py` |
| Hash maps | everywhere (id lookups, distances) |
| Complexity analysis | report |

## ML used (and where)

| Model | Job | Where |
|---|---|---|
| LightGBM quantile regression (3 models: low / mid / high) | travel time range per road segment | `ml/` |

Inputs: road type, length, speed limit, time of day, current speed from SUMO,
number of cars on it. Output: 10th, 50th, 90th percentile time.

## Tools

Python, OSMnx, SUMO + TraCI, LightGBM, pandas, scikit-learn (KD-tree helper
only if needed), scipy (Hungarian), FastAPI, Leaflet, matplotlib, pytest.

## Six-week plan

| Week | Done when |
|---|---|
| 1 | Real map loads into our graph; Dijkstra + A* work and agree; KD-tree snapping works |
| 2 | SUMO runs on the same map with traffic; dataset recorded; ETA model trained |
| 3 | Calibrate route ranges (found in week 2: raw ranges drift far ahead); green windows from ETA ranges; single ambulance runs through SUMO with live updates |
| 4 | Many emergencies: queue, assignment, hospital choice, survival-aware scheduler |
| 5 | Experiments E1–E6 run over several seeds; charts saved |
| 6 | Dashboard, ALT landmarks, report, presentation |
