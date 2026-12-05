"""Measure an exported triangle mesh, exactly: volume, area bound, and whether it is closed.

This is the second channel for a result. The first is what the program reports about
its own body; this one measures a file the program wrote, with arithmetic the program
has no part in. A body whose reported volume is right and whose mesh is not, or the
other way round, is a finding either way.

Reads OBJ (text, any precision) and STL (binary or ASCII). STL stores 32-bit numbers,
so far from the origin an STL cannot hold a small part: use OBJ there.
"""
import math
import struct
from fractions import Fraction as Q


def read_obj(path):
    verts, tris = [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == "v":
                verts.append((Q(p[1]), Q(p[2]), Q(p[3])))
            elif p[0] == "f":
                idx = [int(t.split("/")[0]) for t in p[1:]]
                idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
                for k in range(1, len(idx) - 1):
                    tris.append((idx[0], idx[k], idx[k + 1]))
    return verts, tris


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    verts, index, tris = [], {}, []

    def vid(p):
        i = index.get(p)
        if i is None:
            i = index[p] = len(verts)
            verts.append(tuple(Q(x) for x in p))
        return i

    n = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else -1
    if n >= 0 and len(data) == 84 + 50 * n:
        for k in range(n):
            v = struct.unpack_from("<12f", data, 84 + 50 * k)
            tris.append((vid(v[3:6]), vid(v[6:9]), vid(v[9:12])))
        return verts, tris
    cur = []
    for line in data.decode("ascii", "replace").splitlines():
        p = line.split()
        if p and p[0] == "vertex":
            cur.append(vid((float(p[1]), float(p[2]), float(p[3]))))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []
    return verts, tris


def measure(path):
    """{"triangles", "volume", "watertight", "bbox"} of a mesh file; the volume is a float
    rounded from the exact value of the signed tetrahedra sum."""
    verts, tris = read_stl(path) if path.lower().endswith(".stl") else read_obj(path)
    if not tris:
        return {"triangles": 0, "volume": None, "watertight": False}
    # Every coordinate times one common denominator is an integer, so the sum below is
    # exact integer arithmetic (a hundred times faster than fractions on a fine mesh).
    den = 1
    for v in verts:
        den = math.lcm(den, v[0].denominator, v[1].denominator, v[2].denominator)
    # sum of det(a - o, b - o, c - o) / 6, with o a mesh vertex so that far placement costs nothing
    o = verts[tris[0][0]]
    ox, oy, oz = (x.numerator * (den // x.denominator) for x in o)
    whole = [(x.numerator * (den // x.denominator) - ox, y.numerator * (den // y.denominator) - oy,
              z.numerator * (den // z.denominator) - oz) for x, y, z in verts]
    six = 0
    edges = {}
    for a, b, c in tris:
        ax, ay, az = whole[a]
        bx, by, bz = whole[b]
        cx, cy, cz = whole[c]
        six += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        for u, v in ((a, b), (b, c), (c, a)):
            if u != v:
                edges[(u, v)] = edges.get((u, v), 0) + 1
    # closed and consistently oriented: every directed edge once, and its reverse once.
    # Vertices are matched by index for OBJ and by exact position for STL.
    closed = all(n == 1 and edges.get((v, u)) == 1 for (u, v), n in edges.items())
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    return {"triangles": len(tris), "volume": float(Q(six, 6 * den ** 3)), "watertight": closed,
            "bbox": {"min": [float(x) for x in lo], "max": [float(x) for x in hi]}}


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(measure(sys.argv[1])))
