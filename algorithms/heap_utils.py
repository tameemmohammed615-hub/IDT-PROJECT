"""Heap helpers for urgent-bin prioritisation."""
import heapq


def urgent_bin_heap(bins):
    """Return bins in descending fill urgency using a max-heap.

    Time complexity: O(n log n); O(n) heap space.
    """
    heap = []
    for bin_obj in bins:
        fill_rate = getattr(bin_obj, "fill_rate", 0)
        score = float(bin_obj.fill_level) * 2 + max(fill_rate, 0) * 10
        heapq.heappush(heap, (-score, -float(bin_obj.fill_level), bin_obj.id, bin_obj))
    return heap


def pop_urgent(heap):
    """Pop the highest-ranked urgent bin."""
    if not heap:
        return None
    return heapq.heappop(heap)[-1]
