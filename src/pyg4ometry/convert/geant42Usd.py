try:
    from pxr import Usd, UsdGeom, Gf, Sdf, G4
except ImportError:
    UsdGeomMesh = object

import numpy as _np

def geant4Reg2UsdStage(greg,
                       stage = None,
                       ureg = None) :

    if not stage :
        stage = Usd.Stage.CreateInMemory()
    primpath = "/"

    # print("geant4Reg2UsdStage",primpath)

    geant4Logical2Usd(greg.worldVolume, primpath, stage, ureg)

    return stage

def geant4Logical2Usd(glogical,
                      primpath,
                      stage,
                      ureg = None) :

    # logical path
    path_logical = primpath+glogical.name

    # print("geant4Logical2Usd", glogical, path_logical)

    # create usd logical
    ulogical = G4.Logical.Define(stage, path_logical)

    # check registry
    if ureg :
        ulogical_path = ureg.findLogicalVolume(glogical.name)
        if ulogical_path is not None:
            ulogical.GetPrim().GetReferences().AddInternalReference(ulogical_path)
            return ulogical

    # create usd logical solid
    geant4Solid2Usd(glogical.solid, path_logical+"/", stage, ureg)
    ulogical.GetPrim().GetAttribute("solidprim").Set(glogical.solid.name)

    # create usd daugters
    daughterNames = []
    for daughter in glogical.daughterVolumes :
        geant4Physical2Usd(daughter,path_logical+"/",stage, ureg)
        daughterNames.append(daughter.name)
    ulogical.GetPrim().GetAttribute("daughters").Set(daughterNames)

    # add to registry
    if ureg :
        ureg.addLogicalVolume(glogical.name, ulogical)

def geant4Assembly2Usd(assembly, primpath, stage) :
    pass
    # print("geant4Assembly2Usd", assembly, primpath)

def geant4Physical2Usd(gphysical,
                       primpath,
                       stage,
                       ureg = None) :

    # physical path
    path_physical = primpath+gphysical.name

    # print("geant4Physical2Usd", gphysical, path_physical)

    # create usd placement
    uphysical = G4.Placement.Define(stage, path_physical)

    # set position and rotation
    uphysical.GetTranslationAttr().Set(tuple(gphysical.position.eval()))
    uphysical.GetRotationAttr().Set(tuple(gphysical.rotation.eval()))

    # logical volume corresponding to this logical
    geant4Logical2Usd(gphysical.logicalVolume, path_physical+"/", stage, ureg)

    # update
    uphysical.Update()

def geant4Solid2Usd(gsolid,
                    primpath,
                    stage,
                    ureg = None) :
    # print("geant4Solid2Usd", gsolid, primpath)

    # if not stored in registry, create usd object
    if gsolid.type == "Box":
        usolid = geant4Box2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "Tubs":
        usolid = geant4Tubs2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "Cons":
        usolid = geant4Cons2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "Orb" :
        usolid = geant4Orb2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "Union":
        usolid =geant4Union2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "Subtraction" :
        usolid = geant4Subtraction2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "Intersection" :
        usolid = geant4Intersection2Usd(gsolid, primpath, stage, ureg)
    elif gsolid.type == "MultiUnion" :
        usolid = geant4MultiUnion2Usd(gsolid, primpath, stage, ureg)
    else :
        print("Solid not found")

    return usolid

def geant4Box2Usd(gbox,
                  primpath,
                  stage,
                  ureg = None) :
    # print("geant4Box2Usd", gbox, primpath)

    # solid path
    path_solid = primpath+gbox.name

    # create box
    ubox = G4.Box.Define(stage,path_solid)

    # check registry
    if ureg :
        ubox_path = ureg.findSolid(gbox.name)
        if ubox_path is not None:
            ubox.GetPrim().GetReferences().AddInternalReference(ubox_path)
            return ubox

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gbox.lunit)

    # update parameters
    ubox.GetXAttr().Set(gbox.pX.eval()*lunit/2.)
    ubox.GetYAttr().Set(gbox.pY.eval()*lunit/2.)
    ubox.GetZAttr().Set(gbox.pZ.eval()*lunit/2.)

    # update
    ubox.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gbox.name, ubox)

    return ubox

def geant4Tubs2Usd(gtubs,
                   primpath,
                   stage,
                   ureg = None) :
    # print("geant4Tubs2Usb", gtubs, primpath)

    # solid path
    path_solid = primpath+gtubs.name

    # create tubs
    utubs = G4.Tubs.Define(stage,path_solid)

    # check registry
    if ureg :
        utubs_path = ureg.findSolid(gtubs.name)
        if utubs_path is not None:
            utubs.GetPrim().GetReferences().AddInternalReference(utubs_path)
            return utubs

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gtubs.lunit)
    aunit = _Units.unit(gtubs.aunit)

    # update parameters
    utubs.GetRMinAttr().Set(gtubs.pRMin.eval()*lunit)
    utubs.GetRMaxAttr().Set(gtubs.pRMax.eval()*lunit)
    utubs.GetZAttr().Set(gtubs.pDz.eval()*lunit/2)
    utubs.GetSPhiAttr().Set(gtubs.pSPhi.eval()*aunit)
    utubs.GetDPhiAttr().Set(gtubs.pDPhi.eval()*aunit)
    utubs.GetNsliceAttr().Set(gtubs.nslice)

    # update
    utubs.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gtubs.name, utubs)

    return utubs

def geant4Cons2Usd(gcons,
                   primpath,
                   stage,
                   ureg = None) :
    # print("geant4Tubs2Usb", gtubs, primpath)

    # solid path
    path_solid = primpath+gcons.name

    # create tubs
    ucons = G4.Cons.Define(stage,path_solid)

    # check registry
    if ureg :
        ucons_path = ureg.findSolid(gcons.name)
        if ucons_path is not None:
            ucons.GetPrim().GetReferences().AddInternalReference(ucons_path)
            return ucons

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gcons.lunit)
    aunit = _Units.unit(gcons.aunit)

    # update parameters
    ucons.GetRMin1Attr().Set(gcons.pRmin1.eval()*lunit)
    ucons.GetRMax1Attr().Set(gcons.pRmax1.eval()*lunit)
    ucons.GetRMin2Attr().Set(gcons.pRmin2.eval()*lunit)
    ucons.GetRMax2Attr().Set(gcons.pRmax2.eval()*lunit)
    ucons.GetZAttr().Set(gcons.pDz.eval()*lunit/2)
    ucons.GetSPhiAttr().Set(gcons.pSPhi.eval()*aunit)
    ucons.GetDPhiAttr().Set(gcons.pDPhi.eval()*aunit)
    ucons.GetNsliceAttr().Set(gcons.nslice)

    # update
    ucons.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gcons.name, ucons)

    return ucons

def geant4Orb2Usd(gorb,
                  primpath,
                  stage,
                  ureg = None) :
    # print("geant4Tubs2Usb", gtubs, primpath)

    # solid path
    path_solid = primpath+gorb.name

    # create tubs
    uorb = G4.Orb.Define(stage,path_solid)

    # check registry
    if ureg :
        uorb_path = ureg.findSolid(gorb.name)
        if uorb_path is not None:
            uorb.GetPrim().GetReferences().AddInternalReference(uorb_path)
            return uorb

    # units
    from ..gdml import Units as _Units
    lunit = _Units.unit(gorb.lunit)

    # update parameters
    uorb.GetRMaxAttr().Set(gorb.pRMax.eval()*lunit)
    uorb.GetNsliceThetaAttr().Set(gorb.nstack)
    uorb.GetNslicePhiAttr().Set(gorb.nslice)

    # update
    uorb.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gorb.name, uorb)

    return uorb

def geant4Union2Usd(gunion,
                    primpath,
                    stage,
                    ureg = None):
    # print("geant4Union2Usd", gunion, primpath)

    # solid path
    path_solid = primpath+gunion.name

    # create union
    uunion = G4.Union.Define(stage, path_solid)

    # check registry
    if ureg :
        uunion_path = ureg.findSolid(gunion.name)
        if uunion_path is not None:
            uunion.GetPrim().GetReferences().AddInternalReference(uunion_path)
            return uunion

    # solid1
    usolid1 = geant4Solid2Usd(gunion.obj1, path_solid+"/", stage, ureg)

    # solid2 which is displaced
    udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid2")
    geant4Solid2Usd(gunion.obj2, path_solid+"/solid2/", stage, ureg)

    # set displacement and rotation of displaced
    tra = tuple(gunion.tra2[1].eval())
    rot = tuple([r/_np.pi*180 for r in gunion.tra2[0].eval()])
    udisplaced.GetTranslationAttr().Set(tra)
    udisplaced.GetRotationAttr().Set(rot)
    udisplaced.Update()

    # create output mesh
    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")

    # make dependents invisible
    UsdGeom.Imageable(udisplaced).MakeInvisible()
    UsdGeom.Imageable(usolid1).MakeInvisible()

    # set variables
    uunion.GetSolid1primAttr().Set(gunion.obj1.name)
    uunion.GetSolid2primAttr().Set("solid2")
    uunion.GetSolid3primAttr().Set("result")

    uunion.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gunion.name, uunion)

    return uunion

def geant4Subtraction2Usd(gsubtr,
                          primpath,
                          stage,
                          ureg = None):
    # print("geant4Subtraction2Usd", gsubtr, primpath)

    # solid path
    path_solid = primpath+gsubtr.name

    # create union
    usubtr = G4.Subtraction.Define(stage, path_solid)

    # check registry
    if ureg :
        usubtr_path = ureg.findSolid(gsubtr.name)
        if usubtr_path is not None:
            usubtr.GetPrim().GetReferences().AddInternalReference(usubtr_path)
            return usubtr
    # solid1
    usolid1 = geant4Solid2Usd(gsubtr.obj1, path_solid+"/", stage, ureg)

    # solid2 which is displaced
    udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid2")
    geant4Solid2Usd(gsubtr.obj2, path_solid+"/solid2/", stage, ureg)

    # set displacement and rotation of displaced
    tra = tuple(gsubtr.tra2[1].eval())
    rot = tuple([r/_np.pi*180 for r in gsubtr.tra2[0].eval()])
    udisplaced.GetTranslationAttr().Set(tra)
    udisplaced.GetRotationAttr().Set(rot)
    udisplaced.Update()

    # make dependents invisible
    UsdGeom.Imageable(udisplaced).MakeInvisible()
    UsdGeom.Imageable(usolid1).MakeInvisible()

    # set variables
    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")
    usubtr.GetSolid1primAttr().Set(gsubtr.obj1.name)
    usubtr.GetSolid2primAttr().Set("solid2")
    usubtr.GetSolid3primAttr().Set("result")

    usubtr.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gsubtr.name, usubtr)

    return usubtr

def geant4Intersection2Usd(ginter,
                           primpath,
                           stage,
                           ureg = None):
    # print("geant4Intersection2Usd", ginter, primpath)

    # solid path
    path_solid = primpath+ginter.name

    # create interseciton
    uinter = G4.Intersection.Define(stage, path_solid)

    # check registry
    if ureg :
        uinter_path = ureg.findSolid(ginter.name)
        if uinter_path is not None:
            uinter.GetPrim().GetReferences().AddInternalReference(uinter_path)
            return uinter

    # solid1
    usolid1 = geant4Solid2Usd(ginter.obj1, path_solid+"/", stage, ureg)

    # solid2 which is displaced
    udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid2")
    geant4Solid2Usd(ginter.obj2, path_solid+"/solid2/", stage, ureg)

    # set displacement and rotation of displaced
    tra = tuple(ginter.tra2[1].eval())
    rot = tuple([r/_np.pi*180 for r in ginter.tra2[0].eval()])
    udisplaced.GetTranslationAttr().Set(tra)
    udisplaced.GetRotationAttr().Set(rot)
    udisplaced.Update()

    # make dependents invisible
    UsdGeom.Imageable(udisplaced).MakeInvisible()
    UsdGeom.Imageable(usolid1).MakeInvisible()

    # set variables
    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")
    uinter.GetSolid1primAttr().Set(ginter.obj1.name)
    uinter.GetSolid2primAttr().Set("solid2")
    uinter.GetSolid3primAttr().Set("result")

    uinter.Update()

    # add to registry
    if ureg :
        ureg.addSolid(ginter.name, uinter)

    return uinter

def geant4MultiUnion2Usd(gmultiu,
                         primpath,
                         stage,
                         ureg = None):
    # print("geant4MultiUnion2Usd", gmultiu, primpath)

    # solid path
    path_solid = primpath+gmultiu.name

    # create multiunion
    umultiu = G4.MultiUnion.Define(stage, path_solid)

    # check registry
    if ureg :
        umultiu_path = ureg.findSolid(gmultiu.name)
        if umultiu_path is not None:
            umultiu.GetPrim().GetReferences().AddInternalReference(umultiu_path)
            return umultiu

    # loop over dependents
    dependentNames = []
    for i, (s, t) in enumerate(zip(gmultiu.objects, gmultiu.transformations)) :
        udisplaced = G4.DisplacedSolid.Define(stage, path_solid+"/solid"+str(i))
        geant4Solid2Usd(s, path_solid+"/solid"+str(i)+"/", stage, ureg)

        # set displacement and rotation of displaced
        tra = tuple(t[1].eval())
        rot = tuple([r / _np.pi * 180 for r in t[0].eval()])
        udisplaced.GetTranslationAttr().Set(tra)
        udisplaced.GetRotationAttr().Set(rot)
        udisplaced.Update()

        # make dependents invisible
        UsdGeom.Imageable(udisplaced).MakeInvisible() # set invisible

        dependentNames.append("solid"+str(i))

    result = UsdGeom.Mesh.Define(stage, path_solid+"/result")
    umultiu.GetSolidprimsAttr().Set(dependentNames)
    umultiu.GetSolid3primAttr().Set("result")

    umultiu.Update()

    # add to registry
    if ureg :
        ureg.addSolid(gmultiu.name, umultiu)

    return umultiu
