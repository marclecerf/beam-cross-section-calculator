"""Layout constants and colour palette for the Beam Cross-Section Calculator."""

from typing import Tuple

# ─── Layout Constants ─────────────────────────────────────────────────────────

CANVAS_W: int = 620
CANVAS_H: int = 620
GRID_PX: int = 50  # pixels per 1 world unit
ORIGIN_CX: int = CANVAS_W // 2
ORIGIN_CY: int = CANVAS_H // 2
SNAP_R_NODE: int = 13  # pixel radius to snap to existing nodes
SNAP_R_GRID: int = 14  # pixel radius to snap to grid intersections

# ─── Colour Palette (Catppuccin Mocha) ────────────────────────────────────────

C = {
    "bg": "#1e1e2e",
    "surface": "#181825",
    "overlay": "#313244",
    "muted": "#6c7086",
    "subtext": "#a6adc8",
    "text": "#cdd6f4",
    "blue": "#89b4fa",
    "teal": "#94e2d5",
    "green": "#a6e3a1",
    "yellow": "#f9e2af",
    "red": "#f38ba8",
    "purple": "#cba6f7",
    "sky": "#89dceb",
    "grid": "#2a2a3e",
    "grid_axis": "#585b70",
}

# ─── Coordinate Transforms (static, default zoom) ─────────────────────────────


def w2c(x: float, y: float) -> Tuple[float, float]:
    """World (x right, y up)  →  canvas pixels (cx right, cy down)."""
    return ORIGIN_CX + x * GRID_PX, ORIGIN_CY - y * GRID_PX


def c2w(cx: float, cy: float) -> Tuple[float, float]:
    """Canvas pixels  →  world coordinates."""
    return (cx - ORIGIN_CX) / GRID_PX, (ORIGIN_CY - cy) / GRID_PX
