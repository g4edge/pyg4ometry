import numpy as np
import pytest

from pyg4ometry import geant4


@pytest.mark.parametrize("scale", [None, [-1, 1, 1]])
def test_pv_extent_matches_placed_mesh(scale, plot_it=False):
    # For a box the extent of the placed solid is exactly the bounds of its placed mesh, so
    # the two must agree for an arbitrary rotation and a reflection.
    reg = geant4.Registry()
    world = geant4.solid.Box("ws", 1000, 1000, 1000, reg)
    worldLV = geant4.LogicalVolume(world, "G4_Galactic", "wl", reg)
    box = geant4.solid.Box("bs", 100, 20, 10, reg)
    boxLV = geant4.LogicalVolume(box, "G4_Cu", "bl", reg)
    pv = geant4.PhysicalVolume(
        [0.3, 0.5, 0.7], [10, 20, 30], boxLV, "bp", worldLV, reg, scale=scale
    )

    verts = np.array(worldLV._getPhysicalDaughterMesh(pv).toVerticesAndPolygons()[0])
    lo, hi = pv.extent()
    
    def plot():
        import matplotlib.pyplot as plt
        f, [ax_xy, ax_xz] = plt.subplots(1, 2, figsize=(10,5))
        ax_xy.plot(verts[:,0], verts[:,1], '.')
        ax_xz.plot(verts[:,0], verts[:,2], '.')
    
        print(verts)
        print(lo, hi)
        ax_xy.axvline(lo[0], c='r', alpha=0.5)
        ax_xy.axvline(hi[0], c='r', alpha=0.5)
        ax_xy.axhline(lo[1], c='r', alpha=0.5)
        ax_xy.axhline(hi[1], c='r', alpha=0.5)
        ax_xy.set_xlabel("X (mm)")
        ax_xy.set_ylabel("Y (mm)")
        
        ax_xz.axvline(lo[0], c='r', alpha=0.5)
        ax_xz.axvline(hi[0], c='r', alpha=0.5)
        ax_xz.axhline(lo[2], c='r', alpha=0.5)
        ax_xz.axhline(hi[2], c='r', alpha=0.5)
        ax_xz.set_xlabel("X (mm)")
        ax_xz.set_ylabel("Z (mm)")

    if plot_it:
        plot()
    
    assert lo == pytest.approx(verts.min(axis=0))
    assert hi == pytest.approx(verts.max(axis=0))
