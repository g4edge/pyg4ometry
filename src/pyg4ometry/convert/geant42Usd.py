try:
    from pxr import Usd, Gf, Sdf, G4
except ImportError:
    UsdGeomMesh = object

def geant4Reg2UsdStage(greg, stage = None) :

    if not stage :
        stage = Usd.Stage.CreateInMemory()
    primpath = "/"

    print("geant4Reg2UsdStage",primpath)

    geant4Logical2Usd(greg.worldVolume, primpath, stage)

    return stage

def geant4Logical2Usd(glogical, primpath, stage) :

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

def geant4Physical2Usd(gphysical, primpath, stage) :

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

def geant4Solid2Usd(gsolid, primpath, stage) :
    print("geant4Solid2Usd", gsolid, primpath)

    if gsolid.type == "Box":
        geant4Box2Usd(gsolid, primpath, stage)
    elif gsolid.type == "Tubs":
        geant4Tubs2Usd(gsolid, primpath, stage)
    else :
        print("Solid not found")

def geant4Box2Usd(gbox, primpath, stage) :
    print("geant4Box2Usd", gbox, primpath)

    # solid path
    path_solid = primpath+gbox.name

    # create box
    ubox = G4.Box.Define(stage,path_solid)

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gbox.lunit)

    # update parameters
    ubox.GetXAttr().Set(gbox.pX.eval()*lunit)
    ubox.GetYAttr().Set(gbox.pY.eval()*lunit)
    ubox.GetZAttr().Set(gbox.pZ.eval()*lunit)

    # update
    ubox.Update()

def geant4Tubs2Usd(gtubs, primpath, stage) :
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