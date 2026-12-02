from ... import config as _config

from .SolidBase import SolidBase as _SolidBase
from .TwistedSolid import TwistedSolid as _TwistedSolid
from .TwoVector import TwoVector as _TwoVector

import logging as _log
import numpy as _np

# from memory_profiler import profile as _profile

_log = _log.getLogger(__name__)


class TwistedTrap(_SolidBase, _TwistedSolid):
    """
    Constructs a general trapezoid with a twist around one axis.

    :param name:          of the solid
    :type name:           str
    :param twistedAngle:  angle of twist (<90 deg)
    :type twistedSngle:   float, Constant, Quantity, Variable, Expression
    :param pDz:           length along z
    :type pDz:            float, Constant, Quantity, Variable, Expression
    :param pDx1:          length along x of the side at y=-pDy1/2
    :type pDx1:           float, Constant, Quantity, Variable, Expression
    :param pDx2:          length along x of the side at y=+pDy1/2
    :type pDx2:           float, Constant, Quantity, Variable, Expression
    :param pTheta:        polar angle of the line joining the centres of the faces at -/+pDz/2
    :type pTheta:         float, Constant, Quantity, Variable, Expression
    :param pPhi:          azimuthal angle of the line joining the centres of the faces at -/+pDz/2
    :type pPhi:           float, Constant, Quantity, Variable, Expression
    :param pDy1:          length at -pDz/2
    :type pDy1:           float, Constant, Quantity, Variable, Expression
    :param pDy2:          length at +pDz/2
    :type pDy2:           float, Constant, Quantity, Variable, Expression
    :param pDx3:          length of the side at y=-pDy2 of the face at +pDz/2
    :type pDx3:           float, Constant, Quantity, Variable, Expression
    :param pDx4:          length of the side at y=+pDy2 of the face at +pDz/2
    :type pDx4:           float, Constant, Quantity, Variable, Expression
    :param pAlp:          angle wrt the y axi from the centre of the side
    :type pAlp:           float, Constant, Quantity, Variable, Expression
    :param registry:     for storing solid
    :type registry:      Registry
    :param lunit:        length unit (nm,um,mm,m,km) for solid
    :type lunit:         str
    :param aunit:        angle unit (rad,deg) for solid
    :type aunit:         str
    """

    def __init__(
        self,
        name,
        twistedAngle,
        pDz,
        pTheta,
        pDPhi,
        pDy1,
        pDx1,
        pDx2,
        pDy2,
        pDx3,
        pDx4,
        pAlp,
        registry,
        lunit="mm",
        aunit="rad",
        nstack=None,
        addRegistry=True,
    ):
        super().__init__(name, "TwistedTrap", registry)

        self.twistedAngle = twistedAngle
        self.pDz = pDz
        self.pTheta = pTheta
        self.pDPhi = pDPhi
        self.pDy1 = pDy1
        self.pDx1 = pDx1
        self.pDx2 = pDx2
        self.pDy2 = pDy2
        self.pDx3 = pDx3
        self.pDx4 = pDx4
        self.pAlp = pAlp
        self.lunit = lunit
        self.aunit = aunit
        self.nstack = nstack if nstack else _config.SolidDefaults.TwistedTrap.nstack

        self.dependents = []

        self.varNames = [
            "twistedAngle",
            "pDz",
            "pTheta",
            "pDPhi",
            "pDy1",
            "pDx1",
            "pDx2",
            "pDy2",
            "pDx3",
            "pDx4",
            "pAlp",
        ]
        self.varUnits = [
            "aunit",
            "lunit",
            "aunit",
            "aunit",
            "lunit",
            "lunit",
            "lunit",
            "lunit",
            "lunit",
            "lunit",
            "aunit",
        ]

        self.checkParameters()

        if addRegistry:
            registry.addSolid(self)

    def checkParameters(self):
        if self.evaluateParameterWithUnits("twistedAngle") > _np.pi:
            msg = "Twisted Angle must be less than 0.5*pi"
            raise ValueError(msg)

    def __repr__(self):
        return f"Twisted Trap : {self.name} {self.twistedAngle} {self.pDz}"

    def __str__(self):
        return f"Twisted Trap : name={self.name} twistedAngle={self.twistedAngle} dz={self.pDz}"

    # @_profile
    def mesh(self):
        _log.debug("twistedtrap.pycsgmesh> antlr")

        from ...gdml import Units as _Units

        luval = _Units.unit(self.lunit)
        auval = _Units.unit(self.aunit)

        twistedAngle = self.evaluateParameter(self.twistedAngle) * auval
        pDz = self.evaluateParameter(self.pDz) / 2.0 * luval
        pTheta = self.evaluateParameter(self.pTheta) * auval
        pDPhi = self.evaluateParameter(self.pDPhi) * auval
        pDy1 = self.evaluateParameter(self.pDy1) / 2.0 * luval
        pDx1 = self.evaluateParameter(self.pDx1) / 2.0 * luval
        pDx2 = self.evaluateParameter(self.pDx2) / 2.0 * luval
        pDy2 = self.evaluateParameter(self.pDy2) / 2.0 * luval
        pDx3 = self.evaluateParameter(self.pDx3) / 2.0 * luval
        pDx4 = self.evaluateParameter(self.pDx4) / 2.0 * luval
        pAlp = self.evaluateParameter(self.pAlp) * auval

        _log.debug("twistedtrap.pycsgmesh> mesh")
        # Corners as in G4Trap, with the sides sheared in x by y tan(alpha).
        tAlp = float(_np.tan(pAlp))
        pl1 = _TwoVector(-pDy1 * tAlp - pDx1, -pDy1)
        pl2 = _TwoVector(-pDy1 * tAlp + pDx1, -pDy1)
        pl3 = _TwoVector(pDy1 * tAlp + pDx2, pDy1)
        pl4 = _TwoVector(pDy1 * tAlp - pDx2, pDy1)

        pu1 = _TwoVector(-pDy2 * tAlp - pDx3, -pDy2)
        pu2 = _TwoVector(-pDy2 * tAlp + pDx3, -pDy2)
        pu3 = _TwoVector(pDy2 * tAlp + pDx4, pDy2)
        pu4 = _TwoVector(pDy2 * tAlp - pDx4, pDy2)

        # Centre of the face at +pDz, on the line at polar angle theta and azimuth phi.
        r = float(pDz * _np.tan(pTheta))
        centre = _TwoVector(r * float(_np.cos(pDPhi)), r * float(_np.sin(pDPhi)))

        m = self._makeLayers(
            pl1,
            pl2,
            pl3,
            pl4,
            pu1,
            pu2,
            pu3,
            pu4,
            pDz,
            twistedAngle,
            self.nstack,
            centre,
        )

        return self._meshFromLayers(m, self.nstack)
