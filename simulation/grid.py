from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

from config import GridConfig, NodeAttractionConfig


class NodeType(Enum):
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"
    MIXED = "mixed"


@dataclass
class Node:
    id: int
    row: int
    col: int
    node_type: NodeType
    base_attraction: float
    attraction: float = 0.0  # current time-modulated attraction

    def __post_init__(self):
        self.attraction = self.base_attraction


@dataclass
class Edge:
    from_node: int
    to_node: int
    distance: float
    capacity: int
    vehicle_count: int = 0

    @property
    def key(self) -> Tuple[int, int]:
        return (self.from_node, self.to_node)


class Grid:
    def __init__(self, grid_cfg: GridConfig, attraction_cfg: NodeAttractionConfig):
        self.rows = grid_cfg.rows
        self.cols = grid_cfg.cols
        self.grid_cfg = grid_cfg
        self.attraction_cfg = attraction_cfg
        self.nodes: Dict[int, Node] = {}
        self.edges: Dict[Tuple[int, int], Edge] = {}
        self.adjacency: Dict[int, List[int]] = {}
        self._build_grid()

    def _node_id(self, row: int, col: int) -> int:
        return row * self.cols + col

    def _get_node_type(self, row: int) -> NodeType:
        if row <= 1:
            return NodeType.RESIDENTIAL
        elif row == 2:
            return NodeType.MIXED
        elif row == 3:
            return NodeType.COMMERCIAL
        else:
            return NodeType.INDUSTRIAL

    def _get_base_attraction(self, node_type: NodeType) -> float:
        mapping = {
            NodeType.RESIDENTIAL: self.attraction_cfg.residential_base,
            NodeType.COMMERCIAL: self.attraction_cfg.commercial_base,
            NodeType.INDUSTRIAL: self.attraction_cfg.industrial_base,
            NodeType.MIXED: self.attraction_cfg.mixed_base,
        }
        return mapping[node_type]

    def _build_grid(self):
        for r in range(self.rows):
            for c in range(self.cols):
                nid = self._node_id(r, c)
                ntype = self._get_node_type(r)
                attraction = self._get_base_attraction(ntype)
                self.nodes[nid] = Node(
                    id=nid, row=r, col=c,
                    node_type=ntype, base_attraction=attraction,
                )
                self.adjacency[nid] = []

        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        for r in range(self.rows):
            for c in range(self.cols):
                nid = self._node_id(r, c)
                for dr, dc in directions:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        neighbor_id = self._node_id(nr, nc)
                        self.adjacency[nid].append(neighbor_id)
                        edge_key = (nid, neighbor_id)
                        if edge_key not in self.edges:
                            self.edges[edge_key] = Edge(
                                from_node=nid,
                                to_node=neighbor_id,
                                distance=self.grid_cfg.base_edge_distance,
                                capacity=self.grid_cfg.base_edge_capacity,
                            )

    def get_neighbors(self, node_id: int) -> List[int]:
        return self.adjacency.get(node_id, [])

    def get_edge(self, from_node: int, to_node: int) -> Optional[Edge]:
        return self.edges.get((from_node, to_node))

    def get_node(self, node_id: int) -> Optional[Node]:
        return self.nodes.get(node_id)

    def node_screen_pos(self, node_id: int, margin: int, screen_w: int, screen_h: int) -> Tuple[float, float]:
        node = self.nodes[node_id]
        usable_w = screen_w - 2 * margin
        usable_h = screen_h - 2 * margin
        x = margin + node.col * usable_w / (self.cols - 1)
        y = margin + node.row * usable_h / (self.rows - 1)
        return (x, y)
