"""
Tests for the waiting queue, choosing an ambulance and a hospital,
and the route text (pure Python on the small grid city: no SUMO).
"""

from city.grid_city import make_grid_city
from dispatch.dispatcher import CallQueue, choose_hospital, closest_free_ambulance
from dispatch.scenario import clock_to_second
from dispatch.show_routes import route_summary
from search.dijkstra import fastest_route


class FakeEmergency:
    def __init__(self, number, priority, call_time):
        self.number = number
        self.priority = priority
        self.call_time = call_time


class FakeAmbulance:
    def __init__(self, node):
        self.node = node


class FakeHospital:
    def __init__(self, name, node, treats, wait_minutes):
        self.name = name
        self.node = node
        self.treats = treats
        self.wait_minutes = wait_minutes


def test_queue_serves_most_urgent_first_then_earliest():
    queue = CallQueue()
    queue.add(FakeEmergency(1, 3, 10))
    queue.add(FakeEmergency(2, 1, 50))
    queue.add(FakeEmergency(3, 1, 20))
    order = []
    while len(queue) > 0:
        order.append(queue.pop().number)
    assert order == [3, 2, 1]


def test_closest_ambulance_matches_forward_search():
    city = make_grid_city(10, seed=5)
    scene = 55
    ambulances = [FakeAmbulance(0), FakeAmbulance(99), FakeAmbulance(52)]
    best, seconds, path = closest_free_ambulance(city, scene, ambulances)

    # Check against a normal forward search from every ambulance.
    for ambulance in ambulances:
        time, route, work = fastest_route(city, ambulance.node, scene)
        assert time >= seconds - 1e-6
    assert path[0] == best.node and path[-1] == scene


def test_hospital_choice_counts_waiting_time():
    city = make_grid_city(10, seed=5)
    near = FakeHospital("Near but busy", 56, ["cardiac"], 60)
    far = FakeHospital("Further but quiet", 99, ["cardiac"], 0)
    wrong = FakeHospital("No cardiac unit", 54, ["trauma"], 0)
    best, path, options = choose_hospital(city, 55, "cardiac", [near, far, wrong])
    assert best.name == "Further but quiet"
    assert len(options) == 2          # the trauma-only hospital is skipped
    assert path[0] == 55 and path[-1] == 99


def test_route_summary_joins_same_road():
    city = make_grid_city(5)
    km, text = route_summary(city, [0, 1, 2, 3])
    assert abs(km - 1.2) < 1e-6
    assert text == "small road 1.2 km"


def test_clock_to_second():
    assert clock_to_second("8:00:00") == 0
    assert clock_to_second("8:30") == 1800
