"""Campus road graph and Dijkstra shortest-path implementation."""
import heapq


def build_adjacency(edges):
    """Build an undirected adjacency list from Edge rows.

    Time complexity: O(E), where E is the number of graph edges.
    """
    graph = {}
    for edge in edges:
        graph.setdefault(edge.from_block_id, []).append((edge.to_block_id, edge.distance_m))
        graph.setdefault(edge.to_block_id, []).append((edge.from_block_id, edge.distance_m))
    return graph


def dijkstra(graph, start, goal=None):
    """Find shortest distances and paths using a min-heap.

    Time complexity: O((V+E) log V); O(V) space.
    """
    start = int(start)
    distances = {start: 0}
    previous = {}
    queue = [(0, start)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances.get(node):
            continue
        if goal is not None and node == int(goal):
            break
        for neighbour, weight in graph.get(node, []):
            candidate = distance + weight
            if candidate < distances.get(neighbour, float("inf")):
                distances[neighbour] = candidate
                previous[neighbour] = node
                heapq.heappush(queue, (candidate, neighbour))

    if goal is not None:
        goal = int(goal)
        if goal not in distances:
            return float("inf"), []
        path = []
        node = goal
        while node != start:
            path.append(node)
            node = previous[node]
        path.append(start)
        path.reverse()
        return distances[goal], path
    return distances, previous
