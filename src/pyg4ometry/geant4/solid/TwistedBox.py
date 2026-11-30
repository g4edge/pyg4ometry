from ... import config as _config

from .SolidBase import SolidBase as _SolidBase

from .TwistedSolid import TwistedSolid as _TwistedSolid
from .TwoVector import TwoVector as _TwoVector

import numpy as _np
import logging as _log

_log = _log.getLogger(__name__)


class TwistedBox(_SolidBase, _TwistedSolid):
    """
    Constructs a box that is twisted though angle twisted angle

    :param name:         of the solid
    :type name:          str
    :param twistedangle: twist angle, must be less than pi/2
    :type twistedangle:  float, Constant, Quantity, Variable, Expression
    :param pDx:          length in x
    :type pDx:           float, Constant, Quantity, Variable, Expression
    :param pDy:          length in y
    :type pDy:           float, Constant, Quantity, Variable, Expression
    :param pDz:          length in z
    :type pDz:           float, Constant, Quantity, Variable, Expression
    :param refine:       number of steps to iteratively smoothen the mesh by doubling the number of vertices at every step
    :type refine:        int
    :param registry:     for storing solid
    :type registry:      Registry
    :param lunit:        length unit (nm,um,mm,m,km) for solid
    :type lunit:         str
    :param aunit:        angle unit (rad,deg) for solid
    :type aunit:         str
    :param nstack:       Not written
    :type nstack:        int
    """

    def __init__(
        self,
        name,
        twistedangle,
        pDx,
        pDy,
        pDz,
        registry,
        lunit="mm",
        aunit="rad",
        nstack=None,
        refine=0,
        addRegistry=True,
    ):
        super().__init__(name, "TwistedBox", registry)

        self.twistedAngle = twistedangle
        self.pDx = pDx
        self.pDy = pDy
        self.pDz = pDz
        self.lunit = lunit
        self.aunit = aunit
        self.nstack = nstack if nstack else _config.SolidDefaults.TwistedBox.nstack
        self.refine = refine

        self.dependents = []

        self.varNames = ["twistedAngle", "pDx", "pDy", "pDz"]
        self.varUnits = ["aunit", "lunit", "lunit", "lunit"]

        self.checkParameters()

        if addRegistry:
            registry.addSolid(self)

    def __repr__(self):
        return f"Twisted Box : {self.name} {self.twistedAngle} {self.pDx} {self.pDy} {self.pDz}"

    def __str__(self):
        return f"Twisted Box : name={self.name} twistedAngle={self.twistedAngle} dx={self.pDx} dy={self.pDy} dz={self.pDz}"

    def checkParameters(self):
        if self.evaluateParameterWithUnits("twistedAngle") > _np.pi:
            msg = "Twisted Angle must be less than 0.5*pi"
            raise ValueError(msg)

    def mesh(self):
        _log.debug("twistedbox.mesh> mesh")

        from ...gdml import Units as _Units

        luval = _Units.unit(self.lunit)
        auval = _Units.unit(self.aunit)

        twistedAngle = self.evaluateParameter(self.twistedAngle) * auval
        pDx = self.evaluateParameter(self.pDx) / 2.0 * luval
        pDy = self.evaluateParameter(self.pDy) / 2.0 * luval
        pDz = self.evaluateParameter(self.pDz) / 2.0 * luval

        # A twisted box is a twisted trd with equal lower and upper faces.
        p1 = _TwoVector(-pDx, -pDy)
        p2 = _TwoVector(pDx, -pDy)
        p3 = _TwoVector(pDx, pDy)
        p4 = _TwoVector(-pDx, pDy)
        m = self._makeLayers(p1, p2, p3, p4, p1, p2, p3, p4, pDz, twistedAngle, self.nstack)

        return self._meshFromLayers(m, self.nstack)
