"""Collection route planning algorithms."""
from algorithms.graph import dijkstra


def shortest_between(graph, start, goal):
    """Return shortest distance and path for a start/goal pair."""
    return dijkstra(graph, start, goal)


def plan_route(graph, blocks, urgent_bins, depot_id=1, threshold=70):
    """Plan an efficient route to urgent blocks.

    Uses nearest-neighbour plus 2-opt. Time complexity: O(k^3 + kVlogV),
    where k is the number of urgent blocks. The repeated Dijkstra calls are
    the dominant graph cost.
    """
    if not urgent_bins:
        return {"stops": [], "total_distance_m": 0, "estimated_time_min": 0,
                "path": [depot_id], "naive_distance_m": 0, "distance_saved_pct": 0}

    urgent_block_ids = list(dict.fromkeys(bin_obj.block_id for bin_obj in urgent_bins))
    distances = {}
    for block_id in urgent_block_ids:
        distance, _ = dijkstra(graph, depot_id, block_id)
        distances[block_id] = distance

    unvisited = urgent_block_ids[:]
    route = []
    current = depot_id
    while unvisited:
        next_id = min(unvisited, key=lambda block_id:
                      dijkstra(graph, current, block_id)[0])
        route.append(next_id)
        unvisited.remove(next_id)
        current = next_id

    # 2-opt improves the block order by reversing improving segments.
    for _ in range(2):
        improved = False
        for i in range(len(route)):
            for j in range(i + 1, len(route)):
                left_from = depot_id if i == 0 else route[i - 1]
                right_to = route[j + 1] if j + 1 < len(route) else None
                old = dijkstra(graph, left_from, route[i])[0]
                if j + 1 < len(route):
                    old += dijkstra(graph, route[j], right_to)[0]
                candidate = dijkstra(graph, left_from, route[j])[0]
                if j + 1 < len(route):
                    candidate += dijkstra(graph, route[i], right_to)[0]
                if candidate < old:
                    route[i:j + 1] = reversed(route[i:j + 1])
                    improved = True
        if not improved:
            break

    full_path = []
    total = 0
    current = depot_id
    for block_id in route:
        distance, path = dijkstra(graph, current, block_id)
        if distance == float("inf"):
            continue
        total += distance
        if not full_path:
            full_path.extend(path)
        else:
            full_path.extend(path[1:])
        current = block_id
    bins_by_block = {}
    for bin_obj in urgent_bins:
        bins_by_block.setdefault(bin_obj.block_id, []).append({
            "id": bin_obj.id, "code": bin_obj.code,
            "fill_level": round(bin_obj.fill_level, 1),
            "waste_type": bin_obj.waste_type
        })
    stops = [{"block_id": block_id,
              "block_name": next((b.name for b in blocks if b.id == block_id), str(block_id)),
              "bins": bins_by_block.get(block_id, [])} for block_id in route]
    # Naive comparison visits every block once.
    all_ids = [b.id for b in blocks]
    naive_total = 0
    current = depot_id
    for block_id in all_ids:
        if block_id == depot_id:
            continue
        dist, _ = dijkstra(graph, current, block_id)
        if dist != float("inf"):
            naive_total += dist
            current = block_id
    saved = round(max(0, (naive_total - total) / naive_total * 100), 1) if naive_total else 0
    estimated = round(total / 15000 * 60 + len(stops) * 2, 1)
    return {"stops": stops, "total_distance_m": round(total),
            "estimated_time_min": estimated, "path": full_path,
            "naive_distance_m": round(naive_total), "distance_saved_pct": saved,
            "threshold": threshold}
