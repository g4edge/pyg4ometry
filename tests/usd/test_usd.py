import sys
from pathlib import Path

import pyg4ometry.convert as _convert
import pytest

geant4_dir = Path(__file__).resolve().parent/"../geant4"

sys.path.append(geant4_dir)

import T001_Box
import T002_Tubs
import T028_Union
import T029_Subtraction
import T030_Intersection
import T031_MultiUnion

pytestmark = pytest.mark.xfail(run=True, strict=False, reason="requires USD G4")

def test_USD_T001_Box(tmptestdir, testdata):
    t = T001_Box.Test(vis=False,interactive=False,
                      writeNISTMaterials=False,
                      outputPath=tmptestdir,
                      refFilePath=testdata["gdml/T001_Box.gdml"])
    r = t['logicalVolume'].registry
    s = _convert.geant4Reg2FlukaReg(r)

def test_USD_T002_Tubs(tmptestdir, testdata):
    t = T002_Tubs.Test(vis=False,
                       writeNISTMaterials=False,
                       outputPath=tmptestdir,
                       refFilePath=testdata["gdml/T002_Tubs.gdml"])
    r = t['logicalVolume'].registry
    s = _convert.geant4Reg2FlukaReg(r)

def test_USD_T028_Union(tmptestdir, testdata):
    t = T028_Union.Test(vis=False,interactive=False,
                        writeNISTMaterials=False,
                        outputPath=tmptestdir,
                        refFilePath=testdata["gdml/T028_Union.gdml"])
    r = t['logicalVolume'].registry
    s = _convert.geant4Reg2FlukaReg(r)

def test_USD_T029_Subtraction(tmptestdir, testdata):
    t = T029_Subtraction.Test(vis=False,interactive=False,
                              writeNISTMaterials=False,
                              outputPath=tmptestdir,
                              refFilePath=testdata["gdml/T029_Subtraction.gdml"])
    r = t['logicalVolume'].registry
    s = _convert.geant4Reg2FlukaReg(r)

def test_USD_T030_Intersection(tmptestdir, testdata):
    t = T030_Intersection.Test(vis=False,interactive=False,
                               writeNISTMaterials=False,
                               outputPath=tmptestdir,
                               refFilePath=testdata["gdml/T030_Intersection.gdml"])
    r = t['logicalVolume'].registry
    s = _convert.geant4Reg2FlukaReg(r)

def test_USD_T031_MultiUnion(tmptestdir, testdata):
    t = T031_MultiUnion.Test(vis=False,interactive=False,
                             writeNISTMaterials=False,
                             outputPath=tmptestdir,
                             refFilePath=testdata["gdml/T031_MultiUnion.gdml"])
    r = t['logicalVolume'].registry
    s = _convert.geant4Reg2FlukaReg(r)