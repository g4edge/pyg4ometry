import functools

import pytest
from test_SolidVolumeAnalytic import cases

import pyg4ometry.geant4 as g4


@functools.cache
def _mesh(name):
    # Each solid is meshed once and shared between the checks below.
    return cases[name][0](g4.Registry()).mesh()


# CGAL booleans require closed, outward oriented triangle meshes without self intersections.
checks = {
    "closed": lambda m: m.isClosed(),
    "triangle": lambda m: m.isTriangleMesh(),
    "outward": lambda m: m.isOutwardOriented(),
    "not_self_intersecting": lambda m: not m.doesSelfIntersect(),
}


@pytest.mark.parametrize("check", checks)
@pytest.mark.parametrize("name", cases)
def test_solid_mesh_valid(name, check):
    assert checks[check](_mesh(name))
