import sys
from pathlib import Path

import pyg4ometry.usd as _usd
import pyg4ometry.convert as _convert
import pytest

from pxr import Usd, UsdGeom, Gf, Sdf, G4

geant4_dir = Path(__file__).resolve().parent/"../geant4"

sys.path.append(geant4_dir)

import T001_Box
import T002_Tubs
import T004_Cons
import T009_Orb
import T028_Union
import T029_Subtraction
import T030_Intersection
import T031_MultiUnion
import T101_physical_logical

pytestmark = pytest.mark.xfail(run=True, strict=False, reason="requires USD G4")

def test_USD_T001_Box(tmptestdir, testdata):
    t = T001_Box.Test(vis=False,interactive=False,
                      writeNISTMaterials=False,
                      outputPath=tmptestdir,
                      refFilePath=testdata["gdml/T001_Box.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T001_Box.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T002_Tubs(tmptestdir, testdata):
    t = T002_Tubs.Test(vis=False,
                       writeNISTMaterials=False,
                       outputPath=tmptestdir,
                       refFilePath=testdata["gdml/T002_Tubs.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T002_Tubs.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T004_Cons(tmptestdir, testdata):
    t = T004_Cons.Test(vis=False,
                       writeNISTMaterials=False,
                       outputPath=tmptestdir,
                       refFilePath=testdata["gdml/T004_Cons.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T004_Cons.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T009_Orb(tmptestdir, testdata):
    t = T009_Orb.Test(vis=False,
                      writeNISTMaterials=False,
                      outputPath=tmptestdir,
                      refFilePath=testdata["gdml/T009_Orb.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T009_Orb.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()


def test_USD_T028_Union(tmptestdir, testdata):
    t = T028_Union.Test(vis=False,interactive=False,
                        writeNISTMaterials=False,
                        outputPath=tmptestdir,
                        refFilePath=testdata["gdml/T028_Union.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T028_Union.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T029_Subtraction(tmptestdir, testdata):
    t = T029_Subtraction.Test(vis=False,interactive=False,
                              writeNISTMaterials=False,
                              outputPath=tmptestdir,
                              refFilePath=testdata["gdml/T029_Subtraction.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T029_Subtraction.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T030_Intersection(tmptestdir, testdata):
    t = T030_Intersection.Test(vis=False,interactive=False,
                               writeNISTMaterials=False,
                               outputPath=tmptestdir,
                               refFilePath=testdata["gdml/T030_Intersection.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T030_Intersection.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T031_MultiUnion(tmptestdir, testdata):
    t = T031_MultiUnion.Test(vis=False,interactive=False,
                             writeNISTMaterials=False,
                             outputPath=tmptestdir,
                             refFilePath=testdata["gdml/T031_MultiUnion.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T031_MultiUnion.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()

def test_USD_T101_physical_logical(tmptestdir, testdata):
    t = T101_physical_logical.Test(vis=False,
                                   interactive=False,
                                   outputPath=tmptestdir,
                                   refFilePath=testdata["gdml/T101_physical_logical.gdml"])
    r = t['logicalVolume'].registry
    ureg = _usd.Registry()
    stage = Usd.Stage.CreateNew("T101_physical_logical.usda")
    s = _convert.geant4Reg2UsdStage(r, stage = stage, ureg = ureg)
    s.Save()
