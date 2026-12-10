"""Unit tests for EcoCampus graph, routing and prediction algorithms."""
from datetime import datetime, timedelta
import pytest

from algorithms.graph import build_adjacency, dijkstra
from algorithms.routing import plan_route
from algorithms.prediction import predict_fill
from campus_config import BLOCKS, CAMPUS_BLOCKS, CAMPUS_CENTER, DEPOT
from seed import ROAD_LINKS, _bin_specs, haversine_distance_m


class Block:
    def __init__(self, id, name):
        self.id = id
        self.name = name


class Edge:
    def __init__(self, start, end, distance):
        self.from_block_id = start
        self.to_block_id = end
        self.distance_m = distance


class Bin:
    def __init__(self, ident, block_id, fill_level=80):
        self.id = ident
        self.block_id = block_id
        self.fill_level = fill_level
        self.code = f"B-{ident}"
        self.waste_type = "DRY"


class Reading:
    def __init__(self, timestamp, fill_level):
        self.timestamp = timestamp
        self.fill_level = fill_level


def test_dijkstra_shortest_path_and_distance():
    """Dijkstra finds the lowest-cost connected route."""
    edges = [Edge(1, 2, 100), Edge(2, 3, 100), Edge(1, 3, 250)]
    graph = build_adjacency(edges)
    distance, path = dijkstra(graph, 1, 3)
    assert distance == 200
    assert path == [1, 2, 3]


def test_dijkstra_disconnected_graph():
    """Disconnected nodes return infinity and an empty path."""
    graph = build_adjacency([Edge(1, 2, 50)])
    distance, path = dijkstra(graph, 1, 9)
    assert distance == float("inf")
    assert path == []


def test_route_planner_no_urgent_bins():
    """A route with no urgent bins is an empty route."""
    graph = build_adjacency([Edge(1, 2, 100)])
    route = plan_route(graph, [Block(1, "Depot"), Block(2, "Library")], [])
    assert route["stops"] == []
    assert route["total_distance_m"] == 0


def test_route_planner_orders_urgent_stops():
    """The route planner produces ordered urgent stops and distance data."""
    edges = [Edge(1, 2, 100), Edge(2, 3, 100), Edge(1, 3, 180)]
    graph = build_adjacency(edges)
    bins = [Bin(1, 2, 90), Bin(2, 3, 75)]
    route = plan_route(graph, [Block(1, "Depot"), Block(2, "Library"), Block(3, "Canteen")],
                       bins, depot_id=1)
    assert [stop["block_id"] for stop in route["stops"]] == [2, 3]
    assert route["total_distance_m"] == 200
    assert route["estimated_time_min"] > 0


def test_prediction_linear_regression():
    """Manual linear regression predicts fill rate and time to full."""
    now = datetime.now()
    readings = [Reading(now - timedelta(hours=4), 20),
                Reading(now - timedelta(hours=2), 40),
                Reading(now, 60)]
    prediction = predict_fill(readings)
    assert prediction["fill_rate"] == 10.0
    assert prediction["hours_to_full"] == 4.0


def test_prediction_empty_history():
    """Empty history returns a safe prediction."""
    assert predict_fill([]) == {"fill_rate": 0, "hours_to_full": None}


def test_reva_campus_coordinates_and_hostel_food_locations():
    """Configured REVA blocks stay near campus and food bins sit beside BH4."""
    assert len(CAMPUS_BLOCKS) == 17
    by_code = {block["code"]: block for block in BLOCKS}
    for block in BLOCKS:
        distance = haversine_distance_m(
            CAMPUS_CENTER[0], CAMPUS_CENTER[1],
            block["latitude"], block["longitude"])
        assert distance < 420
    bh4 = by_code["BH4"]
    for code in ("FC", "MESS"):
        block = by_code[code]
        assert haversine_distance_m(bh4["latitude"], bh4["longitude"],
                                    block["latitude"], block["longitude"]) < 100
    assert DEPOT["code"] == "DEPOT"


def test_reva_inventory_codes_and_waste_types():
    """Seed specifications use 56 correctly coded bins and only three e-waste bins."""
    specs = _bin_specs()
    assert len(specs) == 56
    assert {spec[2] for spec in specs if spec[0] == "FC"} == {
        "FC-W1", "FC-W2", "FC-D1", "FC-R1"
    }
    assert {spec[2] for spec in specs if spec[0] == "MESS"} == {
        "MESS-W1", "MESS-W2", "MESS-D1", "MESS-R1"
    }
    e_waste_codes = {spec[2] for spec in specs if spec[1] == "E_WASTE"}
    assert e_waste_codes == {"ADM-E1", "LIB-E1", "SCI-E1"}


def test_reva_road_graph_connects_every_configured_node():
    """Configured Haversine road edges connect all 17 blocks and the depot."""
    ids = {block["code"]: index for index, block in enumerate(BLOCKS, start=1)}
    by_code = {block["code"]: block for block in BLOCKS}
    edges = []
    for start_code, end_code in ROAD_LINKS:
        start, end = by_code[start_code], by_code[end_code]
        distance = haversine_distance_m(start["latitude"], start["longitude"],
                                        end["latitude"], end["longitude"])
        assert distance > 0
        edges.append(Edge(ids[start_code], ids[end_code], distance))
    graph = build_adjacency(edges)
    distances, _ = dijkstra(graph, ids[DEPOT["code"]])
    assert set(distances) == set(ids.values())
