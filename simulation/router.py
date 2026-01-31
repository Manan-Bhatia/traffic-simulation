from __future__ import annotations

import heapq
import math
import random
from typing import Dict, List, Optional, Tuple

from config import GravityConfig
from simulation.grid import Grid, Node, NodeType


class Router:
    def __init__(self, grid: Grid, gravity_cfg: GravityConfig, rng: random.Random):
        self.grid = grid
        self.gravity_cfg = gravity_cfg
        self.rng = rng

    def dijkstra(self, start: int, end: int,
                 edge_weights: Optional[Dict[Tuple[int, int], float]] = None) -> Optional[List[int]]:
        if start == end:
            return [start]

        dist = {start: 0.0}
        prev = {}
        pq = [(0.0, start)]

        while pq:
            d, u = heapq.heappop(pq)
            if u == end:
                break
            if d > dist.get(u, float("inf")):
                continue
            for v in self.grid.get_neighbors(u):
                if edge_weights:
                    w = edge_weights.get((u, v), 1.0)
                else:
                    edge = self.grid.get_edge(u, v)
                    w = edge.distance if edge else 1.0
                nd = d + w
                if nd < dist.get(v, float("inf")):
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))

        if end not in prev and start != end:
            return None

        path = []
        cur = end
        while cur != start:
            path.append(cur)
            cur = prev[cur]
        path.append(start)
        path.reverse()
        return path

    def shortest_distance(self, start: int, end: int) -> float:
        path = self.dijkstra(start, end)
        if path is None:
            return float("inf")
        return float(len(path) - 1)

    def _time_modulated_attraction(self, node: Node, hour: float) -> float:
        base = node.base_attraction
        h = hour
        if node.node_type == NodeType.COMMERCIAL:
            # peaks at 9am and 12pm
            mod = 0.5 + 0.5 * (math.sin(math.pi * (h - 6) / 6) * 0.6 +
                                 math.sin(math.pi * (h - 9) / 6) * 0.4)
            mod = max(0.1, mod)
        elif node.node_type == NodeType.RESIDENTIAL:
            # peaks at 7pm, moderate morning
            mod = 0.4 + 0.6 * max(0, math.sin(math.pi * (h - 13) / 12))
            mod = max(0.2, mod)
        elif node.node_type == NodeType.INDUSTRIAL:
            # shift-based: peaks 6am and 2pm
            mod = 0.3 + 0.7 * max(0, math.cos(math.pi * (h - 10) / 8))
            mod = max(0.1, mod)
        else:  # mixed
            mod = 0.6 + 0.4 * math.sin(math.pi * h / 12)
            mod = max(0.3, mod)
        return base * mod

    def select_destination(self, origin: int, hour: float,
                           congestion_fn=None, determination: float = 0.0) -> int:
        """Select destination using gravity model with determination factor."""
        candidates = [nid for nid in self.grid.nodes if nid != origin]
        if not candidates:
            return origin

        use_simple = self.rng.random() < determination

        if use_simple:
            # determined: choose by raw attraction only
            weights = []
            for nid in candidates:
                node = self.grid.get_node(nid)
                a = self._time_modulated_attraction(node, hour)
                weights.append(a)
        else:
            # full gravity model
            weights = []
            alpha = self.gravity_cfg.alpha
            beta = self.gravity_cfg.beta
            gamma = self.gravity_cfg.gamma

            for nid in candidates:
                node = self.grid.get_node(nid)
                a = self._time_modulated_attraction(node, hour)
                d = max(self.shortest_distance(origin, nid), 1.0)

                c = 0.0
                if congestion_fn:
                    c = congestion_fn(origin, nid)

                utility = (a ** alpha) / (d ** beta) * (1.0 / (1.0 + c)) ** gamma
                weights.append(max(utility, 1e-10))

        total = sum(weights)
        probs = [w / total for w in weights]
        return self.rng.choices(candidates, weights=probs, k=1)[0]

    def congestion_aware_path(self, start: int, end: int,
                              get_speed_fn) -> Optional[List[int]]:
        """Dijkstra with edge weights based on congestion."""
        edge_weights = {}
        for (fn, tn), edge in self.grid.edges.items():
            speed = get_speed_fn(fn, tn)
            edge_weights[(fn, tn)] = edge.distance / max(speed, 0.01)
        return self.dijkstra(start, end, edge_weights)
