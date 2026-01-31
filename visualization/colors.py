from typing import Tuple

Color = Tuple[int, int, int]

# Background
BG_COLOR: Color = (30, 30, 30)

# Node type colors
RESIDENTIAL_COLOR: Color = (100, 180, 100)
COMMERCIAL_COLOR: Color = (100, 130, 220)
INDUSTRIAL_COLOR: Color = (200, 150, 80)
MIXED_COLOR: Color = (180, 130, 180)

# Edge colors (congestion gradient)
EDGE_FREE: Color = (80, 160, 80)
EDGE_MODERATE: Color = (200, 200, 60)
EDGE_CONGESTED: Color = (220, 60, 60)
EDGE_DEFAULT: Color = (80, 80, 80)

# Vehicle
VEHICLE_COLOR: Color = (255, 255, 255)
VEHICLE_DETERMINED_COLOR: Color = (255, 180, 50)

# HUD
HUD_TEXT_COLOR: Color = (220, 220, 220)
HUD_BG_COLOR: Color = (20, 20, 20)

# Node outline
NODE_OUTLINE: Color = (200, 200, 200)


def lerp_color(c1: Color, c2: Color, t: float) -> Color:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def congestion_color(ratio: float) -> Color:
    if ratio < 0.5:
        return lerp_color(EDGE_FREE, EDGE_MODERATE, ratio * 2)
    else:
        return lerp_color(EDGE_MODERATE, EDGE_CONGESTED, (ratio - 0.5) * 2)
