"""Triangle meshes for box-shaped and voxel-shaped parts.

Written 1 Dec 2026 by Claude Fable 5.2. Everything a lithophane or swatch card is made
of is a stack of rectangular cells one layer high, so the meshes are built directly.
"""
from __future__ import annotations

import numpy as np

_BOX_TRIS = np.array([
    [0, 2, 1], [0, 3, 2],      # bottom (z0), normal down
    [4, 5, 6], [4, 6, 7],      # top (z1), normal up
    [0, 1, 5], [0, 5, 4],      # y0
    [1, 2, 6], [1, 6, 5],      # x1
    [2, 3, 7], [2, 7, 6],      # y1
    [3, 0, 4], [3, 4, 7],      # x0
], dtype=np.int64)


def boxes_mesh(boxes) -> tuple[np.ndarray, np.ndarray]:
    """boxes: (N,6) array of x0,y0,z0,x1,y1,z1. Returns vertices and triangles.
    Boxes may touch; the slicer unions the outlines of a part layer by layer."""
    b = np.asarray(boxes, dtype=np.float64).reshape(-1, 6)
    if len(b) == 0:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    x0, y0, z0, x1, y1, z1 = b.T
    v = np.stack([
        np.stack([x0, y0, z0], 1), np.stack([x1, y0, z0], 1), np.stack([x1, y1, z0], 1), np.stack([x0, y1, z0], 1),
        np.stack([x0, y0, z1], 1), np.stack([x1, y0, z1], 1), np.stack([x1, y1, z1], 1), np.stack([x0, y1, z1], 1),
    ], axis=1).reshape(-1, 3)
    t = (_BOX_TRIS[None, :, :] + (np.arange(len(b)) * 8)[:, None, None]).reshape(-1, 3)
    return v, t


def merge(meshes) -> tuple[np.ndarray, np.ndarray]:
    vs, ts, off = [], [], 0
    for v, t in meshes:
        if len(t) == 0:
            continue
        vs.append(np.asarray(v, dtype=np.float64))
        ts.append(np.asarray(t, dtype=np.int64) + off)
        off += len(v)
    if not vs:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    return np.concatenate(vs), np.concatenate(ts)


def mask_runs_to_boxes(mask: np.ndarray, x_edges: np.ndarray, y_edges: np.ndarray, z0: float, z1: float) -> np.ndarray:
    """One layer: a boolean mask (rows = y, columns = x) becomes boxes, merging runs
    along x and then equal runs in consecutive rows. x_edges and y_edges give the cell
    boundaries in millimetres (len = cells + 1)."""
    ny, nx = mask.shape
    boxes = []
    open_runs: dict[tuple[int, int], int] = {}   # (xs, xe) -> starting row
    for j in range(ny + 1):
        runs = set()
        if j < ny:
            row = mask[j]
            if row.any():
                d = np.diff(np.concatenate(([0], row.view(np.int8), [0])))
                runs = set(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))
        for key in [k for k in open_runs if k not in runs]:
            j0 = open_runs.pop(key)
            boxes.append((x_edges[key[0]], y_edges[j0], z0, x_edges[key[1]], y_edges[j], z1))
        for key in runs:
            open_runs.setdefault(key, j)
    return np.array(boxes, dtype=np.float64).reshape(-1, 6)


def volume(boxes) -> float:
    b = np.asarray(boxes, dtype=np.float64).reshape(-1, 6)
    return float(((b[:, 3] - b[:, 0]) * (b[:, 4] - b[:, 1]) * (b[:, 5] - b[:, 2])).sum())
