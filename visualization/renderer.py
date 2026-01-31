from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from config import VisualizationConfig
from simulation.grid import Grid, NodeType
from visualization.colors import (
    BG_COLOR, COMMERCIAL_COLOR, EDGE_DEFAULT, HUD_BG_COLOR, HUD_TEXT_COLOR,
    INDUSTRIAL_COLOR, MIXED_COLOR, NODE_OUTLINE, RESIDENTIAL_COLOR,
    VEHICLE_COLOR, VEHICLE_DETERMINED_COLOR, congestion_color,
)

if TYPE_CHECKING:
    from simulation.clock import SimClock
    from simulation.vehicle import Vehicle


NODE_TYPE_COLORS = {
    NodeType.RESIDENTIAL: RESIDENTIAL_COLOR,
    NodeType.COMMERCIAL: COMMERCIAL_COLOR,
    NodeType.INDUSTRIAL: INDUSTRIAL_COLOR,
    NodeType.MIXED: MIXED_COLOR,
}


class Renderer:
    def __init__(self, grid: Grid, viz_cfg: VisualizationConfig):
        self.grid = grid
        self.cfg = viz_cfg
        self.screen: Optional[pygame.Surface] = None
        self.font: Optional[pygame.font.Font] = None
        self.small_font: Optional[pygame.font.Font] = None
        self.hud_font: Optional[pygame.font.Font] = None
        self._node_positions: dict[int, Tuple[float, float]] = {}

    def init(self):
        pygame.init()
        self.width = self.cfg.screen_width
        self.height = self.cfg.screen_height
        self.screen = pygame.display.set_mode(
            (self.width, self.height), pygame.RESIZABLE
        )
        pygame.display.set_caption("Vehicle Travel Simulation")
        self.font = pygame.font.SysFont("consolas", 14)
        self.small_font = pygame.font.SysFont("consolas", 11)
        self.hud_font = pygame.font.SysFont("consolas", 16)
        self._recalc_positions()

    def handle_resize(self, new_width: int, new_height: int):
        self.width = new_width
        self.height = new_height
        self.screen = pygame.display.set_mode(
            (self.width, self.height), pygame.RESIZABLE
        )
        self._recalc_positions()

    def _recalc_positions(self):
        self._node_positions.clear()
        for nid in self.grid.nodes:
            self._node_positions[nid] = self.grid.node_screen_pos(
                nid, self.cfg.margin, self.width, self.height
            )

    def _get_node_pos(self, node_id: int) -> Tuple[float, float]:
        return self._node_positions[node_id]

    def _draw_edges(self):
        drawn = set()
        for (fn, tn), edge in self.grid.edges.items():
            pair = (min(fn, tn), max(fn, tn))
            if pair in drawn:
                continue
            drawn.add(pair)

            p1 = self._get_node_pos(fn)
            p2 = self._get_node_pos(tn)

            ratio = edge.vehicle_count / max(edge.capacity, 1)
            reverse_edge = self.grid.get_edge(tn, fn)
            if reverse_edge:
                ratio = max(ratio, reverse_edge.vehicle_count / max(reverse_edge.capacity, 1))

            if ratio > 0.01:
                color = congestion_color(min(ratio, 1.0))
                width = max(2, min(6, int(2 + ratio * 4)))
            else:
                color = EDGE_DEFAULT
                width = 1

            pygame.draw.line(self.screen, color,
                             (int(p1[0]), int(p1[1])),
                             (int(p2[0]), int(p2[1])), width)

    def _draw_nodes(self):
        for nid, node in self.grid.nodes.items():
            pos = self._get_node_pos(nid)
            ix, iy = int(pos[0]), int(pos[1])

            attraction_scale = max(0.7, min(1.5, node.attraction / max(node.base_attraction, 0.01)))
            radius = int(self.cfg.node_radius * attraction_scale)

            color = NODE_TYPE_COLORS.get(node.node_type, MIXED_COLOR)
            pygame.draw.circle(self.screen, color, (ix, iy), radius)
            pygame.draw.circle(self.screen, NODE_OUTLINE, (ix, iy), radius, 1)

            label = self.font.render(str(nid), True, (255, 255, 255))
            self.screen.blit(label, (ix - label.get_width() // 2, iy - label.get_height() // 2))

    def _draw_vehicles(self, vehicles: List[Vehicle]):
        for v in vehicles:
            if v.current_edge is None:
                continue
            p1 = self._get_node_pos(v.current_edge[0])
            p2 = self._get_node_pos(v.current_edge[1])
            t = v.progress_on_edge
            x = p1[0] + (p2[0] - p1[0]) * t
            y = p1[1] + (p2[1] - p1[1]) * t

            color = VEHICLE_DETERMINED_COLOR if v.determination > 0.5 else VEHICLE_COLOR
            pygame.draw.circle(self.screen, color, (int(x), int(y)), self.cfg.vehicle_radius)

    def _draw_hud(self, clock: SimClock, active_count: int, completed_count: int,
                  avg_duration: float, fps: float):
        hud_rect = pygame.Rect(0, 0, self.width, 32)
        pygame.draw.rect(self.screen, HUD_BG_COLOR, hud_rect)

        parts = [
            clock.time_str,
            f"Vehicles: {active_count}",
            f"Completed: {completed_count}",
            f"Avg dur: {avg_duration:.1f}",
            f"FPS: {fps:.0f}",
        ]
        text = "  |  ".join(parts)
        surf = self.hud_font.render(text, True, HUD_TEXT_COLOR)
        self.screen.blit(surf, (10, 8))

    def _draw_legend(self):
        y = self.height - 60
        x = 10
        items = [
            (RESIDENTIAL_COLOR, "Residential"),
            (COMMERCIAL_COLOR, "Commercial"),
            (INDUSTRIAL_COLOR, "Industrial"),
            (MIXED_COLOR, "Mixed"),
        ]
        for color, label in items:
            pygame.draw.circle(self.screen, color, (x + 8, y + 8), 8)
            surf = self.small_font.render(label, True, HUD_TEXT_COLOR)
            self.screen.blit(surf, (x + 20, y + 1))
            x += 20 + surf.get_width() + 20

    def draw(self, vehicles: List[Vehicle], clock: SimClock,
             active_count: int, completed_count: int,
             avg_duration: float, fps: float):
        self.screen.fill(BG_COLOR)
        self._draw_edges()
        self._draw_nodes()
        self._draw_vehicles(vehicles)
        self._draw_hud(clock, active_count, completed_count, avg_duration, fps)
        self._draw_legend()
        pygame.display.flip()
