"""Verification images: sections and an isometric view (matplotlib, headless)."""
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

import FreeCAD as App
import MeshPart
import params as P

V = App.Vector
HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "out", "img")

COL = {
    "base": "#AFA9EC", "top_rail": "#8A80E0", "slider": "#5DC9A5", "pinion": "#F0997B", "cover": "#A9CFE8",
    "inlay_white": "#FAFAF7", "inlay_black": "#141414", "inlay_orange": "#F07A1E",
    "servo": "#2a4dbd", "horn": "#FFFFFF", "xiao": "#3B6D11",
    "plate_screws": "#888780",
    "wall_plate": "#E6E3DA", "toggle_right": "#D3D1C7", "toggle_left": "#D3D1C7",
}


def _area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def _inside(pt, poly):
    return Path(poly).contains_point(pt)


def section_paths(shape, normal, d, axes):
    """Slice shape with plane normal.p = d; return a matplotlib Path (holes ok)."""
    try:
        wires = shape.slice(normal, d)
    except Exception:
        return None
    polys = []
    for w in wires:
        pts = w.discretize(Deflection=0.02)
        if len(pts) < 3:
            continue
        a = np.array([[getattr(p, axes[0]), getattr(p, axes[1])] for p in pts])
        polys.append(a)
    if not polys:
        return None
    verts, codes = [], []
    for i, a in enumerate(polys):
        depth = sum(_inside(a[0], b) for j, b in enumerate(polys) if j != i)
        want_ccw = depth % 2 == 0
        if (_area(a) > 0) != want_ccw:
            a = a[::-1]
        verts += list(a) + [a[0]]
        codes += [Path.MOVETO] + [Path.LINETO] * (len(a) - 1) + [Path.CLOSEPOLY]
    return Path(np.array(verts), codes)


def draw_section(ax, shapes, normal, d, axes, order, dashed=()):
    for k in order:
        s = shapes.get(k)
        if s is None:
            continue
        p = section_paths(s, normal, d, axes)
        if p is None:
            continue
        ax.add_patch(PathPatch(p, facecolor=COL.get(k, "#ccc"), edgecolor="#333",
                               lw=0.6, alpha=0.9, label=k))
    for k, s, dd in dashed:
        p = section_paths(s, normal, dd, axes)
        if p is not None:
            ax.add_patch(PathPatch(p, facecolor="none", edgecolor="#0F6E56", lw=1.0, ls="--"))


def fig_section_y0(S, asm):
    fig, ax = plt.subplots(figsize=(9, 7))
    order = ["base", "plate_screws", "servo", "xiao", "slider", "top_rail", "pinion", "horn",
             "cover", "toggle_right"]
    draw_section(ax, asm, V(0, 1, 0), 0.0, ("x", "z"), order,
                 dashed=[("peg", asm["slider"], (P.PEG_Y0 + P.PEG_Y1) / 2)])
    ax.set_xlim(10, 70)
    ax.set_ylim(-6, 56)
    ax.set_aspect("equal")
    ax.set_xlabel("X (mm)  - toggle left, servo right")
    ax.set_ylabel("Z (mm) - out of wall")
    ax.set_title("Section at Y=0 (dashed: peg, behind section)")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, "section_y0.png"), dpi=130)
    plt.close(fig)


def fig_plans(S, asm):
    fig, axs = plt.subplots(1, 4, figsize=(22, 6.5))
    order = ["base", "plate_screws", "servo", "xiao", "slider", "top_rail", "pinion", "horn", "cover",
             "toggle_right"]
    for ax, z, t in zip(axs, (3.0, 9.0, 15.2, 35.5),
                        ("Z=3 (plate: openings, screw slots, cable hole)", "Z=9 (T-slot, XIAO)",
                         "Z=15.2 (pegs, toggle, peg slot)", "Z=35.5 (rack/pinion)")):
        draw_section(ax, asm, V(0, 0, 1), z, ("x", "y"), order)
        ax.set_xlim(-63, 63)
        ax.set_ylim(-59, 59)
        ax.set_aspect("equal")
        ax.set_title(t)
        ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, "plan_sections.png"), dpi=110)
    plt.close(fig)


def _mesh(shape):
    m = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.3, AngularDeflection=0.5)
    pts = np.array([[p.x, p.y, p.z] for p in m.Points])
    tri = np.array([f.PointIndices for f in m.Facets])
    return pts[tri]


ART = ["inlay_white", "inlay_black", "inlay_orange"]


def fig_cover_art(asm):
    """The cover's outer face as printed: a section just under the surface, through the inlay."""
    fig, ax = plt.subplots(figsize=(4.6, 8))
    draw_section(ax, asm, V(0, 0, 1), P.COVER_Z1 - P.INLAY_D / 2, ("x", "y"), ["cover"] + ART)
    ax.set_xlim(P.COVER_X0 - 3, P.COVER_X1 + 3)
    ax.set_ylim(-P.BASE_Y - 3, P.BASE_Y + 3)
    ax.set_aspect("equal")
    ax.set_title(f"Cover face, inlay {P.INLAY_D} mm deep", fontsize=10)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm), up on the wall")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, "cover_art.png"), dpi=150)
    plt.close(fig)


def fig_iso(asm, name, keys, elev=28, azim=-60, explode=None, opaque=False):
    fig = plt.figure(figsize=(9, 8))
    ax = fig.add_subplot(projection="3d")
    light = np.array([0.4, -0.5, 0.8])
    light /= np.linalg.norm(light)
    layers = [[k for k in keys if k not in ART], [k for k in keys if k in ART]]
    if opaque:   # a closed cover hides everything under it: draw it after the rest
        layers = [[k for k in layers[0] if k != "cover"], ["cover"] if "cover" in keys else [], layers[1]]
    # the cover art sits on the outermost face, seen from above it is never hidden: draw it last
    ax.computed_zorder = len([l for l in layers if l]) == 1
    for layer in layers:
        all_t, all_c = [], []
        for k in layer:
            tris = _mesh(asm[k])
            if explode and k in explode:
                tris = tris + np.array(explode[k])
            n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
            shade = 0.45 + 0.55 * np.abs(n @ light)
            base = np.array(matplotlib.colors.to_rgb(COL.get(k, "#ccc")))
            fc = np.clip(base[None, :] * shade[:, None], 0, 1)
            a = np.full((len(fc), 1), 0.3 if k == "cover" and not opaque else 1.0)
            all_t.append(tris)
            all_c.append(np.hstack([fc, a]))
        if not all_t:
            continue
        # one collection per layer -> matplotlib depth-sorts per triangle across its parts
        pc = Poly3DCollection(np.concatenate(all_t), facecolors=np.concatenate(all_c),
                              edgecolors="none")
        ax.add_collection3d(pc)
    ax.set_xlim(-65, 65)
    ax.set_ylim(-60, 60)
    ax.set_zlim(0, 130 if explode else 65)
    ax.set_box_aspect((130, 120, 130 if explode else 65))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name), dpi=110)
    plt.close(fig)


def render_all(S, asm):
    os.makedirs(IMG, exist_ok=True)
    fig_section_y0(S, asm)
    fig_plans(S, asm)
    inner = ["base", "plate_screws", "servo", "xiao", "slider", "top_rail", "pinion", "horn",
             "toggle_right", "toggle_left"]
    fig_iso(asm, "iso_open.png", inner)
    fig_cover_art(asm)
    fig_iso(asm, "iso_closed.png", inner + ["cover"] + ART)
    fig_iso(asm, "iso_finished.png", ["base", "plate_screws", "slider", "toggle_right", "toggle_left", "cover"] + ART,
            opaque=True)
    fig_iso(asm, "iso_exploded.png", inner + ["cover"] + ART,
            explode={"slider": (0, 0, 15), "top_rail": (0, 0, 72), "servo": (0, 0, 35), "pinion": (0, 0, 60),
                     "horn": (0, 0, 52), "xiao": (0, 0, 20),
                     "cover": (0, 0, 95), **{k: (0, 0, 95) for k in ART}})
    print("  images -> out/img/")
