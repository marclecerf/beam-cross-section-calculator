"""Data model and cross-section computation for thin-walled beam sections."""

import math
from dataclasses import dataclass, field
from typing import List, Optional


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
