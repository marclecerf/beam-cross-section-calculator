# Beam Cross-Section Calculator

An interactive graphical tool for computing thin-walled beam cross-section properties. Define a cross-section by drawing a series of line segments on a grid canvas, then compute all key structural properties with one click.

## Requirements

- Python 3.7 or later
- No external packages — uses only the Python standard library (`tkinter`, `math`, `dataclasses`)

## Running

```
python beam_cross_section.py
```

## How to Use

### Drawing segments

1. **Click** on the canvas to place the first node of a segment.
2. **Click** again to place the second node — the segment is created immediately using the current default thickness.
3. Repeat to build up the full cross-section. New segments snap to existing nodes automatically, so connected shapes share nodes correctly.
4. Press **Esc** (or the *Cancel* button) at any time to abandon an in-progress segment.

### Editing

| Action | How |
|---|---|
| Change default thickness | Edit the *Default t* field before drawing |
| Edit a segment's thickness | Double-click its row in the *Segments* table |
| Remove the last segment | *Del Last* button or **Delete** key |
| Start over | *Clear All* button |

### Snapping

- **Node snap** — cursor within 13 px of an existing node snaps to it exactly.
- **Grid snap** — cursor within 14 px of a grid intersection snaps to it (toggle with the *Snap to grid* checkbox).

### Computing properties

Click **⚡ Compute Properties**. Results appear in the *Section Properties* panel and a visual overlay is drawn on the canvas:

- **Yellow crosshair** — centroid location (labelled *C*)
- **Green dashed line** — major principal axis (I₁)
- **Teal dashed line** — minor principal axis (I₂)

## Coordinate Convention

The cross-section is defined in the **x–y plane**, viewed from the end of the beam:

```
         y ↑
           │
           │
     ──────┼──────► x
           │
```

- **x** — horizontal, rightward positive
- **y** — vertical, upward positive
- 1 grid square = 1 user-defined unit (dimensionless)

## Properties Computed

### Geometry

| Symbol | Definition |
|---|---|
| A | Total area = Σ Lᵢ tᵢ |
| x̄ | Centroid, horizontal |
| ȳ | Centroid, vertical |

### Second Moments of Area (centroidal axes)

| Symbol | Definition | Typical use |
|---|---|---|
| Ixx | ∫ y² dA | Bending stiffness for vertical (transverse) loading |
| Iyy | ∫ x² dA | Bending stiffness for horizontal loading |
| Ixy | ∫ xy dA | Product of inertia (zero for doubly-symmetric sections) |
| Izz | Ixx + Iyy | Polar second moment of area |

### Principal Moments

| Symbol | Definition |
|---|---|
| I₁ | Major (maximum) principal second moment |
| I₂ | Minor (minimum) principal second moment |
| θₚ | Angle of principal axes from x-axis (degrees) |

The principal moments are related to the centroidal moments by:

```
I₁,₂ = (Ixx + Iyy)/2  ±  √[ ((Ixx − Iyy)/2)² + Ixy² ]
θₚ   = ½ · arctan( −2·Ixy / (Ixx − Iyy) )
```

### Torsion

| Symbol | Definition |
|---|---|
| J | Open-section torsional constant = Σ Lᵢ tᵢ³ / 3 |

> **Note:** This formula applies to open thin-walled sections (e.g. I-beams, channels, angles). For closed sections (box beams) J must be computed differently.

### First Moment of Area Q

Qx and Qy are reported **per segment** using the midpoint approximation:

```
Qx_i = A_i · (ȳ_i − ȳ)       [about centroidal x-axis]
Qy_i = A_i · (x̄_i − x̄)       [about centroidal y-axis]
```

These values are used for shear stress and shear flow calculations:

```
τ = V · Q / (I · t)
```

## Integration Method

Second moments are computed by **exact analytical integration** along each segment, then shifted to the centroidal axes via the parallel-axis theorem.

For a segment from (x₁, y₁) to (x₂, y₂) with thickness t and length L:

```
Ixx_contribution = t · L · (y₁² + y₁y₂ + y₂²) / 3
Iyy_contribution = t · L · (x₁² + x₁x₂ + x₂²) / 3
Ixy_contribution = t · L · (2x₁y₁ + x₂y₁ + x₁y₂ + 2x₂y₂) / 6
```

## Example Sections

**I-beam** — draw two horizontal flanges and one vertical web. For a symmetric I-beam, expect Ixy = 0 and θₚ = 0°.

**Angle section (L-beam)** — draw one horizontal and one vertical leg meeting at a corner. Expect non-zero Ixy and a principal axis rotated ≈ 45° for equal legs.

**Channel (C-beam)** — draw two horizontal flanges and one vertical web offset to one side. Expect Ixy = 0 (single axis of symmetry) but a shear centre offset from the centroid.

**Box beam** — draw four sides as a closed rectangle. The computed J uses the open-section formula and will underestimate the true torsional stiffness; use the Bredt formula for closed sections.
