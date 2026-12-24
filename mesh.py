"""Measure facing door solids in the two exported models, in millimetres.

This checks the position encoded in the IFC. It does not simulate movement
or establish the contractual interpretation of an aisle dimension.
"""
from collections import defaultdict
import itertools
from pathlib import Path
import sys

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.unit
import numpy as np
from verify import gap

def bounds(model, door, settings):
    shape = ifcopenshell.geom.create_shape(settings, door)
    mesh = shape.geometry
    # With convert-back-units disabled the world vertices are SI metres.
    verts = np.asarray(mesh.verts).reshape(-1, 3) * 1000
    faces = np.asarray(mesh.faces, dtype=int).reshape(-1, 3)
    lo, hi = verts.min(axis=0), verts.max(axis=0)
    assert np.all(hi > lo)
    expected = set(itertools.product(*zip(lo.round(4), hi.round(4))))
    assert set(map(tuple, verts.round(4))) == expected, "not an axis-aligned box"
    # Guard against a missing face or a hollow/partial solid with the same bounds.
    tri = (verts - lo)[faces]
    volume = abs(np.einsum("ij,ij->", tri[:,0], np.cross(tri[:,1], tri[:,2]))) / 6
    assert np.isclose(volume, np.prod(hi-lo), rtol=1e-8)
    return np.concatenate((lo, hi)).round(4).tolist()

def passes(a,b,required):
    try:
        gap(a,b,required)
    except ValueError as exc:
        if "below minimum" not in str(exc): raise
        return False
    return True


def cross_checks(model,settings,label):
    import re
    # Bracket the nominal cross-aisle midline independently at each row.
    mid = {"Hall-A":10800, "Hall-B":12000}[label]
    rows, roofs = defaultdict(list), defaultdict(list)
    for entity in model.by_type("IfcFurniture") + model.by_type("IfcUnitaryEquipment"):
        match = re.fullmatch(r"(?:RACK|CRAH)-([A-F])\d+",entity.Name or "")
        if match:
            rows[match[1]].append(bounds(model,entity,settings))
    for entity in model.by_type("IfcCovering") + model.by_type("IfcBuildingElementProxy"):
        if (entity.ObjectType or "").replace(" ","")=="ContainmentRoof":
            b=bounds(model,entity,settings)
            roofs[(b[1],b[4])].append(b)
    def width(parts):
        assert not any(p[0] < mid < p[3] for p in parts)
        return min(p[0] for p in parts if p[0]>=mid) - max(p[3] for p in parts if p[3]<=mid)
    assert (len(rows),len(roofs))=={"Hall-A":(6,2),"Hall-B":(4,1)}[label]
    print(label, "equipment counts",sum(map(len, rows.values())), "gaps",
          {key:width(rows[key]) for key in sorted(rows)})
    print(label, "roof gaps",{key:width(roofs[key]) for key in sorted(roofs)})

def inspect(path):
    model = ifcopenshell.open(str(path))
    assert model.schema == "IFC4"
    assert np.isclose(ifcopenshell.util.unit.calculate_unit_scale(model), .001)
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    settings.set("convert-back-units", False)
    groups = defaultdict(list)
    doors = model.by_type("IfcDoor")
    for entity in doors:
        b = bounds(model,entity,settings)
        groups[(b[1],b[4],b[2],b[5])].append((b,entity.Name))
    print(path.stem, "doors",len(doors),"groups",len(groups))
    for yz, row in sorted(groups.items()):
        # Each containment run has two outer doors and two flanking the cross aisle.
        assert len(row) == 4
        (_, (a,n1), (b,n2), _) = sorted(row)
        width = b[0] - a[3]
        assert a[3] < b[0]
        print(path.stem, n1, n2, "Y/Z spans",yz,"inner X",a[3],b[0],
              "gap mm",width,"outer X span",b[3]-a[0])
        flags = [passes(a,b,t) for t in [0,1080,1081,1200]]
        print("Minimums 0, 1080, 1081, 1200 mm pass:",flags)
        # Tests on in-memory copies only. Translate the second panel as a control.
        for delta,expect in [(119,False),(120,True)]:
            moved=b.copy()
            moved[0]+=delta
            moved[3]+=delta
            assert passes(a,moved,1200) == expect
        assert np.isclose(width,1080) and flags == [True,True,False,False]
    cross_checks(model,settings,path.stem)
    return len(groups)

if __name__ == "__main__":
    counts = [inspect(Path(p)) for p in sys.argv[1:]]
    assert counts == [2,1], counts
    print("PASS: three static door pairs, two models. All boundary controls passed.")
