# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — reading a manufacturer's STEP model (Phase 11e, design log §163).

Uses the OpenCASCADE engine (`OCP`, package cadquery-ocp-novtk) and nothing
else: no Qt, no database. It runs in its own process (`step_worker`), so a
model the engine cannot cope with never takes Dendrite down.

    read(path)                 the model (raises StepError)
    size(shape)                its size in mm
    raw_view(shape, key)       one of the six flat drawings (visible lines only)
    mesh(shape)                the 3D display model: vertices and triangles
"""

# pyright: reportAttributeAccessIssue=false
# (the OCP package ships no complete type stubs)
from __future__ import annotations

import math
from pathlib import Path

from app.cad.view_geometry import DIRECTIONS, Lines, RawView, cleaned


class StepError(Exception):
    """The file cannot be read as a STEP model; the message says why."""


def read(path: str | Path):
    from OCP.IFSelect import IFSelect_ReturnStatus
    from OCP.STEPControl import STEPControl_Reader
    p = Path(path)
    if not p.is_file():
        raise StepError(f"{p.name}: no such file.")
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(p))
    if status != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise StepError(f"{p.name} is not a STEP file Dendrite can read.")
    if reader.TransferRoots() == 0:
        raise StepError(f"{p.name} holds no shape.")
    shape = reader.OneShape()
    if shape is None or shape.IsNull():
        raise StepError(f"{p.name} holds no shape.")
    return shape


def _box(shape) -> tuple[float, float, float, float, float, float]:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    if box.IsVoid():
        raise StepError("The model is empty.")
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def size(shape) -> tuple[float, float, float]:
    x0, y0, z0, x1, y1, z1 = _box(shape)
    return (x1 - x0, y1 - y0, z1 - z0)


def _edges(compound) -> list:
    from OCP.TopAbs import TopAbs_ShapeEnum
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    out = []
    exp = TopExp_Explorer(compound, TopAbs_ShapeEnum.TopAbs_EDGE)
    while exp.More():
        out.append(TopoDS.Edge(exp.Current()))
        exp.Next()
    return out


def _polyline(edge) -> list[float]:
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_TangentialDeflection
    curve = BRepAdaptor_Curve(edge)
    disc = GCPnts_TangentialDeflection(curve, 0.15, 0.005)
    pts: list[float] = []
    for i in range(1, disc.NbPoints() + 1):
        p = disc.Value(i)
        pts += [p.X(), -p.Y()]             # y down, as on a sheet
    return pts


def raw_view(shape, key: str) -> RawView:
    """The model drawn flat from one of the six directions: its visible lines (hidden ones left out)."""
    from OCP.BRepLib import BRepLib
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    look, up = DIRECTIONS[key]
    x0, y0, z0, x1, y1, z1 = _box(shape)
    centre = gp_Pnt((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    algo = HLRBRep_Algo()
    algo.Add(shape)
    frame = gp_Ax2(centre, gp_Dir(*look))
    frame.SetYDirection(gp_Dir(*up))
    algo.Projector(HLRAlgo_Projector(frame))
    algo.Update()
    algo.Hide()
    shapes = HLRBRep_HLRToShape(algo)
    lines: Lines = []
    for comp in (shapes.VCompound(), shapes.Rg1LineVCompound(), shapes.OutLineVCompound()):
        if comp is None or comp.IsNull():
            continue
        for edge in _edges(comp):
            BRepLib.BuildCurves3d_s(edge, 1e-4)
            try:
                pts = _polyline(edge)
            except Exception:          # an edge the engine cannot follow: leave it out
                continue
            if len(pts) >= 4:
                lines.append(pts)
    return RawView(key, cleaned(lines), look, up)


def mesh(shape) -> tuple[list[float], list[int]]:
    """
    The 3D display model: vertices (x, y, z …, mm) and triangles (three vertex
    indices each). Each face keeps its own vertices, so edges stay sharp.
    """
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_Orientation, TopAbs_ShapeEnum
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    dx, dy, dz = size(shape)
    diag = math.sqrt(dx * dx + dy * dy + dz * dz)
    BRepMesh_IncrementalMesh(shape, max(0.02, diag * 0.001), False, 0.35, True)
    verts: list[float] = []
    tris: list[int] = []
    exp = TopExp_Explorer(shape, TopAbs_ShapeEnum.TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face(exp.Current())
        exp.Next()
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        base = len(verts) // 3
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(trsf)
            verts += [p.X(), p.Y(), p.Z()]
        reverse = face.Orientation() == TopAbs_Orientation.TopAbs_REVERSED
        for i in range(1, tri.NbTriangles() + 1):
            a, b, c = tri.Triangle(i).Get()
            if reverse:
                b, c = c, b
            tris += [base + a - 1, base + b - 1, base + c - 1]
    return verts, tris
