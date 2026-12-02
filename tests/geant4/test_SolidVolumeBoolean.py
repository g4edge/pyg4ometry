import numpy as np
import pytest
from test_SolidVolumeAnalytic import cases

import pyg4ometry.geant4 as g4
from pyg4ometry.geant4 import solid as s

# Relative tolerance for identities between meshes, which hold up to floating point error.
identity = 1e-6
# An arbitrary rotation, in rad, so that the solid is not aligned with the box faces.
rot = [0.3, -0.5, 0.7]


def _build(name):
    # Returns the registry, the solid, its analytic volume in mm^3, its tolerance and the
    # radius in mm of a sphere about the origin that contains it.
    build, volume, rtol = cases[name]
    reg = g4.Registry()
    solid = build(reg)
    verts = np.array(solid.mesh().toVerticesAndPolygons()[0])
    return reg, solid, volume, rtol, np.linalg.norm(verts, axis=1).max()


def _box(name, half, reg):
    return s.Box(name, 2 * half, 2 * half, 2 * half, reg), (2 * half) ** 3


# The rotated solid fits inside a box of half length radius + margin, so the intersection is
# the solid and the subtraction leaves the box with a solid shaped cavity.
@pytest.mark.parametrize("name", cases)
def test_boolean_intersection_enclosing_box(name):
    reg, solid, volume, rtol, radius = _build(name)
    box, _ = _box("box", radius + 5, reg)
    b = s.Intersection("b", box, solid, [rot, [0, 0, 0]], reg)
    assert b.mesh().volume() == pytest.approx(volume, rel=rtol)


@pytest.mark.parametrize("name", cases)
def test_boolean_subtraction_from_enclosing_box(name):
    reg, solid, volume, rtol, radius = _build(name)
    box, boxVolume = _box("box", radius + 5, reg)
    b = s.Subtraction("b", box, solid, [rot, [0, 0, 0]], reg)
    assert b.mesh().volume() == pytest.approx(boxVolume - volume, abs=rtol * volume)


@pytest.mark.parametrize("name", cases)
def test_boolean_union_enclosing_box(name):
    reg, solid, _, _, radius = _build(name)
    box, boxVolume = _box("box", radius + 5, reg)
    b = s.Union("b", box, solid, [rot, [0, 0, 0]], reg)
    assert b.mesh().volume() == pytest.approx(boxVolume, rel=identity)


# A box placed beyond the containing sphere does not touch the solid.
@pytest.mark.parametrize("name", cases)
def test_boolean_subtraction_disjoint_box(name):
    reg, solid, volume, rtol, radius = _build(name)
    box, _ = _box("box", 5, reg)
    b = s.Subtraction("b", solid, box, [rot, [radius + 10, 0, 0]], reg)
    assert b.mesh().volume() == pytest.approx(volume, rel=rtol)


# A box with a face through the centre of the bounding box cuts the solid in two. It is rotated
# about x only, so the cut face stays in place. The pieces must satisfy
# V(A u B) + V(A n B) = V(A) + V(B) and V(A - B) + V(A n B) = V(A), which hold exactly for the
# meshes regardless of faceting.
@pytest.mark.parametrize("name", cases)
def test_boolean_inclusion_exclusion(name):
    reg, solid, _, _, radius = _build(name)
    verts = np.array(solid.mesh().toVerticesAndPolygons()[0])
    centre = (verts.min(axis=0) + verts.max(axis=0)) / 2
    box, boxVolume = _box("box", 2 * radius, reg)
    tra = [[0.4, 0, 0], list(centre + np.array([2 * radius, 0, 0]))]
    vA = solid.mesh().volume()
    vUnion = s.Union("u", solid, box, tra, reg).mesh().volume()
    vInter = s.Intersection("i", solid, box, tra, reg).mesh().volume()
    vSub = s.Subtraction("d", solid, box, tra, reg).mesh().volume()
    assert vInter > 0
    assert vSub > 0
    assert vUnion + vInter == pytest.approx(vA + boxVolume, rel=identity)
    assert vSub + vInter == pytest.approx(vA, rel=identity)
