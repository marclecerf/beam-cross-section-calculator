#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Beam Cross-Section Calculator
==============================
Interactive tool for computing thin-walled beam cross-section properties.

Coordinate convention (cross-section plane):
  x  →  horizontal (rightward positive)
  y  ↑  vertical   (upward positive)

Properties computed:
  A          Total cross-sectional area = Σ Lᵢ tᵢ
  x̄, ȳ      Centroid location
  Ixx        ∫ y² dA   about centroidal x-axis  (bending stiffness, vertical load)
  Iyy        ∫ x² dA   about centroidal y-axis  (bending stiffness, horizontal load)
  Ixy        ∫ xy dA   product of inertia
  Izz        Ixx + Iyy  polar second moment of area
  I₁, I₂    Principal second moments (major / minor)
  θₚ         Principal axis angle from x-axis (degrees)
  J          Open-section torsional constant = Σ Lᵢ tᵢ³ / 3
  Qx, Qy    First moment of area per segment about centroidal axes

Usage:
  python beam_cross_section.py
  - Click canvas to place first node of a segment
  - Click again to place second node  →  segment is created
  - Double-click a row in the Segments table to edit its thickness
  - Press [Compute] to calculate all properties
  - Press [Esc] or the Cancel button to abort an in-progress segment
"""

import math
import tkinter as tk
from tkinter import messagebox, ttk
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple
import sys

# Enable HiDPI / per-monitor DPI awareness on Windows so the window is
# rendered natively at the display's full resolution instead of being
# upscaled (which causes the blurry / fuzzy appearance).
if sys.platform == "win32":
    try:
        from ctypes import windll
        try:
            windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        except Exception:
            windll.user32.SetProcessDPIAware()       # fallback for older Windows
    except Exception:
        pass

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

# ─── Coordinate Transforms ────────────────────────────────────────────────────


def w2c(x: float, y: float) -> Tuple[float, float]:
    """World (x right, y up)  →  canvas pixels (cx right, cy down)."""
    return ORIGIN_CX + x * GRID_PX, ORIGIN_CY - y * GRID_PX


def c2w(cx: float, cy: float) -> Tuple[float, float]:
    """Canvas pixels  →  world coordinates."""
    return (cx - ORIGIN_CX) / GRID_PX, (ORIGIN_CY - cy) / GRID_PX


# ─── Data Model ───────────────────────────────────────────────────────────────


@dataclass
class Node:
    x: float
    y: float
    canvas_id: Optional[int] = field(default=None, compare=False)


@dataclass
class Segment:
    n1: Node
    n2: Node
    thickness: float = 1.0
    canvas_ids: List[int] = field(default_factory=list, compare=False)

    @property
    def length(self) -> float:
        return math.hypot(self.n2.x - self.n1.x, self.n2.y - self.n1.y)

    @property
    def area(self) -> float:
        return self.length * self.thickness

    @property
    def xc(self) -> float:
        """x-coordinate of midpoint (centroid of segment)."""
        return (self.n1.x + self.n2.x) / 2.0

    @property
    def yc(self) -> float:
        """y-coordinate of midpoint (centroid of segment)."""
        return (self.n1.y + self.n2.y) / 2.0


# ─── Cross-Section Properties ─────────────────────────────────────────────────


@dataclass
class SectionProps:
    A: float = 0.0
    xbar: float = 0.0
    ybar: float = 0.0
    Ixx: float = 0.0  # ∫ y² dA  (centroidal)
    Iyy: float = 0.0  # ∫ x² dA  (centroidal)
    Ixy: float = 0.0  # ∫ xy dA  (centroidal)
    Izz: float = 0.0  # Ixx + Iyy
    I1: float = 0.0  # major principal moment
    I2: float = 0.0  # minor principal moment
    theta_p: float = 0.0  # principal axis angle (degrees)
    J: float = 0.0  # open-section torsional constant
    seg_Qx: List[float] = field(default_factory=list)  # Qx per segment
    seg_Qy: List[float] = field(default_factory=list)  # Qy per segment


def compute(segments: List[Segment]) -> SectionProps:
    """
    Compute cross-section properties for a set of thin-walled segments.

    Second moments are evaluated by exact integration along each segment:
        Ixx_o = t·L·(y1²+y1·y2+y2²)/3
        Iyy_o = t·L·(x1²+x1·x2+x2²)/3
        Ixy_o = t·L·(2x1y1+x2y1+x1y2+2x2y2)/6
    Then the parallel-axis theorem moves them to the centroid.

    Q per segment uses the midpoint approximation:
        Qx = A_seg · (ȳ_seg − ȳ_section)
        Qy = A_seg · (x̄_seg − x̄_section)
    """
    p = SectionProps()
    if not segments:
        return p

    A = sum(s.area for s in segments)
    if A == 0.0:
        return p
    p.A = A

    # --- Centroid ---
    p.xbar = sum(s.area * s.xc for s in segments) / A
    p.ybar = sum(s.area * s.yc for s in segments) / A

    # --- Second moments about the global origin ---
    Ixx_o = Iyy_o = Ixy_o = 0.0
    for s in segments:
        x1, y1 = s.n1.x, s.n1.y
        x2, y2 = s.n2.x, s.n2.y
        t, L = s.thickness, s.length
        Ixx_o += t * L * (y1 * y1 + y1 * y2 + y2 * y2) / 3.0
        Iyy_o += t * L * (x1 * x1 + x1 * x2 + x2 * x2) / 3.0
        Ixy_o += t * L * (2 * x1 * y1 + x2 * y1 + x1 * y2 + 2 * x2 * y2) / 6.0

    # --- Parallel-axis theorem → centroidal axes ---
    p.Ixx = Ixx_o - A * p.ybar * p.ybar
    p.Iyy = Iyy_o - A * p.xbar * p.xbar
    p.Ixy = Ixy_o - A * p.xbar * p.ybar
    p.Izz = p.Ixx + p.Iyy

    # --- Principal moments of inertia ---
    avg = (p.Ixx + p.Iyy) / 2.0
    R = math.sqrt(((p.Ixx - p.Iyy) / 2.0) ** 2 + p.Ixy**2)
    p.I1 = avg + R
    p.I2 = avg - R
    if abs(p.Ixx - p.Iyy) < 1e-14 and abs(p.Ixy) < 1e-14:
        p.theta_p = 0.0
    else:
        p.theta_p = 0.5 * math.degrees(math.atan2(-2.0 * p.Ixy, p.Ixx - p.Iyy))

    # --- Open-section torsional constant ---
    p.J = sum(s.length * s.thickness**3 / 3.0 for s in segments)

    # --- First moment Q per segment (midpoint approximation) ---
    for s in segments:
        p.seg_Qx.append(s.area * (s.yc - p.ybar))
        p.seg_Qy.append(s.area * (s.xc - p.xbar))

    return p


# ─── Application ──────────────────────────────────────────────────────────────


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Beam Cross-Section Calculator")
        self.configure(bg=C["bg"])
        self.resizable(True, True)

        # Model state
        self.nodes: List[Node] = []
        self.segments: List[Segment] = []

        # Interaction state
        self.pending: Optional[Node] = None  # first node of in-progress segment
        self._dot_id: Optional[int] = None  # canvas item for pending dot
        self._preview_id: Optional[int] = None  # dashed preview line

        # Overlay items drawn after Compute
        self._overlay_ids: List[int] = []
        self.props: Optional[SectionProps] = None

        # View state (zoom / pan)
        self.grid_px: float = float(GRID_PX)  # pixels per world unit
        self.origin_cx: float = float(CANVAS_W // 2)  # canvas x of world origin
        self.origin_cy: float = float(CANVAS_H // 2)  # canvas y of world origin
        self._pan_last: Optional[Tuple[float, float]] = None  # last pan drag pos

        # UI variables
        self._snap_grid = tk.BooleanVar(value=True)
        self._def_t = tk.StringVar(value="1.0")

        self._build_ui()
        self._draw_grid()

        # Global key bindings
        self.bind("<Escape>", lambda _: self._cancel())
        self.bind("<Delete>", lambda _: self._delete_last())

    # ── UI Construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        # ── Left column: canvas + status bar ──────────────────────────────
        left = tk.Frame(self, bg=C["bg"])
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)

        tk.Label(
            left,
            text="Cross-Section Canvas",
            bg=C["bg"],
            fg=C["text"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")

        self.canvas = tk.Canvas(
            left,
            width=CANVAS_W,
            height=CANVAS_H,
            bg=C["surface"],
            highlightthickness=1,
            highlightbackground=C["overlay"],
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)
        # Zoom: scroll wheel (Windows/macOS) and X11 buttons 4/5
        self.canvas.bind("<MouseWheel>", self._on_scroll)
        self.canvas.bind("<Button-4>", self._on_scroll)
        self.canvas.bind("<Button-5>", self._on_scroll)
        # Pan: middle mouse button drag
        self.canvas.bind("<Button-2>", self._on_pan_start)
        self.canvas.bind("<B2-Motion>", self._on_pan_drag)

        self.status_var = tk.StringVar(
            value="Click canvas to place first point  |  Esc: cancel"
        )
        tk.Label(
            left,
            textvariable=self.status_var,
            bg=C["bg"],
            fg=C["subtext"],
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill=tk.X, pady=(3, 0))

        # ── Right column: controls + table + results ───────────────────────
        right = tk.Frame(self, bg=C["bg"], width=430)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 8), pady=8)
        right.pack_propagate(False)

        self._build_controls(right)
        self._build_table(right)
        self._build_results(right)

    def _build_controls(self, parent: tk.Frame) -> None:
        frame = tk.Frame(parent, bg=C["bg"])
        frame.pack(fill=tk.X, pady=(0, 6))

        # Primary action
        tk.Button(
            frame,
            text="⚡  Compute Properties",
            bg=C["blue"],
            fg=C["surface"],
            activebackground=C["teal"],
            activeforeground=C["surface"],
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            pady=6,
            cursor="hand2",
            command=self._compute,
        ).pack(fill=tk.X, pady=(0, 4))

        # Secondary actions
        row = tk.Frame(frame, bg=C["bg"])
        row.pack(fill=tk.X)
        btn_cfg: dict[str, Any] = dict(
            relief=tk.FLAT,
            font=("Segoe UI", 9),
            pady=4,
            cursor="hand2",
            bg=C["overlay"],
            fg=C["text"],
            activebackground=C["grid_axis"],
            activeforeground=C["text"],
        )
        for text, cmd in [
            ("✕  Cancel (Esc)", self._cancel),
            ("⌫  Del Last", self._delete_last),
            ("⊘  Clear All", self._clear_all),
        ]:
            tk.Button(row, text=text, command=cmd, **btn_cfg).pack(
                side=tk.LEFT, expand=True, fill=tk.X, padx=2
            )

        # Options row
        opts = tk.Frame(frame, bg=C["bg"])
        opts.pack(fill=tk.X, pady=(6, 0))
        tk.Checkbutton(
            opts,
            text="Snap to grid",
            variable=self._snap_grid,
            bg=C["bg"],
            fg=C["subtext"],
            selectcolor=C["surface"],
            activebackground=C["bg"],
            activeforeground=C["text"],
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT)
        tk.Label(
            opts, text="  Default t:", bg=C["bg"], fg=C["subtext"], font=("Segoe UI", 9)
        ).pack(side=tk.LEFT)
        tk.Entry(
            opts,
            textvariable=self._def_t,
            width=7,
            bg=C["overlay"],
            fg=C["text"],
            insertbackground=C["text"],
            relief=tk.FLAT,
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT, padx=4)

        # Zoom controls
        zoom_row = tk.Frame(frame, bg=C["bg"])
        zoom_row.pack(fill=tk.X, pady=(4, 0))
        tk.Label(
            zoom_row, text="Zoom:", bg=C["bg"], fg=C["subtext"], font=("Segoe UI", 9)
        ).pack(side=tk.LEFT)
        zoom_btn_cfg: dict[str, Any] = dict(
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            pady=2,
            padx=10,
            cursor="hand2",
            bg=C["overlay"],
            fg=C["text"],
            activebackground=C["grid_axis"],
            activeforeground=C["text"],
        )
        tk.Button(
            zoom_row,
            text="+",
            command=lambda: self._zoom(1.4, self.origin_cx, self.origin_cy),
            **zoom_btn_cfg,
        ).pack(side=tk.LEFT, padx=(4, 1))
        tk.Button(
            zoom_row,
            text="−",
            command=lambda: self._zoom(1 / 1.4, self.origin_cx, self.origin_cy),
            **zoom_btn_cfg,
        ).pack(side=tk.LEFT, padx=1)
        tk.Button(
            zoom_row,
            text="Reset",
            command=self._reset_view,
            **{**zoom_btn_cfg, "font": ("Segoe UI", 9)},
        ).pack(side=tk.LEFT, padx=(1, 0))

    def _build_table(self, parent: tk.Frame) -> None:
        tk.Label(
            parent,
            text="Segments",
            bg=C["bg"],
            fg=C["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(4, 2))

        frame = tk.Frame(parent, bg=C["surface"])
        frame.pack(fill=tk.X)

        cols = ("#", "n1 (x, y)", "n2 (x, y)", "t", "L", "A")
        widths = (28, 110, 110, 42, 58, 58)
        self.table = ttk.Treeview(frame, columns=cols, show="headings", height=7)
        for col, w in zip(cols, widths):
            self.table.heading(col, text=col)
            self.table.column(col, width=w, minwidth=w, anchor="center")

        sb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.table.pack(fill=tk.BOTH, expand=True)
        self.table.bind("<Double-1>", self._on_double_click)

        # Style treeview (applied globally; acceptable for a single-window app)
        s = ttk.Style()
        s.theme_use("clam")
        s.configure(
            "Treeview",
            background=C["surface"],
            foreground=C["text"],
            fieldbackground=C["surface"],
            rowheight=22,
            font=("Consolas", 9),
        )
        s.configure(
            "Treeview.Heading",
            background=C["overlay"],
            foreground=C["text"],
            font=("Segoe UI", 9, "bold"),
        )
        s.map("Treeview", background=[("selected", C["overlay"])])

    def _build_results(self, parent: tk.Frame) -> None:
        tk.Label(
            parent,
            text="Section Properties",
            bg=C["bg"],
            fg=C["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(8, 2))

        frame = tk.Frame(parent, bg=C["surface"])
        frame.pack(fill=tk.BOTH, expand=True)

        sb = tk.Scrollbar(frame, bg=C["surface"])
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.result_box = tk.Text(
            frame,
            bg=C["surface"],
            fg=C["text"],
            font=("Consolas", 10),
            state=tk.DISABLED,
            relief=tk.FLAT,
            padx=10,
            pady=8,
            wrap=tk.NONE,
            yscrollcommand=sb.set,
        )
        sb.configure(command=self.result_box.yview)
        self.result_box.pack(fill=tk.BOTH, expand=True)

        # Coloured text tags
        self.result_box.tag_config("header", foreground=C["blue"])
        self.result_box.tag_config("label", foreground=C["subtext"])
        self.result_box.tag_config("value", foreground=C["green"])
        self.result_box.tag_config("sep", foreground=C["muted"])
        self.result_box.tag_config("warn", foreground=C["yellow"])

    # ── Grid Drawing ─────────────────────────────────────────────────────────

    def _draw_grid(self) -> None:
        gpx = self.grid_px
        ocx = self.origin_cx
        ocy = self.origin_cy
        # Range of integer world coordinates visible on canvas
        xi0 = math.floor((0 - ocx) / gpx) - 1
        xi1 = math.ceil((CANVAS_W - ocx) / gpx) + 1
        yi0 = math.floor((ocy - CANVAS_H) / gpx) - 1
        yi1 = math.ceil((ocy - 0) / gpx) + 1
        for i in range(xi0, xi1 + 1):
            cx = ocx + i * gpx
            col = C["grid_axis"] if i == 0 else C["grid"]
            lw = 2 if i == 0 else 1
            self.canvas.create_line(
                cx, 0, cx, CANVAS_H, fill=col, width=lw, tags="grid"
            )
        for j in range(yi0, yi1 + 1):
            cy = ocy - j * gpx
            col = C["grid_axis"] if j == 0 else C["grid"]
            lw = 2 if j == 0 else 1
            self.canvas.create_line(
                0, cy, CANVAS_W, cy, fill=col, width=lw, tags="grid"
            )

        # Axis labels (clamp so they stay visible near edges)
        self.canvas.create_text(
            CANVAS_W - 16,
            max(10, ocy - 14),
            text="x",
            fill=C["teal"],
            font=("Segoe UI", 11, "italic"),
            tags="grid",
        )
        self.canvas.create_text(
            min(CANVAS_W - 10, ocx + 14),
            14,
            text="y",
            fill=C["teal"],
            font=("Segoe UI", 11, "italic"),
            tags="grid",
        )

        # Scale indicator (bottom-left, always visible)
        sx, sy = 12, CANVAS_H - 18
        self.canvas.create_line(
            sx, sy, sx + gpx, sy, fill=C["muted"], width=2, tags="grid"
        )
        self.canvas.create_text(
            sx + gpx / 2,
            sy + 9,
            text="1 unit",
            fill=C["muted"],
            font=("Segoe UI", 8),
            tags="grid",
        )

    # ── Coordinate Transforms (zoom-aware) ───────────────────────────────────

    def _w2c(self, x: float, y: float) -> Tuple[float, float]:
        """World → canvas pixels (honours current zoom & pan)."""
        return self.origin_cx + x * self.grid_px, self.origin_cy - y * self.grid_px

    def _c2w(self, cx: float, cy: float) -> Tuple[float, float]:
        """Canvas pixels → world coordinates."""
        return (
            (cx - self.origin_cx) / self.grid_px,
            (self.origin_cy - cy) / self.grid_px,
        )

    # ── Snapping ─────────────────────────────────────────────────────────────

    def _snap(self, cx: float, cy: float) -> Tuple[float, float, float, float]:
        """
        Return (world_x, world_y, snap_cx, snap_cy).
        Priority: existing node  >  grid intersection  >  free cursor.
        """
        # 1. Snap to existing node
        for n in self.nodes:
            ncx, ncy = self._w2c(n.x, n.y)
            if math.hypot(cx - ncx, cy - ncy) <= SNAP_R_NODE:
                return n.x, n.y, ncx, ncy

        # 2. Snap to grid
        if self._snap_grid.get():
            gx = round((cx - self.origin_cx) / self.grid_px)
            gy = round((self.origin_cy - cy) / self.grid_px)
            gcx, gcy = self._w2c(float(gx), float(gy))
            if math.hypot(cx - gcx, cy - gcy) <= SNAP_R_GRID:
                return float(gx), float(gy), gcx, gcy

        # 3. Free position
        wx, wy = self._c2w(cx, cy)
        return wx, wy, cx, cy

    # ── Canvas Interaction ────────────────────────────────────────────────────

    def _on_click(self, event: tk.Event) -> None:
        wx, wy, scx, scy = self._snap(event.x, event.y)

        if self.pending is None:
            # --- Place first node ---
            node = self._get_or_create_node(wx, wy)
            self.pending = node
            # Highlight the pending start node
            if self._dot_id:
                self.canvas.delete(self._dot_id)
            self._dot_id = self.canvas.create_oval(
                *self._oval(scx, scy, 7),
                fill=C["red"],
                outline=C["surface"],
                width=2,
                tags="pending",
            )
            self.status_var.set(
                f"First point ({wx:.3g}, {wy:.3g})"
                "  —  click second point  |  Esc: cancel"
            )
        else:
            # --- Place second node → finish segment ---
            node2 = self._get_or_create_node(wx, wy)
            if node2 is self.pending:
                return  # prevent zero-length segments
            self._finish_segment(node2)

    def _on_motion(self, event: tk.Event) -> None:
        if self.pending is None:
            return
        wx, wy, scx, scy = self._snap(event.x, event.y)
        if self._preview_id:
            self.canvas.delete(self._preview_id)
        p1cx, p1cy = self._w2c(self.pending.x, self.pending.y)
        self._preview_id = self.canvas.create_line(
            p1cx, p1cy, scx, scy, fill=C["blue"], width=1, dash=(5, 4), tags="preview"
        )

    def _cancel(self) -> None:
        self.pending = None
        for item in (self._dot_id, self._preview_id):
            if item:
                self.canvas.delete(item)
        self._dot_id = self._preview_id = None
        self.status_var.set("Cancelled  |  Click to start a new segment")

    def _finish_segment(self, node2: Node) -> None:
        """Create a Segment from self.pending → node2 and draw it."""
        try:
            t = float(self._def_t.get())
            if t <= 0:
                raise ValueError
        except ValueError:
            t = 1.0
            self._def_t.set("1.0")

        assert self.pending is not None
        seg = Segment(self.pending, node2, t)

        # Clear interaction state
        self.pending = None
        for item in (self._dot_id, self._preview_id):
            if item:
                self.canvas.delete(item)
        self._dot_id = self._preview_id = None

        # Register and draw
        self._draw_segment(seg)
        self.segments.append(seg)
        self._refresh_table()
        self._clear_overlay()
        self.status_var.set(
            f"Segment {len(self.segments)} added  (t = {t:.3g})  "
            f"|  Click to start next  |  [Compute] to update properties"
        )

    # ── Drawing Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _oval(cx: float, cy: float, r: int = 5) -> Tuple[float, float, float, float]:
        return cx - r, cy - r, cx + r, cy + r

    def _get_or_create_node(self, x: float, y: float) -> Node:
        """Return an existing node at (x, y) if one exists, else create it."""
        for n in self.nodes:
            if abs(n.x - x) < 1e-9 and abs(n.y - y) < 1e-9:
                return n
        n = Node(x, y)
        self.nodes.append(n)
        cx, cy = self._w2c(x, y)
        n.canvas_id = self.canvas.create_oval(
            *self._oval(cx, cy, 5),
            fill=C["green"],
            outline=C["surface"],
            width=1,
            tags="node",
        )
        return n

    def _draw_segment(self, seg: Segment) -> None:
        """Draw the segment centerline and label on the canvas."""
        cx1, cy1 = self._w2c(seg.n1.x, seg.n1.y)
        cx2, cy2 = self._w2c(seg.n2.x, seg.n2.y)
        # Visual width scales with thickness but is capped for readability
        lw = max(2, min(int(seg.thickness * self.grid_px * 0.12), 22))
        line_id = self.canvas.create_line(
            cx1,
            cy1,
            cx2,
            cy2,
            fill=C["purple"],
            width=lw,
            capstyle=tk.ROUND,
            tags="segment",
        )
        mx, my = (cx1 + cx2) / 2, (cy1 + cy2) / 2
        lbl_id = self.canvas.create_text(
            mx,
            my - 12,
            text=str(len(self.segments) + 1),
            fill=C["yellow"],
            font=("Segoe UI", 8, "bold"),
            tags="segment",
        )
        seg.canvas_ids = [line_id, lbl_id]

    def _redraw_node(self, node: Node) -> None:
        """Move a node's canvas dot to its current (x, y) position."""
        if node.canvas_id is not None:
            cx, cy = self._w2c(node.x, node.y)
            self.canvas.coords(node.canvas_id, *self._oval(cx, cy, 5))

    def _redraw_segment(self, seg: Segment) -> None:
        """Refresh a segment's canvas item after a geometry or thickness change."""
        for cid in seg.canvas_ids:
            self.canvas.delete(cid)
        cx1, cy1 = self._w2c(seg.n1.x, seg.n1.y)
        cx2, cy2 = self._w2c(seg.n2.x, seg.n2.y)
        lw = max(2, min(int(seg.thickness * self.grid_px * 0.12), 22))
        seg.canvas_ids[0] = self.canvas.create_line(
            cx1,
            cy1,
            cx2,
            cy2,
            fill=C["purple"],
            width=lw,
            capstyle=tk.ROUND,
            tags="segment",
        )
        mx, my = (cx1 + cx2) / 2, (cy1 + cy2) / 2
        i = self.segments.index(seg)
        seg.canvas_ids[1] = self.canvas.create_text(
            mx,
            my - 12,
            text=str(i + 1),
            fill=C["yellow"],
            font=("Segoe UI", 8, "bold"),
            tags="segment",
        )

    # ── Segment Table ─────────────────────────────────────────────────────────

    def _refresh_table(self) -> None:
        self.table.delete(*self.table.get_children())
        for i, s in enumerate(self.segments):
            self.table.insert(
                "",
                tk.END,
                iid=str(i),
                values=(
                    i + 1,
                    f"({s.n1.x:.3g}, {s.n1.y:.3g})",
                    f"({s.n2.x:.3g}, {s.n2.y:.3g})",
                    f"{s.thickness:.3g}",
                    f"{s.length:.4g}",
                    f"{s.area:.4g}",
                ),
            )

    def _on_double_click(self, event: tk.Event) -> None:
        """Dispatch double-click on a table row to the right editor."""
        sel = self.table.selection()
        if not sel:
            return
        idx = int(sel[0])
        seg = self.segments[idx]
        col = self.table.identify_column(event.x)
        if col == "#2":
            self._edit_node_coords(seg.n1, f"n1 of segment {idx + 1}")
        elif col == "#3":
            self._edit_node_coords(seg.n2, f"n2 of segment {idx + 1}")
        elif col == "#4":
            self._edit_thickness_dialog(seg, idx)

    def _edit_node_coords(self, node: Node, title: str) -> None:
        """Open a dialog to edit a node's x/y coordinates."""
        # Find every segment that references this node (may be >1 if shared)
        affected = [s for s in self.segments if s.n1 is node or s.n2 is node]

        dlg = tk.Toplevel(self)
        dlg.title(f"Edit {title}")
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        dlg.grab_set()

        header = f"Edit {title}"
        if len(affected) > 1:
            seg_nums = ", ".join(str(self.segments.index(s) + 1) for s in affected)
            header += f"\n(shared by segments {seg_nums})"
        tk.Label(
            dlg,
            text=header,
            bg=C["bg"],
            fg=C["text"],
            font=("Segoe UI", 10),
            justify=tk.LEFT,
        ).pack(padx=16, pady=(14, 8))

        # x row
        row_x = tk.Frame(dlg, bg=C["bg"])
        row_x.pack(padx=16, pady=2, fill=tk.X)
        tk.Label(
            row_x,
            text="x :",
            bg=C["bg"],
            fg=C["subtext"],
            font=("Segoe UI", 10),
            width=3,
            anchor="e",
        ).pack(side=tk.LEFT)
        var_x = tk.StringVar(value=f"{node.x:.6g}")
        entry_x = tk.Entry(
            row_x,
            textvariable=var_x,
            bg=C["overlay"],
            fg=C["text"],
            insertbackground=C["text"],
            relief="flat",
            font=("Segoe UI", 11),
            width=12,
        )
        entry_x.pack(side=tk.LEFT, padx=(6, 0))

        # y row
        row_y = tk.Frame(dlg, bg=C["bg"])
        row_y.pack(padx=16, pady=2, fill=tk.X)
        tk.Label(
            row_y,
            text="y :",
            bg=C["bg"],
            fg=C["subtext"],
            font=("Segoe UI", 10),
            width=3,
            anchor="e",
        ).pack(side=tk.LEFT)
        var_y = tk.StringVar(value=f"{node.y:.6g}")
        entry_y = tk.Entry(
            row_y,
            textvariable=var_y,
            bg=C["overlay"],
            fg=C["text"],
            insertbackground=C["text"],
            relief="flat",
            font=("Segoe UI", 11),
            width=12,
        )
        entry_y.pack(side=tk.LEFT, padx=(6, 0))

        entry_x.focus_set()
        entry_x.select_range(0, tk.END)

        def apply(_=None) -> None:
            try:
                new_x = float(var_x.get())
                new_y = float(var_y.get())
            except ValueError:
                return
            # Guard: no affected segment should collapse to zero length
            for s in affected:
                other = s.n2 if s.n1 is node else s.n1
                if abs(new_x - other.x) < 1e-9 and abs(new_y - other.y) < 1e-9:
                    return
            node.x, node.y = new_x, new_y
            self._redraw_node(node)
            for s in affected:
                self._redraw_segment(s)
            self._refresh_table()
            self._clear_overlay()
            dlg.destroy()

        entry_x.bind("<Return>", lambda _: entry_y.focus_set())
        entry_y.bind("<Return>", apply)
        tk.Button(
            dlg,
            text="Apply",
            command=apply,
            bg=C["blue"],
            fg=C["surface"],
            relief=tk.FLAT,
            font=("Segoe UI", 10),
            pady=5,
            padx=20,
            cursor="hand2",
        ).pack(pady=10)

    def _edit_thickness_dialog(self, seg: Segment, idx: int) -> None:
        """Open a dialog to edit a segment's thickness."""
        dlg = tk.Toplevel(self)
        dlg.title(f"Segment {idx + 1} — thickness")
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        dlg.grab_set()

        tk.Label(
            dlg,
            text=f"New thickness for segment {idx + 1}:",
            bg=C["bg"],
            fg=C["text"],
            font=("Segoe UI", 10),
        ).pack(padx=16, pady=(14, 4))

        var = tk.StringVar(value=str(seg.thickness))
        entry = tk.Entry(
            dlg,
            textvariable=var,
            bg=C["overlay"],
            fg=C["text"],
            insertbackground=C["text"],
            relief=tk.FLAT,
            font=("Segoe UI", 11),
            width=14,
        )
        entry.pack(padx=16, pady=4)
        entry.focus_set()
        entry.select_range(0, tk.END)

        def apply(_=None) -> None:
            try:
                t = float(var.get())
                assert t > 0
            except (ValueError, AssertionError):
                return
            seg.thickness = t
            self._redraw_segment(seg)
            self._refresh_table()
            self._clear_overlay()
            dlg.destroy()

        entry.bind("<Return>", apply)
        tk.Button(
            dlg,
            text="Apply",
            command=apply,
            bg=C["blue"],
            fg=C["surface"],
            relief=tk.FLAT,
            font=("Segoe UI", 10),
            pady=5,
            padx=20,
            cursor="hand2",
        ).pack(pady=10)

    # ── Edit Operations ───────────────────────────────────────────────────────

    def _delete_last(self) -> None:
        if not self.segments:
            return
        self._cancel()
        seg = self.segments.pop()
        for cid in seg.canvas_ids:
            self.canvas.delete(cid)
        # Remove nodes that are no longer referenced by any segment
        in_use = {id(n) for s in self.segments for n in (s.n1, s.n2)}
        for node in (seg.n1, seg.n2):
            if id(node) not in in_use and node in self.nodes:
                self.nodes.remove(node)
                if node.canvas_id:
                    self.canvas.delete(node.canvas_id)
        self._refresh_table()
        self._clear_overlay()
        self.status_var.set("Last segment deleted")

    def _clear_all(self) -> None:
        if self.segments and not messagebox.askyesno(
            "Clear All", "Delete all segments and nodes?", parent=self
        ):
            return
        self._cancel()
        self.canvas.delete("segment", "node", "overlay")
        self.nodes.clear()
        self.segments.clear()
        self.props = None
        self._overlay_ids.clear()
        self._refresh_table()
        self._set_result_text("")
        self.status_var.set("Cleared  |  Click to start drawing")

    def _clear_overlay(self) -> None:
        """Remove the post-compute overlay (centroid + principal axes)."""
        self.canvas.delete("overlay")
        self._overlay_ids.clear()
        self.props = None

    # ── Compute & Results ─────────────────────────────────────────────────────

    def _compute(self) -> None:
        if not self.segments:
            messagebox.showwarning(
                "No segments", "Draw at least one segment first.", parent=self
            )
            return
        self._cancel()
        self._clear_overlay()

        p = compute(self.segments)
        self.props = p
        self._draw_overlay(p)
        self._show_results(p)
        self.status_var.set(
            f"Centroid ({p.xbar:.4g}, {p.ybar:.4g})  "
            f"|  Ixx={p.Ixx:.4g}  Iyy={p.Iyy:.4g}  "
            f"Izz={p.Izz:.4g}  J={p.J:.4g}"
        )

    def _draw_overlay(self, p: SectionProps) -> None:
        """Draw centroid marker and principal axes on the canvas."""
        cx, cy = self._w2c(p.xbar, p.ybar)
        r = 9
        self._overlay_ids += [
            self.canvas.create_oval(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                outline=C["yellow"],
                fill="",
                width=2,
                tags="overlay",
            ),
            self.canvas.create_line(
                cx - 16, cy, cx + 16, cy, fill=C["yellow"], width=2, tags="overlay"
            ),
            self.canvas.create_line(
                cx, cy - 16, cx, cy + 16, fill=C["yellow"], width=2, tags="overlay"
            ),
            self.canvas.create_text(
                cx + 13,
                cy - 13,
                text="C",
                fill=C["yellow"],
                font=("Segoe UI", 9, "bold"),
                tags="overlay",
            ),
        ]
        ang = math.radians(p.theta_p)
        L_px = 100
        for colour, delta in [(C["green"], 0.0), (C["sky"], math.pi / 2)]:
            a = ang + delta
            dx, dy = L_px * math.cos(a), L_px * math.sin(a)
            self._overlay_ids.append(
                self.canvas.create_line(
                    cx - dx,
                    cy + dy,
                    cx + dx,
                    cy - dy,
                    fill=colour,
                    width=2,
                    dash=(8, 4),
                    tags="overlay",
                )
            )

    # ── Zoom & Pan ────────────────────────────────────────────────────────────

    def _zoom(self, factor: float, cx: float, cy: float) -> None:
        """Zoom by `factor`, keeping the canvas point (cx, cy) fixed."""
        new_gpx = max(8.0, min(self.grid_px * factor, 800.0))
        if new_gpx == self.grid_px:
            return
        # Adjust origin so the world point under (cx, cy) stays put
        wx, wy = self._c2w(cx, cy)
        self.grid_px = new_gpx
        self.origin_cx = cx - wx * new_gpx
        self.origin_cy = cy + wy * new_gpx
        self._full_redraw()

    def _reset_view(self) -> None:
        """Restore default zoom and centre the origin."""
        self.grid_px = float(GRID_PX)
        self.origin_cx = float(CANVAS_W // 2)
        self.origin_cy = float(CANVAS_H // 2)
        self._full_redraw()

    def _on_scroll(self, event: tk.Event) -> None:
        """Zoom in/out centred on the cursor."""
        # Windows/macOS: event.delta is ±120 per notch
        # X11: Button-4 = scroll up, Button-5 = scroll down
        if event.num == 4 or event.delta > 0:
            self._zoom(1.25, event.x, event.y)
        else:
            self._zoom(1 / 1.25, event.x, event.y)

    def _on_pan_start(self, event: tk.Event) -> None:
        self._pan_last = (event.x, event.y)

    def _on_pan_drag(self, event: tk.Event) -> None:
        """Pan by moving all canvas items; update origin accordingly."""
        if self._pan_last is None:
            return
        dx = event.x - self._pan_last[0]
        dy = event.y - self._pan_last[1]
        self._pan_last = (event.x, event.y)
        self.origin_cx += dx
        self.origin_cy += dy
        # Shift every canvas item — much faster than a full redraw
        self.canvas.move("all", dx, dy)

    def _full_redraw(self) -> None:
        """Rebuild the entire canvas after a zoom or reset."""
        # Drop any pending segment (its canvas items are about to be deleted)
        self.pending = None
        self._dot_id = None
        self._preview_id = None

        self.canvas.delete("all")
        self._draw_grid()

        for n in self.nodes:
            cx, cy = self._w2c(n.x, n.y)
            n.canvas_id = self.canvas.create_oval(
                *self._oval(cx, cy, 5),
                fill=C["green"],
                outline=C["surface"],
                width=1,
                tags="node",
            )

        for i, seg in enumerate(self.segments):
            cx1, cy1 = self._w2c(seg.n1.x, seg.n1.y)
            cx2, cy2 = self._w2c(seg.n2.x, seg.n2.y)
            lw = max(2, min(int(seg.thickness * self.grid_px * 0.12), 22))
            line_id = self.canvas.create_line(
                cx1,
                cy1,
                cx2,
                cy2,
                fill=C["purple"],
                width=lw,
                capstyle=tk.ROUND,
                tags="segment",
            )
            mx, my = (cx1 + cx2) / 2, (cy1 + cy2) / 2
            lbl_id = self.canvas.create_text(
                mx,
                my - 12,
                text=str(i + 1),
                fill=C["yellow"],
                font=("Segoe UI", 8, "bold"),
                tags="segment",
            )
            seg.canvas_ids = [line_id, lbl_id]

        if self.props is not None:
            self._overlay_ids.clear()
            self._draw_overlay(self.props)

    def _show_results(self, p: SectionProps) -> None:
        """Render the results panel with colour-tagged text."""
        lines: List[Tuple[str, str]] = []

        def h(text: str) -> None:
            lines.append(("header", text + "\n"))

        def sep(text: str = "") -> None:
            lines.append(("sep", text + "\n"))

        def row(lbl: str, val: str) -> None:
            lines.append(("label", f"  {lbl:<22}"))
            lines.append(("value", val + "\n"))

        sep("─" * 36)
        h(" CROSS-SECTION PROPERTIES")
        sep("─" * 36)
        row("Segments:", str(len(self.segments)))
        row("Area  A:", f"{p.A:.6g}")
        sep()
        h(" CENTROID")
        row("x̄  (horizontal):", f"{p.xbar:.6g}")
        row("ȳ  (vertical):", f"{p.ybar:.6g}")
        sep()
        h(" SECOND MOMENTS  (centroidal)")
        row("Ixx = ∫ y² dA :", f"{p.Ixx:.6g}")
        row("Iyy = ∫ x² dA :", f"{p.Iyy:.6g}")
        row("Ixy = ∫ xy dA :", f"{p.Ixy:.6g}")
        row("Izz = Ixx + Iyy :", f"{p.Izz:.6g}")
        sep()
        h(" PRINCIPAL MOMENTS")
        row("I₁  (major) :", f"{p.I1:.6g}")
        row("I₂  (minor) :", f"{p.I2:.6g}")
        row("θₚ  (° from x) :", f"{p.theta_p:.4f} °")
        sep()
        h(" TORSIONAL CONSTANT  (open)")
        row("J = Σ L·t³/3 :", f"{p.J:.6g}")
        sep()
        h(" FIRST MOMENT  Q  (per segment)")
        lines.append(("sep", "  Note: midpoint approximation\n"))
        lines.append(("sep", f"  {'Seg':>3}  {'Qx':>13}  {'Qy':>13}\n"))
        lines.append(("sep", "  " + "─" * 33 + "\n"))
        for i, (qx, qy) in enumerate(zip(p.seg_Qx, p.seg_Qy)):
            lines.append(("label", f"  {i+1:>3}  "))
            lines.append(("value", f"{qx:>13.6g}  {qy:>13.6g}\n"))

        self.result_box.configure(state=tk.NORMAL)
        self.result_box.delete("1.0", tk.END)
        for tag, text in lines:
            self.result_box.insert(tk.END, text, tag)
        self.result_box.configure(state=tk.DISABLED)

    def _set_result_text(self, text: str) -> None:
        self.result_box.configure(state=tk.NORMAL)
        self.result_box.delete("1.0", tk.END)
        if text:
            self.result_box.insert(tk.END, text)
        self.result_box.configure(state=tk.DISABLED)


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = App()
    app.mainloop()
