try:
    from pxr import Usd, UsdGeom, Gf, Sdf, G4
except ImportError:
    UsdGeomMesh = object

import numpy as _np

def geant4Reg2UsdStage(greg,
                       stage = None) :

    if not stage :
        stage = Usd.Stage.CreateInMemory()
    primpath = "/"

    print("geant4Reg2UsdStage",primpath)

    geant4Logical2Usd(greg.worldVolume, primpath, stage)

    return stage

def geant4Logical2Usd(glogical,
                      primpath,
                      stage) :

    # logical path
    path_logical = primpath+glogical.name
    print("geant4Logical2Usd", glogical, path_logical)

    # create usd logical
    ulogical = G4.Logical.Define(stage, path_logical)

    # create usd logical solid
    geant4Solid2Usd(glogical.solid, path_logical+"/", stage)
    ulogical.GetPrim().GetAttribute("solidprim").Set(glogical.solid.name)

    # create usd daugters
    daughterNames = []
    for daughter in glogical.daughterVolumes :
        geant4Physical2Usd(daughter,path_logical+"/",stage)
        daughterNames.append(daughter.name)
    ulogical.GetPrim().GetAttribute("daughters").Set(daughterNames)

def geant4Assembly2Usd(assembly, primpath, stage) :
    print("geant4Assembly2Usd", assembly, primpath)

def geant4Physical2Usd(gphysical,
                       primpath,
                       stage) :

    # physical path
    path_physical = primpath+gphysical.name

    print("geant4Physical2Usd", gphysical, path_physical)

    # create usd placement
    uphysical = G4.Placement.Define(stage, path_physical)

    # set position and rotation
    uphysical.GetTranslationAttr().Set(tuple(gphysical.position.eval()))
    uphysical.GetRotationAttr().Set(tuple(gphysical.rotation.eval()))

    # logical volume corresponding to this logical
    geant4Logical2Usd(gphysical.logicalVolume, path_physical+"/", stage)

    # update
    uphysical.Update()

def geant4Solid2Usd(gsolid,
                    primpath, stage) :
    print("geant4Solid2Usd", gsolid, primpath)

    if gsolid.type == "Box":
        geant4Box2Usd(gsolid, primpath, stage)
    elif gsolid.type == "Tubs":
        geant4Tubs2Usd(gsolid, primpath, stage)
    elif gsolid.type == "Union":
        geant4Union2Usd(gsolid, primpath, stage)
    elif gsolid.type == "Subtraction" :
        geant4Subtraction2Usd(gsolid, primpath, stage)
    elif gsolid.type == "Intersection" :
        geant4Intersection2Usd(gsolid, primpath, stage)
    else :
        print("Solid not found")

def geant4Box2Usd(gbox,
                  primpath,
                  stage) :
    print("geant4Box2Usd", gbox, primpath)

    # solid path
    path_solid = primpath+gbox.name

    # create box
    ubox = G4.Box.Define(stage,path_solid)

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gbox.lunit)

    # update parameters
    ubox.GetXAttr().Set(gbox.pX.eval()*lunit/2.)
    ubox.GetYAttr().Set(gbox.pY.eval()*lunit/2.)
    ubox.GetZAttr().Set(gbox.pZ.eval()*lunit/2.)

    # update
    ubox.Update()

def geant4Tubs2Usd(gtubs,
                   primpath,
                   stage) :
    print("geant4Tubs2Usb", gtubs, primpath)

    # solid path
    path_solid = primpath+gtubs.name

    # create tubs
    utubs = G4.Tubs.Define(stage,path_solid)

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gbox.lunit)
    aunit = _Units.unit(gtubs.aunit)

    # update parameters
    utubs.GetRMinAttr().Set(gtubs.pRMin.eval()*lunit)
    utubs.GetRMaxAttr().Set(gtubs.pRMax.eval()*lunit)
    utubs.GetZAttr().Set(gtubs.pDz.eval()*lunit)
    utubs.GetSPhiAttr().Set(gtubs.pSPhi.eval()*aunit)
    utubs.GetDPhiAttr().Set(gtubs.pDPhi.eval()*aunit)
    utubs.GetNsliceAttr().Set(gtubs.nslice)

    # update
    utubs.Update()

def geant4Union2Usd(gunion,
                    primpath,
                    stage):
    print("geant4Union2Usd", gunion, primpath)

    # solid path
    path_solid = primpath+gunion.name

    # create union
    uunion = G4.Union.Define(stage, path_solid)

    # solid1
    geant4Solid2Usd(gunion.obj1, path_solid+"/", stage)

    # solid2 which is displaced
    udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid2")
    geant4Solid2Usd(gunion.obj2, path_solid+"/solid2/", stage)

    # set displacement and rotation of displaced
    tra = tuple(gunion.tra2[1].eval())
    rot = tuple([r/_np.pi*180 for r in gunion.tra2[0].eval()])
    udisplaced.GetTranslationAttr().Set(tra)
    udisplaced.GetRotationAttr().Set(rot)
    udisplaced.Update()

    # create output mesh
    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")

    # set variables
    uunion.GetSolid1primAttr().Set(gunion.obj1.name)
    uunion.GetSolid2primAttr().Set("solid2")
    uunion.GetSolid3primAttr().Set("result")

    uunion.Update()

def geant4Subtraction2Usd(gsubtr,
                          primpath,
                          stage):
    print("geant4Subtraction2Usd", gsubtr, primpath)

    # solid path
    path_solid = primpath+gsubtr.name

    # create union
    usubtr = G4.Subtraction.Define(stage, path_solid)

    # solid1
    geant4Solid2Usd(gsubtr.obj1, path_solid+"/", stage)

    # solid2 which is displaced
    udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid2")
    geant4Solid2Usd(gsubtr.obj2, path_solid+"/solid2/", stage)

    # set displacement and rotation of displaced
    tra = tuple(gsubtr.tra2[1].eval())
    rot = tuple([r/_np.pi*180 for r in gsubtr.tra2[0].eval()])
    udisplaced.GetTranslationAttr().Set(tra)
    udisplaced.GetRotationAttr().Set(rot)
    udisplaced.Update()

    # set variables
    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")
    usubtr.GetSolid1primAttr().Set(gsubtr.obj1.name)
    usubtr.GetSolid2primAttr().Set("solid2")
    usubtr.GetSolid3primAttr().Set("result")

    usubtr.Update()

def geant4Intersection2Usd(ginter,
                           primpath,
                           stage):
    print("geant4Intersection2Usd", ginter, primpath)

    # solid path
    path_solid = primpath+ginter.name

    # create interseciton
    uinter = G4.Intersection.Define(stage, path_solid)

    # solid1
    geant4Solid2Usd(ginter.obj1, path_solid+"/", stage)

    # solid2 which is displaced
    udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid2")
    geant4Solid2Usd(ginter.obj2, path_solid+"/solid2/", stage)

    # set displacement and rotation of displaced
    tra = tuple(ginter.tra2[1].eval())
    rot = tuple([r/_np.pi*180 for r in ginter.tra2[0].eval()])
    udisplaced.GetTranslationAttr().Set(tra)
    udisplaced.GetRotationAttr().Set(rot)
    udisplaced.Update()

    # set variables
    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")
    uinter.GetSolid1primAttr().Set(ginter.obj1.name)
    uinter.GetSolid2primAttr().Set("solid2")
    uinter.GetSolid3primAttr().Set("result")

    uinter.Update()