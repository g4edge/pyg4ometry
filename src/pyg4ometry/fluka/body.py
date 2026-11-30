"""Set of classes for FLUKA bodies."""

__all__ = [
    "ARB",
    "BOX",
    "ELL",
    "PLA",
    "QUA",
    "RAW",
    "RCC",
    "REC",
    "RPP",
    "SPH",
    "TRC",
    "WED",
    "XCC",
    "XEC",
    "XYP",
    "XZP",
    "YCC",
    "YEC",
    "YZP",
    "ZCC",
    "ZEC",
]

from math import degrees
from contextlib import contextmanager
from copy import deepcopy
import logging
from itertools import chain
import textwrap as _textwrap

import numpy as np
import vtk

from . import vis
from .vector import Three
from . import vector
from .directive import Transform
from .. import transformation as trans
from .. import geant4 as g4
from .. import exceptions
from ..meshutils import MeshShrink

from .. import config as _config

if _config.meshing == _config.meshingType.pycsg:
    from ..pycsg.core import CSG as _CSG
    from ..pycsg.geom import Vector as _Vector
    from ..pycsg.geom import Vertex as _Vertex
    from ..pycsg.geom import Polygon as _Polygon
elif _config.meshing == _config.meshingType.cgal_sm:
    from ..pycgal.core import CSG as _CSG
    from ..pycgal.geom import Vector as _Vector
    from ..pycgal.geom import Vertex as _Vertex
    from ..pycgal.geom import Polygon as _Polygon


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

_DEFAULT_INFINITY = 50000000
INFINITY = _DEFAULT_INFINITY
LENGTH_SAFETY = 1e-6


@contextmanager
def infinity(inf):
    """Use this to temporarily modify INFINITY, with it resetting back
    to the default once the block has exited.  INFINITY is used
    throughout the bodies to approximate the infinite size of infinity
    (elliptical) cylinders, half spaces, and quadrics.

    :param inf: the value to temporarily set INFINITY to."""
    global INFINITY
    INFINITY = inf
    try:
        yield inf
    finally:
        INFINITY = _DEFAULT_INFINITY


class BodyMixin(vis.ViewableMixin):
    """
    Base class representing a body as defined in FLUKA
    """

    def addToRegistry(self, flukaregistry):
        if flukaregistry is not None:
            flukaregistry.addBody(self)

    def tbxyz(self):
        return trans.matrix2tbxyz(self.rotation())

    # in the per body _withLengthSafety methods below, factor =
    # -1*LENGTH_SAFETY should make the body small in
    # _withLengthSafety, and +LENGTH_SAFETY must make the body
    # bigger.  i.e. NEGATIVE means shrink and POSITIVE means expand.
    def safetyExpanded(self, reg=None):
        return self._withLengthSafety(LENGTH_SAFETY, reg)

    def safetyShrunk(self, reg=None):
        return self._withLengthSafety(-LENGTH_SAFETY, reg)

    def _setTransform(self, transform):
        if transform is None:  # identity transform
            return Transform()
        return transform

    def _aabbToScaleFactor(self, aabb):
        #  if no aabb then just use the global constant.
        if aabb is None:
            return INFINITY
        else:
            # This should be used as a FULL LENGTH.
            return np.sqrt(aabb.size.x**2 + aabb.size.y**2 + aabb.size.z**2) * 1.1

    def _aabb_to_offset(self, aabb):
        if aabb is None:
            offset = Three(0, 0, 0)
        elif aabb is not None:
            offset = aabb.centre
        else:
            msg = f"Unknown type of aabb {aabb}"
            raise TypeError(msg)
        return offset

    def mesh(self, aabb=None):
        mesh = self.geant4Solid(g4.Registry(), aabb=aabb).mesh()
        axis, angle = trans.tbxyz2axisangle(self.tbxyz())
        mesh.rotate(axis, -degrees(angle))
        mesh.translate(self.centre(aabb=aabb))
        return mesh


class _HalfSpaceMixin(BodyMixin):
    # Base class for XYP, XZP, YZP.
    def rotation(self):
        return self.transform.leftMultiplyRotation(np.identity(3))

    def geant4Solid(self, registry, aabb=None):
        boxsize = self._boxFullSize(aabb)
        return g4.solid.Box(self.name, boxsize, boxsize, boxsize, registry)

    def _boxFullSize(self, aabb):
        if aabb is None:
            return INFINITY
        else:
            # Should be used as a full length.  This is a very sensitive
            # value.  The solid minimisation step will be harmed resulting
            # in faulty meshes/GDML if this is incorrectly set.
            return max(aabb.size * 10.1 * np.sqrt(3))

    def _halfspaceFreeStringHelper(self, coordinate):
        typename = type(self).__name__
        return f"{typename} {self.name} {coordinate}"

    def pointOnPlaneClosestToPoint(self, point):
        """Get point on plane which is closest to point not on the plane."""
        normal, pointOnPlane = self.toPlane()
        return vector.pointOnPlaneClosestToPoint(normal, pointOnPlane, point)

    def centre(self, aabb=None):
        normal, pointOnPlane = self.toPlane()
        referencePoint = pointOnPlane
        try:  # Try using the centre of the extent as a reference point
            referencePoint = aabb.centre
        except AttributeError:
            pass

        # Get point on plane closest to the reference point
        closestPointOnFace = self.pointOnPlaneClosestToPoint(referencePoint)
        # Use reference point and normal to shift the box backwards by
        # half the box size.
        shiftedCentre = closestPointOnFace - normal * 0.5 * self._boxFullSize(aabb)

        return shiftedCentre

    def _toPlaneHelper(self, normal, point):
        normal = Three(self.transform.leftMultiplyRotation(normal))
        point = self.transform.leftMultiplyVector(point)
        point = vector.pointOnPlaneClosestToPoint(normal, point, [0, 0, 0])
        normal = normal / np.linalg.norm(normal)
        return normal, point

    def toTransformedPLA(self, name=None, flukaregistry=None):
        normal, point = self.toPlane()
        name = self.name if name is None else name
        return PLA(name, normal, point, flukaregistry=flukaregistry)


class _InfiniteCylinderMixin(BodyMixin):
    # Base class for XCC, YCC, ZCC.
    def geant4Solid(self, registry, aabb=None):
        exp = self.transform.netExpansion()
        scale = self._aabbToScaleFactor(aabb)
        return g4.solid.Tubs(
            self.name,
            0.0,
            exp * self.radius,
            scale * exp,
            0.0,
            2 * np.pi,
            registry,
            lunit="mm",
        )

    def _infCylinderFreestringHelper(self, coord1, coord2, coord3):
        typename = type(self).__name__
        return f"{typename} {self.name} {coord1} {coord2} {coord3}"


class _ShiftableCylinderMixin:
    def _shiftInfiniteCylinderCentre(self, aabb, initialDirection, initialCentre):
        transformedDirection = self.transform.leftMultiplyRotation(initialDirection)
        transformedCentre = self.transform.leftMultiplyVector(initialCentre)
        # Shift the ZEC along its infinite axis to the point closest
        # to the aabb centre.
        shiftedCentre = vector.pointOnLineClosestToPoint(
            aabb.centre, transformedCentre, transformedDirection
        )

        return Three(shiftedCentre)


class RPP(BodyMixin):
    """
    Rectangular Parallelepiped

    :param name: of body
    :type name: str
    :param xmin: lower x coordinate of RPP
    :type xmin: float
    :param xmax: upper x coordinate of RPP
    :type xmax: float
    :param ymin: lower y coordinate of RPP
    :type ymin: float
    :param ymax: upper y coordinate of RPP
    :type ymax: float
    :param zmin: lower z coordinate of RPP
    :type zmin: float
    :param zmax: upper z coordinate of RPP)
    :type zmax: float
    """

    def __init__(
        self,
        name,
        xmin,
        xmax,
        ymin,
        ymax,
        zmin,
        zmax,
        transform=None,
        flukaregistry=None,
        addRegistry=True,
        comment="",
    ):
        self.name = name
        self.lower = Three([xmin, ymin, zmin])
        self.upper = Three([xmax, ymax, zmax])

        self.transform = self._setTransform(transform)

        self.comment = comment

        if not all([xmin < xmax, ymin < ymax, zmin < zmax]):
            msg = "Each of the xmin, ymin, zmin must be smaller than the corresponding xmax, ymax, zmax."
            raise ValueError(msg)

        if addRegistry and flukaregistry:
            self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(0.5 * (self.lower + self.upper))

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.identity(3))

    def lengths(self):
        return self.upper - self.lower

    def geant4Solid(self, reg, aabb=None):
        v = self.transform.netExpansion() * (self.upper - self.lower)
        return g4.solid.Box(self.name, v.x, v.y, v.z, reg, lunit="mm")

    def __repr__(self):
        l = self.lower
        u = self.upper
        return f"<RPP: {self.name}, x0={l.x}, x1={u.x}, y0={l.y}, y1={u.y}, z0={l.z}, z1={u.z}>"

    def _withLengthSafety(self, safety, reg):
        lower = self.lower - Three(safety, safety, safety)
        upper = self.upper + Three(safety, safety, safety)
        return RPP(
            self.name,
            lower.x,
            upper.x,
            lower.y,
            upper.y,
            lower.z,
            upper.z,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"RPP {self.name} {self.lower[0]!s} {self.upper[0]!s} {self.lower[1]!s} {self.upper[1]!s} {self.lower[2]!s} {self.upper[2]!s}"
        )

    def hash(self):
        return (
            hash(
                (
                    "RPP",
                    self.lower[0],
                    self.lower[1],
                    self.lower[2],
                    self.upper[0],
                    self.upper[1],
                    self.upper[2],
                )
            )
            ^ self.transform.hash()
        )

    def _transform(self, rotation=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation=[0, 0, 0]):
        """
        Transform (rotate and translate) body

        :param rotation: rotation matrix(3,3) to apply to body
        :type scale: np.array
        :param translation: translation matrix(3) to apply to body
        :type scale: np.array
        """

        # RPP -> BOX
        rotation = np.array(rotation)
        translation = np.array(translation)

        if np.array_equal(rotation, np.eye(rotation.shape[0])):
            if np.array_equal(translation, np.array([0, 0, 0])):
                return self
            else:
                return RPP(
                    self.name,
                    self.lower[0] + translation[0],
                    self.upper[0] + translation[0],
                    self.lower[1] + translation[1],
                    self.upper[1] + translation[1],
                    self.lower[2] + translation[2],
                    self.upper[2] + translation[2],
                )
        else:

            v = np.array([self.lower[0], self.lower[1], self.lower[2]])
            hx = np.array([self.upper[0] - self.lower[0], 0, 0])
            hy = np.array([0, self.upper[1] - self.lower[1], 0])
            hz = np.array([0, 0, self.upper[2] - self.lower[2]])

            hxp = rotation @ hx
            hyp = rotation @ hy
            hzp = rotation @ hz

            v = rotation @ v + translation

            return BOX(self.name, v, hxp, hyp, hzp)

    def _centreTranslation(self):
        """
        Translation to centre body on origin
        """

        return -(self.lower + self.upper) / 2.0

    def _axisAlignRotation(self):
        """
        Rotation matrix to axis align body
        """

        return np.eye(3)

    def _scale(self, scale):
        """
        Scale the body

        :param scale: scale to apply to body
        :type scale: float
        """
        self.lower = self.lower * scale
        self.upper = self.upper * scale


class BOX(BodyMixin):
    """
    General Rectangular Parallelepiped

    :param name: of body
    :type name: str
    :param vertex: position [x, y, z] of one of the corners.
    :type vertex: list
    :param edge1: vector [x, y, z] denoting the first side of the box.
    :type edge1: list
    :param edge2: vector [x, y, z] denoting the second side of the box.
    :type edge2: list
    :param edge3: vector [x, y, z] denoting the second side of the box.
    :type edge3: list
    """

    def __init__(
        self,
        name,
        vertex,
        edge1,
        edge2,
        edge3,
        transform=None,
        flukaregistry=None,
        addRegistry=True,
        comment="",
    ):
        self.name = name
        self.vertex = Three(vertex)
        self.edge1 = Three(edge1)
        self.edge2 = Three(edge2)
        self.edge3 = Three(edge3)

        self.transform = self._setTransform(transform)

        self.comment = comment

        _raiseIfNotAllMutuallyPerpendicular(
            self.edge1, self.edge2, self.edge3, "Edges are not all mutally orthogonal."
        )

        if addRegistry and flukaregistry:
            self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(
            self.vertex + 0.5 * (self.edge1 + self.edge2 + self.edge3)
        )

    def rotation(self):
        # Local x, y and z map to the edge directions. The third axis is taken from the cross
        # product so the matrix is a proper rotation even if the edges are left-handed, which
        # is fine as the box is symmetric.
        u1 = self.edge1.unit()
        u2 = self.edge2.unit()
        rotation = np.column_stack([u1, u2, np.cross(u1, u2)])
        return self.transform.leftMultiplyRotation(rotation)

    def lengths(self):
        n = np.linalg.norm
        return Three(n(self.edge1), n(self.edge2), n(self.edge3))

    def geant4Solid(self, greg, aabb=None):
        exp = self.transform.netExpansion()
        return g4.solid.Box(
            self.name,
            exp * self.edge1.length(),
            exp * self.edge2.length(),
            exp * self.edge3.length(),
            greg,
            lunit="mm",
        )

    def __repr__(self):
        return f"<BOX: {self.name}, v={list(self.vertex)}, e1={list(self.edge1)}, e2={list(self.edge2)}, e3={list(self.edge3)}>"

    def _withLengthSafety(self, safety, reg):
        u1 = self.edge1.unit()
        u2 = self.edge2.unit()
        u3 = self.edge3.unit()
        new_vertex = self.vertex - (u1 + u2 + u3) * safety
        return BOX(
            self.name,
            new_vertex,
            self.edge1 + 2 * safety * u1,
            self.edge2 + 2 * safety * u2,
            self.edge3 + 2 * safety * u3,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        param_string = _iterablesToFreeString(self.vertex, self.edge1, self.edge2, self.edge3)
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        # return prefix + f"BOX {self.name} {param_string}"
        return (
            prefix
            + f"BOX {self.name} {_iterablesToFreeString(self.vertex, self.edge1)}\n {_iterablesToFreeString(self.edge2, self.edge3)}"
        )

    def hash(self):
        return (
            hash(
                (
                    "BOX",
                    self.vertex[0],
                    self.vertex[1],
                    self.vertex[2],
                    self.edge1[0],
                    self.edge1[1],
                    self.edge1[2],
                    self.edge2[0],
                    self.edge2[1],
                    self.edge2[2],
                    self.edge3[0],
                    self.edge3[1],
                    self.edge3[2],
                )
            )
            ^ self.transform.hash()
        )

    def _transform(self, rotation=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation=[0, 0, 0]):
        """
        Transform (rotate and translate) body

        :param rotation: rotation matrix(3,3) to apply to body
        :type scale: np.array
        :param translation: translation matrix(3) to apply to body
        :type scale: np.array
        """

        # BOX -> BOX
        rotation = np.array(rotation)
        translation = np.array(translation)

        vp = rotation @ self.vertex + translation
        hxp = rotation @ self.edge1
        hyp = rotation @ self.edge2
        hzp = rotation @ self.edge3

        return BOX(self.name, vp, hxp, hyp, hzp)

    def _centreTranslation(self):
        """
        Translation to centre body on origin
        """

        return -(self.vertex + (self.edge1 + self.edge2 + self.edge3) / 2.0)

    def _axisAlignRotation(self):
        """
        Rotation matrix to axis align body
        """

        hxnorm = self.edge1 / np.linalg.norm(self.edge1)
        hynorm = self.edge2 / np.linalg.norm(self.edge2)
        hznorm = self.edge3 / np.linalg.norm(self.edge3)

        h = np.vstack([hxnorm, hynorm, hznorm]).T
        hp = np.vstack([[1, 0, 0], [0, 1, 0], [0, 0, 1]]).T

        R = hp @ h.T

        return R

    def _scale(self, scale):
        """
        Scale the body

        :param scale: scale to apply to body
        :type scale: float
        """

        self.vertex = self.vertex * scale
        self.edge1 = self.edge1 * scale
        self.edge2 = self.edge2 * scale
        self.edge3 = self.edge3 * scale


class SPH(BodyMixin):
    """
    Sphere

    :param name: of body
    :type name: str
    :param point: position [x, y, z] of the centre of the sphere.
    :type point: list
    :param radius: radius of the sphere.
    :type radius: float
    """

    def __init__(self, name, point, radius, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.point = Three(point)
        self.radius = radius

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(self.point)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.identity(3))

    def geant4Solid(self, reg, aabb=None):
        return g4.solid.Orb(self.name, self.transform.netExpansion() * self.radius, reg, lunit="mm")

    def __repr__(self):
        return f"<SPH: {self.name}, point={list(self.point)}, r={self.radius}>"

    def _withLengthSafety(self, safety, reg):
        return SPH(
            self.name,
            self.point,
            self.radius + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + f"SPH {self.name} {_iterablesToFreeString(self.point)} {self.radius}"

    def hash(self):
        return (
            hash(("SPH", self.point[0], self.point[1], self.point[2], self.radius))
            ^ self.transform.hash()
        )

    def _transform(self, rotation=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation=[0, 0, 0]):
        """
        Transform (rotate and translate) body

        :param rotation: rotation matrix(3,3) to apply to body
        :type scale: np.array
        :param translation: translation matrix(3) to apply to body
        :type scale: np.array
        """

        # SPH -> SPH
        rotation = np.array(rotation)
        translation = np.array(translation)

        return SPH(self.name, self.point + translation, self.radius)

    def _centreTranslation(self):
        """
        Translation to centre body on origin
        """

        return -self.point

    def _axisAlignRotation(self):
        """
        Rotation matrix to axis align body
        """

        return np.eyes(3)

    def _scale(self, scale):
        """
        Scale the body

        :param scale: scale to apply to body
        :type scale: float
        """
        self.radius = self.radius * scale


class RCC(BodyMixin):
    """
    Right Circular Cylinder

    :param name: of body
    :type name: str
    :param vertex: position [x, y, z] of one of the faces of the cylinder.
    :type vertex: list
    :param edge1: vector [x, y, z] denoting the direction along the \
    length of the cylinder.
    :type edge1: list
    :param edge2: radius of the cylinder face.
    :type edge2: float
    """

    def __init__(
        self,
        name,
        face,
        direction,
        radius,
        transform=None,
        flukaregistry=None,
        comment="",
    ):
        self.name = name
        self.face = Three(face)
        self.direction = Three(direction)
        self.radius = radius

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(self.face + 0.5 * self.direction)

    def rotation(self):
        initial = [0, 0, 1]
        final = self.direction
        rotation = trans.matrix_from(initial, final)
        return self.transform.leftMultiplyRotation(rotation)

    def geant4Solid(self, reg, aabb=None):
        exp = self.transform.netExpansion()
        return g4.solid.Tubs(
            self.name,
            0.0,
            exp * self.radius,
            exp * self.direction.length(),
            0.0,
            2 * np.pi,
            reg,
            lunit="mm",
        )

    def __repr__(self):
        f = list(self.face)
        d = list(self.direction)
        return f"<RCC: {self.name}, face={f}, dir={d}, r={self.radius}>"

    def _withLengthSafety(self, safety, reg):
        unit = self.direction.unit()
        face = self.face - safety * unit
        # Apply double safety to the direction to account for the fact
        # that the face has been shifted by a single amount of
        # safety in the direction of the direction vector.
        direction = self.direction + 2 * safety * unit
        return RCC(
            self.name,
            face,
            direction,
            self.radius + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"RCC {self.name} {_iterablesToFreeString(self.face)} \n {_iterablesToFreeString(self.direction)} {self.radius!s}"
        )

    def hash(self):
        return (
            hash(
                (
                    "RCC",
                    self.face[0],
                    self.face[1],
                    self.face[2],
                    self.direction[0],
                    self.direction[1],
                    self.direction[2],
                    self.radius,
                )
            )
            ^ self.transform.hash()
        )

    def _transform(self, rotation=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation=[0, 0, 0]):
        """
        Transform (rotate and translate) body

        :param rotation: rotation matrix(3,3) to apply to body
        :type scale: np.array
        :param translation: translation matrix(3) to apply to body
        :type scale: np.array
        """

        # RCC -> RCC
        rotation = np.array(rotation)
        translation = np.array(translation)

        vp = rotation @ self.face + translation
        hp = rotation @ self.direction

        return RCC(self.name, vp, hp, self.radius)

    def _centreTranslation(self):
        """
        Translation to centre body on origin
        """

        return -(self.face + self.direction / 2.0)

    def _axisAlignRotation(self):
        """
        Rotation matrix to axis align body
        """

        dir_zaxis = np.array([0, 0, 1])
        dir_norm = self.direction / np.linalg.norm(self.direction)

        angle = np.arccos(float(dir_zaxis @ dir_norm))
        axis = np.cross(dir_norm, dir_zaxis)

        if np.array_equal(dir_norm, np.array([0, 0, 1])):
            return np.eye(3)

        return trans.axisangle2matrix(axis, angle)

    def _scale(self, scale):
        """
        Scale the body

        :param scale: scale to apply to body
        :type scale: float
        """

        self.face = self.face * scale
        self.direction = self.direction * scale
        self.radius = self.radius * scale


class REC(BodyMixin):
    """
    Right Elliptical Cylinder

    :param name: of body
    :type name: str
    :param vertex: position [x, y, z] of one of the faces of the cylinder.
    :type vertex: list
    :param semiminor: vector [x, y, z] denoting the direction along the \
    semiminor axis of the ellipse.
    :type semiminor: list
    :param semimajor: vector [x, y, z] denoting the direction along the \
    semimajor axis of the ellipse.
    :type semimajor: list

    """

    def __init__(
        self,
        name,
        face,
        direction,
        semiminor,
        semimajor,
        transform=None,
        flukaregistry=None,
        comment="",
    ):
        self.name = name
        self.face = Three(face)
        self.direction = Three(direction)
        self.semiminor = Three(semiminor)
        self.semimajor = Three(semimajor)

        self.transform = self._setTransform(transform)

        self.comment = comment

        _raiseIfNotAllMutuallyPerpendicular(
            self.direction,
            self.semiminor,
            semimajor,
            ("Direction, semiminor, and semimajor are not all mutually perpendicular."),
        )

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(self.face + 0.5 * self.direction)

    def rotation(self):
        initial_direction = [0, 0, 1]
        initial_semiminor = [1, 0, 0]

        final_direction = self.direction
        final_semiminor = self.semiminor
        rotation = trans.two_fold_orientation(
            initial_direction, final_direction, initial_semiminor, final_semiminor
        )
        return self.transform.leftMultiplyRotation(rotation)

    def geant4Solid(self, reg, aabb=None):
        exp = self.transform.netExpansion()
        return g4.solid.EllipticalTube(
            self.name,
            # EllipticalTube takes semi-axes and a half-length.
            exp * self.semiminor.length(),
            exp * self.semimajor.length(),
            0.5 * exp * self.direction.length(),
            reg,
            lunit="mm",
        )

    def __repr__(self):
        return f"<REC: {self.name}, face={list(self.face)}, dir={list(self.direction)}, semimin={list(self.semiminor)}, semimaj={list(self.semimajor)}>"

    def _withLengthSafety(self, safety, reg):
        direction_unit = self.direction.unit()
        face = self.face - safety * direction_unit
        # Apply double safety to the direction for the same reason as RCC.
        direction = self.direction + 2 * safety * direction_unit
        semiminor = self.semiminor + safety * self.semiminor.unit()
        semimajor = self.semimajor + safety * self.semimajor.unit()

        return REC(
            self.name,
            face,
            direction,
            semiminor,
            semimajor,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"

        recstringlines = _textwrap.wrap(
            f"REC {self.name} {_iterablesToFreeString(self.face, self.direction, self.semiminor, self.semimajor)}"
        )
        recstring = ""
        for l in recstringlines[0:-1]:
            recstring += l + "\n"
        recstring += recstringlines[-1]
        return prefix + recstring

    def flukaFreeStringOld(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"REC {self.name} {_iterablesToFreeString(self.face, self.direction, self.semiminor, self.semimajor)}"
        )

    def hash(self):
        return (
            hash(
                (
                    "REC",
                    self.direction[0],
                    self.direction[1],
                    self.direction[2],
                    self.semiminor[0],
                    self.semiminor[1],
                    self.semiminor[2],
                    self.semimajor[0],
                    self.semimajor[1],
                    self.semimajor[2],
                )
            )
            ^ self.transform.hash()
        )

    def _transform(self, rotation=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation=[0, 0, 0]):
        """
        Transform (rotate and translate) body

        :param rotation: rotation matrix(3,3) to apply to body
        :type scale: np.array
        :param translation: translation matrix(3) to apply to body
        :type scale: np.array
        """

        # REC -> REC
        rotation = np.array(rotation)
        translation = np.array(translation)

        vp = rotation @ self.face + translation
        hp = rotation @ self.direction
        r1 = rotation @ self.semiminor
        r2 = rotation @ self.semimajor

        return RCC(self.name, vp, hp, r1, r2)

    def _centreTranslation(self):
        """
         Translation to centre body on origin
         """

        return -(self.face + self.direction / 2.0)

    def _axisAlignRotation(self):
        """
        Rotation matrix to axis align body
        """

        hnorm = self.direction / np.linalg.norm(self.direction)
        r1norm = self.semiminor / np.linalg.norm(self.semiminor)
        r2norm = self.semiminor / np.linalg.norm(self.semiminor)

        h = np.vstack([r1norm, r2norm, hnorm]).T
        hp = np.vstack([[1, 0, 0], [0, 1, 0], [0, 0, 1]]).T

        R = hp @ h.T

        return R

    def _scale(self, scale):
        """
        Scale the body

        :param scale: scale to apply to body
        :type scale: float
        """

        self.face = self.face * scale
        self.direction = self.direction * scale
        self.semiminor = self.semiminor * scale
        self.semimajor = self.semimajor * scale


class TRC(BodyMixin):
    """
    Truncated Right-angled Cone

    :param name: of body
    :type name: str
    :param major_centre: vector [x, y, z] position of the centre of the \
    larger face.
    :type major_centre: list
    :param direction: vector [x, y, z] pointing from the larger face \
    to the smaller face.
    :type direction: list
    :param major_radius: radius of the larger face.
    :type major_radius: float
    :param minor_radius: radius of the smaller face.
    :type minor_radius: float
    """

    def __init__(
        self,
        name,
        major_centre,
        direction,
        major_radius,
        minor_radius,
        transform=None,
        flukaregistry=None,
        comment="",
    ):
        self.name = name
        self.major_centre = Three(major_centre)
        self.direction = Three(direction)
        self.major_radius = major_radius
        self.minor_radius = minor_radius

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(self.major_centre + 0.5 * self.direction)

    def rotation(self):
        # We choose in the as_gdml_solid method to place the major at
        # -z, and the major at +z:
        rotation = trans.matrix_from([0, 0, 1], self.direction)
        return self.transform.leftMultiplyRotation(rotation)

    def geant4Solid(self, registry, aabb=None):
        # The first face of g4.Cons is located at -z, and the
        # second at +z.  Here choose to put the major face at -z.
        exp = self.transform.netExpansion()
        return g4.solid.Cons(
            self.name,
            0.0,
            exp * self.major_radius,
            0.0,
            exp * self.minor_radius,
            exp * self.direction.length(),
            0.0,
            2 * np.pi,
            registry,
            lunit="mm",
        )

    def __repr__(self):
        return f"<TRC: {self.name}, major={list(self.major_centre)} direction={list(self.direction)} rmaj={self.major_radius}, rmin={self.minor_radius}>"

    def _withLengthSafety(self, safety, reg):
        unit = self.direction.unit()
        major_centre = self.major_centre - safety * unit
        # Apply double safety for the same reason as we did with the RCC.
        direction = self.direction + 2 * safety * unit
        return TRC(
            self.name,
            major_centre,
            direction,
            self.major_radius + safety,
            self.minor_radius + safety,
            transform=self.transform,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"TRC {self.name} {_iterablesToFreeString(self.major_centre, self.direction)} {self.major_radius} {self.minor_radius}"
        )

    def hash(self):
        return (
            hash(
                (
                    "RPP",
                    self.major_centre[0],
                    self.major_centre[1],
                    self.major_centre[2],
                    self.direction[0],
                    self.direction[1],
                    self.direction[2],
                    self.minor_radius,
                    self.major_radius,
                )
            )
            ^ self.transform.hash()
        )


class ELL(BodyMixin):
    """
    Ellipsoid of Revolution

    :param name: of body
    :type name: str
    :param focus1: position [x, y, z] denoting of one of the foci.
    :type focus1: list
    :param focus2: position [x, y, z] denoting the other focus.
    :type focus2: list
    :param length: length of the ellipse axis which the foci lie on.
    :type length: float
    """

    def __init__(
        self,
        name,
        focus1,
        focus2,
        length,
        transform=None,
        flukaregistry=None,
        comment="",
    ):
        self.name = name
        self.focus1 = Three(focus1)
        self.focus2 = Three(focus2)
        self.length = length  # major axis length

        self.transform = self._setTransform(transform)

        self.comment = comment

        # semi-major axis should be greater than the distances to the
        # foci from the centre (aka the linear eccentricity).
        semimajor = 0.5 * self.transform.netExpansion() * self.length
        if semimajor <= self._linearEccentricity():
            msg = "Distance from foci to centre must be smaller than the semi-major axis length."
            raise ValueError(msg)

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(0.5 * (self.focus1 + self.focus2))

    def rotation(self):
        initial = [0, 0, 1]  # major axis pointing along z
        final = self.focus1 - self.focus2
        return self.transform.leftMultiplyRotation(trans.matrix_from(initial, final))

    def _linearEccentricity(self):
        # Distance from centre to one of the foci.  This doesn't use
        # the .centre method as this ought to be independent of
        # location, whereas centre takes into account geometry directives.
        return 0.5 * self.transform.netExpansion() * (self.focus1 - self.focus2).length()

    def _semiminor(self):
        return np.sqrt(
            (0.5 * self.transform.netExpansion() * self.length) ** 2
            - self._linearEccentricity() ** 2
        )

    def geant4Solid(self, greg, aabb=None):
        semiminor = self._semiminor()
        expansion = self.transform.netExpansion()
        return g4.solid.Ellipsoid(
            self.name,
            semiminor,
            semiminor,
            # choose z to be the major.
            0.5 * expansion * self.length,
            # cuts, we don't cut:
            -self.length * expansion,
            self.length * expansion,
            greg,
        )

    def __repr__(self):
        f1 = list(self.focus1)
        f2 = list(self.focus2)
        return f"<ELL: {self.name}, f1={f1}, f2={f2}, length={self.length}>"

    def _withLengthSafety(self, safety, reg):
        centre = (self.focus1 + self.focus2) * 0.5

        # XXX: Dial up the safety so that the semiminor axes are
        # reduced sufficiently as well.  Maybe not ideal.
        ls_length = self.length + 10 * safety

        return ELL(
            self.name,
            self.focus1,
            self.focus2,
            ls_length,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"ELL {self.name} {_iterablesToFreeString(self.focus1, self.focus2)} {self.length}"
        )

    def hash(self):
        return (
            hash(
                (
                    "ELL",
                    self.focus1[0],
                    self.focus1[1],
                    self.focus1[2],
                    self.focus2[0],
                    self.focus2[1],
                    self.focus2[2],
                    self.length,
                )
            )
            ^ self.transform.hash()
        )


class _WED_RAW(BodyMixin):
    # WED and RAW are aliases for one another, so we define it in a
    # single place and then inherit this class to provide the correct
    # type names below.
    def __init__(
        self,
        name,
        vertex,
        edge1,
        edge2,
        edge3,
        transform=None,
        flukaregistry=None,
        comment="",
    ):
        self.name = name
        self.vertex = Three(vertex)
        self.edge1 = Three(edge1)  # direction of the triangular face.
        self.edge2 = Three(edge2)  # direction of the triangular face.
        self.edge3 = Three(edge3)  # direction of length of the prism.

        self.transform = self._setTransform(transform)

        self.comment = comment

        _raiseIfNotAllMutuallyPerpendicular(
            self.edge1,
            self.edge2,
            self.edge3,
            "Edges are not all mutually perpendicular.",
        )
        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        exp = self.transform.netExpansion()
        # need to determine the handedness of the three direction
        # vectors to get the correct vertex to use.
        crossproduct = np.cross(self.edge1, self.edge2)
        if trans.are_parallel(crossproduct, self.edge3):
            centre = self.vertex
        elif trans.are_anti_parallel(crossproduct, self.edge3):
            centre = self.vertex + self.edge3
        else:
            msg = "Unable to determine if parallel or anti-parallel."
            raise ValueError(msg)
        return self.transform.leftMultiplyVector(centre)

    def rotation(self):
        initial1 = [1, 0, 0]  # edge1 starts off pointing in the x-direction.
        initial2 = [0, 1, 0]  # edge3 starts off pointing in the y-direction.
        rotation = trans.two_fold_orientation(
            initial1, self.edge1.unit(), initial2, self.edge2.unit()
        )
        return self.transform.leftMultiplyRotation(rotation)

    def geant4Solid(self, greg, aabb=None):
        exp = self.transform.netExpansion()
        face = [[0, 0], [exp * self.edge1.length(), 0], [0, exp * self.edge2.length()]]

        return g4.solid.ExtrudedSolid(
            self.name,
            face,
            [[0, [0, 0], 1], [exp * self.edge3.length(), [0, 0], 1]],
            registry=greg,
        )

    def __repr__(self):
        return f"<{type(self).__name__}: {self.name}, v={list(self.vertex)}, e1={list(self.edge1)}, e2={list(self.edge2)}, e3={list(self.edge3)}>"

    def _withLengthSafety(self, safety, reg):
        ctor = type(self)  # return WED or RAW, not _WED_RAW.
        u1 = self.edge1.unit()
        u2 = self.edge2.unit()
        u3 = self.edge3.unit()
        new_vertex = self.vertex - (u1 + u2 + u3) * safety
        return ctor(
            self.name,
            new_vertex,
            self.edge1 + 2 * safety * u1,
            self.edge2 + 2 * safety * u2,
            self.edge3 + 2 * safety * u3,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        typename = type(self).__name__
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"{typename} {self.name} {_iterablesToFreeString(self.vertex, self.edge1, self.edge2, self.edge3)}"
        )

    def hash(self):
        return (
            hash(
                (
                    "WED",
                    self.vertex[0],
                    self.vertex[1],
                    self.vertex[2],
                    self.edge1[0],
                    self.edge1[1],
                    self.edge1[2],
                    self.edge2[0],
                    self.edge2[1],
                    self.edge2[2],
                    self.edge3[0],
                    self.edge3[1],
                    self.edge3[2],
                )
            )
            ^ self.transform.hash()
        )


class WED(_WED_RAW):
    """Right Angle Wedge

    :param name: of body
    :type name: str
    :param vertex: position [x, y, z] of one of the the rectangular corners.
    :type vertex: list
    :param edge1: vector [x, y, z] denoting height of the wedge.
    :type edge1: list
    :param edge2: vector [x, y, z] denoting width of the wedge.
    :type edge2: list
    :param edge3: vector [x, y, z] denoting length of the wedge.
    :type edge3: list
    """


class RAW(_WED_RAW):
    __doc__ = WED.__doc__


class ARB(BodyMixin):
    """
    Arbitrary Convex Polyhedron

    :param name: of body
    :type name: str
    :param vertices: Eight vertices which make up the polyhedron as \
    [[x1, y1, z1], [x2, y2, z2], ...].  There must be eight even if \
    only six or seven vertices are needed to make up the polydedron.
    :type vertices: list
    :param facenumbers: The faces of the polyhedron expressed as floats \
    where each digit of the float refers to one of the vertices which makes \
    up that face. Six must always be provided as [1234,8765, ...], even if \
    only four or five faces are needed.  Any unneeded faces must be set to 0 \
    (no less than 4 sides).  Note that the references to the vertices are not \
    zero-counting.  The order of the vertices denoted in the facenumbers must \
    be either all clockwise or all anticlockwise, which if not obeyed \
    will result in erroneous output without warning.
    :type facenumbers: float

    """

    def __init__(
        self,
        name,
        vertices,
        facenumbers,
        transform=None,
        flukaregistry=None,
        comment="",
    ):
        self.name = name
        self.vertices = [Three(v) for v in vertices]
        self.facenumbers = facenumbers

        self.transform = self._setTransform(transform)

        self.comment = comment

        # Checking on the inputs to match FLUKA's behaviour described
        # in the manual.

        # Must always provide 8 vertices.
        if len(self.vertices) != 8:
            msg = "8 vertices must always be supplied, even if not all are used."
            raise ValueError(msg)
        # Must always provide 6 facenumbers.
        if len(self.facenumbers) != 6:
            msg = "6 face numbers must always be supplied, even if not all are used."
            raise ValueError(msg)

        self._nfaces = 6
        # Get the indices of the facenumbers equal to zero and count
        # how many faces we have by counting the number of zeros.
        zeros = []  # zero-counting index here to refer to face numbers...
        for i, facenumber in enumerate(self.facenumbers):
            if facenumber == 0:
                self._nfaces -= 1
                zeros.append(i)
        # Can't have less than 4 faces
        if self._nfaces < 4:
            msg = "Not enough faces provided in arg facenumbers.  Must be 4, 5 or 6."
            raise ValueError(msg)

        # Null-faces must be put as 0.0 in the facenumbers and they
        # must be at the end (i.e. 5 and 6 or 6).

        # TODO reinstate test
        # print(zeros, zeros == [4,5], zeros != [4,5], zeros == [5], zeros != [5])
        # if zeros and (zeros != [4, 5] or zeros != [5]):
        #    msg = "Facenumbers equal to zero to must be at the end of the list."
        #    raise ValueError(msg)

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        return self.transform.leftMultiplyVector(Three([0, 0, 0]))

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.identity(3))

    def _faceNumbersToZeroCountingIndices(self):
        # Convert the facenumbers which are one-indexed to
        # zero-indexed, and also account for the way in which faces
        # with 3 vertices are encoded.  Quotes from the FLUKA manual
        # are copied here to explain some logic.
        zeroCountingIndicesOut = []
        for fn in self.facenumbers:
            # "When the number of the faces is less than 6, the
            # remaining face description(s) must be zero, and must
            # appear at the end of the list."
            if fn == 0.0:
                continue
            fn = str(int(fn))  # Convert 1234.0 to string of integer 1234

            # "If a face has three vertices, the omitted position may
            # be either 0 or a repeat of one of the other vertices."
            fn = fn.replace("0", "")
            if len(set(fn)) != len(fn):
                unique_fn = []
                for n in fn:
                    if n not in unique_fn:
                        unique_fn.append(fn)
                fn = unique_fn

            # Finally we convert back to integers, subtract 1 to make
            # them zero-counding, and append to the list of outputted
            # zero counting indices.
            zeroCountingIndicesOut.append([int(n) - 1 for n in fn])

        return zeroCountingIndicesOut

    def _extent(self):
        vertices, _, _ = self._toVerticesAndPolygons(reverse=False)
        vertices = np.vstack(vertices)
        x = vertices[..., 0]
        y = vertices[..., 1]
        z = vertices[..., 2]
        return vector.AABB([min(x), min(y), min(z)], [max(x), max(y), max(z)])

    def geant4Solid(self, greg, aabb=None):
        verticesAndPolygons = self._getVerticesAndPolygons()
        return self._toTesselatedSolid(verticesAndPolygons, greg, addRegistry=True)

    def _toTesselatedSolid(self, verticesAndPolygons, greg, addRegistry):
        return g4.solid.TessellatedSolid(
            self.name, verticesAndPolygons, greg, addRegistry=addRegistry
        )

    def _getVerticesAndPolygons(self):
        extent = self._extent()
        verticesAndPolygons = self._toVerticesAndPolygons(reverse=False)
        # XXX: This is a fairly hacky but hopefully fairly robust way
        # to deal with arbitrary clockwise/anticlockwise vertex
        # ordering for the ARB input.
        g4reg = g4.Registry()
        tesselatedSolid = self._toTesselatedSolid(verticesAndPolygons, g4reg, addRegistry=False)
        envelopingBox = g4.solid.Box(
            "test_box",
            10 * (extent.size.x),
            10 * (extent.size.y),
            10 * (extent.size.z),
            g4reg,
            addRegistry=False,
        )
        test_union = g4.solid.Union(
            "test_union",
            tesselatedSolid,
            envelopingBox,
            [[0, 0, 0], [0, 0, 0]],
            g4reg,
            addRegistry=False,
        )
        # If a null mesh results from a union, then the input mesh of
        # the ARB must have been malformed, as this is not otherwise possible.
        # Try reversing the vertex order, and return that either way.
        if test_union.mesh().isNull():
            verticesAndPolygons = self._toVerticesAndPolygons(reverse=True)
        return verticesAndPolygons

    def _toVerticesAndPolygons(self, reverse):
        # Apply any expansion to the ARB's vertices.
        exp = self.transform.netExpansion()
        vertices = [exp * v for v in self.vertices]
        facets = self._faceNumbersToZeroCountingIndices()

        if reverse:
            facets = [list(reversed(f)) for f in facets]

        return vertices, facets, len(facets)

    def __repr__(self):
        vs = map(list, self.vertices)
        vstrings = [f"v{i}={v}" for (i, v) in enumerate(vs, 1)]
        vstring = ", ".join(vstrings)
        return f"<ARB: {self.name}, {vstring}, faces={self.facenumbers}>"

    def _withLengthSafety(self, safety, reg):
        arb = ARB(
            self.name,
            self.vertices,
            self.facenumbers,
            transform=self.transform,
            flukaregistry=reg,
        )
        vertices, faces, _ = arb._getVerticesAndPolygons()
        vertices = [np.array(v) for v in vertices]
        facenumbers = []
        for face in faces:
            faceVertices = [_Vertex(vertices[i]) for i in face]
            polygon = _Polygon(faceVertices)
            normal = polygon.plane.normal
            ls = safety * np.array(normal)
            for i in face:
                vertices[i] -= [ls[0], ls[1], ls[2]]
            facenumbers.append([i + 1 for i in face])

        # Convert lists of vertex integers for each face to individual floats
        facenumbersCorrected = []
        for fn in facenumbers:
            facenumbersCorrected.append(float("".join(str(f) for f in fn)))

        return ARB(
            self.name,
            vertices,
            facenumbersCorrected,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        line = []
        line.extend(list(self.vertices[0]))
        line.extend(list(self.vertices[1]))
        line.extend(list(self.vertices[2]))
        line.extend(list(self.vertices[3]))
        line.extend(list(self.vertices[4]))
        line.extend(list(self.vertices[5]))
        line.extend(list(self.vertices[6]))
        line.extend(list(self.vertices[7]))
        itfs = _iterablesToFreeString
        import textwrap

        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"

        arbstringlines = _textwrap.wrap(f"ARB {self.name} " + itfs(line))
        arbstring = ""
        for l in arbstringlines:
            arbstring += l + "\n"
        arbstring += itfs(self.facenumbers)

        return prefix + arbstring[0:-1]

    def flukaFreeStringOld(self):
        line1 = []
        line1.extend(list(self.vertices[0]))
        line1.extend(list(self.vertices[1]))
        line2 = []
        line2.extend(list(self.vertices[2]))
        line2.extend(list(self.vertices[3]))
        line3 = []
        line3.extend(list(self.vertices[4]))
        line3.extend(list(self.vertices[5]))
        line4 = []
        line4.extend(list(self.vertices[6]))
        line4.extend(list(self.vertices[7]))
        itfs = _iterablesToFreeString
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return (
            prefix
            + f"ARB {self.name} {itfs(line1)}\n{itfs(line2)}\n{itfs(line3)}\n{itfs(line4)}\n{itfs(self.facenumbers)}"
        )

    def hash(self):
        # TODO check this is all that is required
        h = hash("ARB")
        for v in self.vertices:
            h ^= hash((v[0], v[1], v[2]))

        h ^= self.transform.hash()


class XYP(_HalfSpaceMixin):
    """
    Infinite half-space delimited by the x-y plane (perpendicular to the z-axis)

    :param name: of body
    :type name: str
    :param z: position of the x-y plane on the z-axis.  All points\
    less than z are considered to be part of this body.
    :type z: float
    """

    def __init__(self, name, z, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.z = z

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def __repr__(self):
        return f"<XYP: {self.name}, z={self.z}>"

    def _withLengthSafety(self, safety, reg):
        return XYP(self.name, self.z + safety, transform=self.transform, flukaregistry=reg)

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + self._halfspaceFreeStringHelper(self.z)

    def hash(self):
        return hash(("ZXP", self.z)) ^ self.transform.hash()

    def toPlane(self):
        return self._toPlaneHelper([0, 0, 1], [0, 0, self.z])


class XZP(_HalfSpaceMixin):
    """
    Infinite half-space delimited by the x-y plane (perpendicular to the y-axis)

    :param name: of body
    :type name: str
    :param y: position of the x-y plane on the y-axis.  All points \
    less than y are considered to be part of this body.
    :type y: float
    """

    def __init__(self, name, y, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.y = y

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def __repr__(self):
        return f"<XZP: {self.name}, y={self.y}>"

    def _withLengthSafety(self, safety, reg):
        return XZP(self.name, self.y + safety, transform=self.transform, flukaregistry=reg)

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + self._halfspaceFreeStringHelper(self.y)

    def hash(self):
        return hash(("XZP", self.y)) ^ self.transform.hash()

    def toPlane(self):
        return self._toPlaneHelper([0, 1, 0], [0, self.y, 0])


class YZP(_HalfSpaceMixin):
    """
    Infinite half-space delimited by the x-y plane (perpendicular to the x-axis)

    :param name: of body
    :type name: str
    :param x: position of the x-y plane on the x-axis.  All points \
    less than x are considered to be part of this body.
    :type x: float

    """

    def __init__(self, name, x, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.x = x

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def __repr__(self):
        return f"<YZP: {self.name}, x={self.x}>"

    def _withLengthSafety(self, safety, reg):
        return YZP(self.name, self.x + safety, transform=self.transform, flukaregistry=reg)

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + self._halfspaceFreeStringHelper(self.x)

    def hash(self):
        return hash(("YZP", self.x)) ^ self.transform.hash()

    def toPlane(self):
        return self._toPlaneHelper([1, 0, 0], [self.x, 0, 0])


class PLA(_HalfSpaceMixin):
    """
    Infinite half-space delimited by the x-y plane (perpendicular to \
    the z-axis) Generic infinite half-space.

    :param name: of body
    :type name: str
    :param normal: position of a point on the plane
    :type point: list
    :param normal: vector perpendicular to the face of the plane, \
    pointing away from the contents of the half space.
    :type normal: list

    """

    def __init__(self, name, normal, point, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.normal = Three(normal)
        self.point = Three(point)

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def rotation(self):
        # Choose the face pointing in the direction of the positive
        # z-axis to make the surface of the half space.
        return self.transform.leftMultiplyRotation(trans.matrix_from([0, 0, 1], self.normal))

    def __repr__(self):
        return f"<PLA: {self.name}, normal={list(self.normal)}, point={list(self.point)}>"

    def _withLengthSafety(self, safety, reg=None):
        norm = self.normal.unit()
        newpoint = self.point + norm * safety
        return PLA(self.name, norm, newpoint, transform=self.transform, flukaregistry=reg)

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + f"PLA {self.name} {_iterablesToFreeString(self.normal, self.point)}"

    def hash(self):
        return (
            hash(
                (
                    "PLA",
                    self.normal[0],
                    self.normal[1],
                    self.normal[2],
                    self.point[0],
                    self.point[1],
                    self.point[2],
                )
            )
            ^ self.transform.hash()
        )

    def toPlane(self):
        return self._toPlaneHelper(self.normal, self.point)


class XCC(_InfiniteCylinderMixin, _ShiftableCylinderMixin):
    """
    Infinite Circular Cylinder parallel to the x-axis

    :param name: of body
    :type name: str
    :param y: position of the centre on the
    :type y: float
    :param z: position of the centre on the
    :type z: float
    :param radius: position of the centre on the
    :type radius: float
    """

    def __init__(self, name, y, z, radius, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.y = y
        self.z = z
        self.radius = radius

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        initialCentre = Three(0, self.y, self.z)
        if aabb is None:
            return initialCentre
        return self._shiftInfiniteCylinderCentre(aabb, [1, 0, 0], initialCentre)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]]))

    def __repr__(self):
        return f"<XCC: {self.name}, y={self.y}, z={self.z}, r={self.radius}>"

    def _withLengthSafety(self, safety, reg=None):
        return XCC(
            self.name,
            self.y,
            self.z,
            self.radius + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + self._infCylinderFreestringHelper(self.y, self.z, self.radius)

    def hash(self):
        return hash(("XCC", self.y, self.z, self.radius)) ^ self.transform.hash()

    def point(self):
        return self.transform.leftMultiplyRotation([0, self.y, self.z])

    def direction(self):
        v = self.transform.leftMultiplyRotation([1, 0, 0])
        return v / np.linalg.norm(v)


class YCC(_InfiniteCylinderMixin, _ShiftableCylinderMixin):
    """
    Infinite Circular Cylinder parallel to the y-axis

    :param name: of body
    :type name: str
    :param z: position of the centre on the
    :type z: float
    :param x: position of the centre on the
    :type x: float
    :param radius: position of the centre on the
    :type radius: float
    """

    def __init__(self, name, z, x, radius, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.z = z
        self.x = x
        self.radius = radius

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        initialCentre = Three(self.x, 0, self.z)
        if aabb is None:
            return initialCentre
        return self._shiftInfiniteCylinderCentre(aabb, [0, 1, 0], initialCentre)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]))

    def __repr__(self):
        return f"<YCC: {self.name}, z={self.z}, x={self.x}, r={self.radius}>"

    def _withLengthSafety(self, safety, reg=None):
        return YCC(
            self.name,
            self.z,
            self.x,
            self.radius + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + self._infCylinderFreestringHelper(self.z, self.x, self.radius)

    def hash(self):
        return hash(("YCC", self.z, self.x, self.radius)) ^ self.transform.hash()

    def point(self):
        return self.transform.leftMultiplyVector([self.x, 0, self.z])

    def direction(self):
        v = self.transform.leftMultiplyRotation([0, 1, 0])
        return v / np.linalg.norm(v)


class ZCC(_InfiniteCylinderMixin, _ShiftableCylinderMixin):
    """
    Infinite Circular Cylinder parallel to the z-axis

    :param name: of body
    :type name: str
    :param x: position of the centre on the
    :type x: float
    :param y: position of the centre on the
    :type y: float
    :param radius: position of the centre on the
    :type radius: float
    """

    def __init__(self, name, x, y, radius, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.x = x
        self.y = y
        self.radius = radius

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        initialCentre = Three(self.x, self.y, 0)
        if aabb is None:
            return self.transform.leftMultiplyVector(initialCentre)
        return self._shiftInfiniteCylinderCentre(aabb, [0, 0, 1], initialCentre)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.identity(3))

    def __repr__(self):
        return f"<ZCC: {self.name}, x={self.x}, y={self.y}, r={self.radius}>"

    def _withLengthSafety(self, safety, reg=None):
        return ZCC(
            self.name,
            self.x,
            self.y,
            self.radius + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + self._infCylinderFreestringHelper(self.x, self.y, self.radius)

    def hash(self):
        return hash(("ZCC", self.x, self.y, self.radius)) ^ self.transform.hash()

    def point(self):
        return self.transform.leftMultiplyVector([self.x, self.y, 0])

    def direction(self):
        v = self.transform.leftMultiplyRotation([0, 0, 1])
        return v / np.linalg.norm(v)


class XEC(BodyMixin, _ShiftableCylinderMixin):
    """
    Infinite Elliptical Cylinder parallel to the x-axis

    :param name: of body
    :type name: str
    :param y: position of the centre on the
    :type y: float
    :param z: position of the centre on the
    :type z: float
    :param ysemi: position of the centre on the
    :type ysemi: float
    :param zsemi: position of the centre on the
    :type zsemi: float
    """

    def __init__(self, name, y, z, ysemi, zsemi, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.y = y
        self.z = z
        self.ysemi = ysemi
        self.zsemi = zsemi

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        initialCentre = Three(0, self.y, self.z)
        if aabb is None:
            return initialCentre
        return self._shiftInfiniteCylinderCentre(aabb, [1, 0, 0], initialCentre)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]]))

    def geant4Solid(self, reg, aabb=None):
        exp = self.transform.netExpansion()
        scale = self._aabbToScaleFactor(aabb)
        return g4.solid.EllipticalTube(
            self.name,
            # EllipticalTube takes semi-axes and a half-length; scale is a full length.
            exp * self.zsemi,
            exp * self.ysemi,
            0.5 * scale,
            reg,
            lunit="mm",
        )

    def __repr__(self):
        return f"<XEC: {self.name}, y={self.y}, z={self.z}, ysemi={self.ysemi}, zsemi={self.zsemi}>"

    def _withLengthSafety(self, safety, reg=None):
        return XEC(
            self.name,
            self.y,
            self.z,
            self.ysemi + safety,
            self.zsemi + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + f"XEC {self.name} {self.y} {self.z} {self.ysemi} {self.zsemi}"

    def hash(self):
        return hash(("XEC", self.y, self.z, self.ysemi, self.zsemi)) ^ self.transform.hash()


class YEC(BodyMixin, _ShiftableCylinderMixin):
    """
    Infinite Elliptical Cylinder parallel to the y-axis

    :param name: of body
    :type name: str
    :param z: position of the centre on the
    :type z: float
    :param x: position of the centre on the
    :type x: float
    :param zsemi: position of the centre on the
    :type zsemi: float
    :param xsemi: position of the centre on the
    :type xsemi: float
    """

    def __init__(self, name, z, x, zsemi, xsemi, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.z = z
        self.x = x
        self.zsemi = zsemi
        self.xsemi = xsemi

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        initialCentre = Three(self.x, 0, self.z)
        if aabb is None:
            return initialCentre
        return self._shiftInfiniteCylinderCentre(aabb, [0, 1, 0], initialCentre)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]))

    def geant4Solid(self, reg, aabb=None):
        exp = self.transform.netExpansion()
        scale = self._aabbToScaleFactor(aabb)
        return g4.solid.EllipticalTube(
            self.name,
            # EllipticalTube takes semi-axes and a half-length; scale is a full length.
            exp * self.xsemi,
            exp * self.zsemi,
            0.5 * scale,
            reg,
            lunit="mm",
        )

    def __repr__(self):
        return f"<YEC: {self.name}, z={self.z}, x={self.x}, zsemi={self.zsemi}, xsemi={self.xsemi}>"

    def _withLengthSafety(self, safety, reg=None):
        return YEC(
            self.name,
            self.z,
            self.x,
            self.zsemi + safety,
            self.xsemi + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + f"YEC {self.name} {self.z} {self.x} {self.zsemi} {self.xsemi}"

    def hash(self):
        return hash(("YEC", self.x, self.z, self.xsemi, self.zsemi)) ^ self.transform.hash()


class ZEC(BodyMixin, _ShiftableCylinderMixin):
    """
    Infinite Elliptical Cylinder parallel to the z-axis

    :param name: of body
    :type name: str
    :param x: position of the centre on the
    :type x: float
    :param y: position of the centre on the
    :type y: float
    :param xsemi: position of the centre on the
    :type xsemi: float
    :param ysemi: position of the centre on the
    :type ysemi: float
    """

    def __init__(self, name, x, y, xsemi, ysemi, transform=None, flukaregistry=None, comment=""):
        self.name = name
        self.x = x
        self.y = y
        self.xsemi = xsemi
        self.ysemi = ysemi

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

    def centre(self, aabb=None):
        initialCentre = Three(self.x, self.y, 0)
        if aabb is None:
            return initialCentre
        return self._shiftInfiniteCylinderCentre(aabb, [0, 0, 1], initialCentre)

    def rotation(self):
        return self.transform.leftMultiplyRotation(np.identity(3))

    def geant4Solid(self, reg, aabb=None):
        exp = self.transform.netExpansion()
        scale = self._aabbToScaleFactor(aabb)
        return g4.solid.EllipticalTube(
            self.name,
            # EllipticalTube takes semi-axes and a half-length; scale is a full length.
            exp * self.xsemi,
            exp * self.ysemi,
            0.5 * scale,
            reg,
            lunit="mm",
        )

    def __repr__(self):
        return f"<ZEC: {self.name}, x={self.x}, y={self.y}, xsemi={self.xsemi}, ysemi={self.ysemi}>"

    def _withLengthSafety(self, safety, reg=None):
        return ZEC(
            self.name,
            self.x,
            self.y,
            self.xsemi + safety,
            self.ysemi + safety,
            transform=self.transform,
            flukaregistry=reg,
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment != "":
            prefix = "* " + self.comment + "\n"
        return prefix + f"ZEC {self.name} {self.x} {self.y} {self.xsemi} {self.ysemi}"

    def hash(self):
        return hash(("ZEC", self.x, self.y, self.xsemi, self.ysemi)) ^ self.transform.hash()


class QUA(BodyMixin):
    """
    Generic quadric

    :param name: of body
    :type name: str
    :param cxx: x^2 coefficient
    :type cxx: float
    :param cyy: y^2 coefficient
    :type cyy: float
    :param czz: z^2 coefficient
    :type czz: float
    :param cxy: xy coefficient
    :type cxy: float
    :param cxz: xz coefficient
    :type cxz: float
    :param cyz: yz coefficient
    :type cyz: float
    :param cx: x coefficient
    :type cx: float
    :param cy: y coefficient
    :type cy: float
    :param cz: z coefficient
    :type cz: float
    :param c: constant
    :type c: constant
    """

    def __init__(
        self,
        name,
        cxx,
        cyy,
        czz,
        cxy,
        cxz,
        cyz,
        cx,
        cy,
        cz,
        c,
        transform=None,
        flukaregistry=None,
        comment="",
        **kwargs,
    ):
        self.name = name

        self.cxx = cxx
        self.cyy = cyy
        self.czz = czz
        self.cxy = cxy
        self.cxz = cxz
        self.cyz = cyz
        self.cx = cx
        self.cy = cy
        self.cz = cz
        self.c = c

        self.transform = self._setTransform(transform)

        self.comment = comment

        self.addToRegistry(flukaregistry)

        if "safety" in kwargs:
            self.safety = kwargs["safety"]
        else:
            self.safety = None

    def centre(self, aabb=None):
        return Three(0, 0, 0)

    def rotation(self):
        return np.identity(3)

    def coefficientsMatrix(self):
        cxx = self.cxx
        cyy = self.cyy
        czz = self.czz
        cxy = self.cxy / 2.0
        cxz = self.cxz / 2.0
        cyz = self.cyz / 2.0
        cx = self.cx / 2.0
        cy = self.cy / 2.0
        cz = self.cz / 2.0
        c = self.c

        return np.array(
            [
                [cxx, cxy, cxz, cx],
                [cxy, cyy, cyz, cy],
                [cxz, cyz, czz, cz],
                [cx, cy, cz, c],
            ]
        )

    @staticmethod
    def _quadricMatrixToCoefficients(matrix):
        return {
            "cxx": matrix[0, 0],
            "cyy": matrix[1, 1],
            "czz": matrix[2, 2],
            "cxy": 2 * matrix[0, 1],
            "cxz": 2 * matrix[0, 2],
            "cyz": 2 * matrix[1, 2],
            "cx": 2 * matrix[0, 3],
            "cy": 2 * matrix[1, 3],
            "cz": 2 * matrix[2, 3],
            "c": matrix[3, 3],
        }

    def mesh(self, lower, upper, capping=True):
        # Apply any geometry directives.
        matrix = self.coefficientsMatrix()
        # Combined expansion, rototranslation and translation
        netTransformationMatrix = self.transform.to4DMatrix()
        inv = np.linalg.inv(netTransformationMatrix)
        transformedQuadric = inv.T.dot(matrix).dot(inv)
        coeff = self._quadricMatrixToCoefficients(transformedQuadric)

        quadric = vtk.vtkQuadric()
        quadric.SetCoefficients(
            coeff["cxx"],
            coeff["cyy"],
            coeff["czz"],
            coeff["cxy"],
            coeff["cyz"],
            coeff["cxz"],
            coeff["cx"],
            coeff["cy"],
            coeff["cz"],
            coeff["c"],
        )

        sample = vtk.vtkSampleFunction()
        # sample.SetSampleDimensions(50, 50, 50)
        sample.SetSampleDimensions(75, 75, 75)

        # Don't set bounds exactly equal to the extent because the
        # curved regions directly at the edge of the extent/bounds can
        # be quite noticeably under-sampled, and we will lose detail, so
        # to be safe we make the ModelBounds a bit bigger than the
        # extent
        sample.SetModelBounds(lower[0], upper[0], lower[1], upper[1], lower[2], upper[2])

        sample.SetImplicitFunction(quadric)
        if capping:
            sample.SetCapping(1)

        # Make the mesh, generating a single contour at F(x, y, z) = 0.
        contours = vtk.vtkContourFilter()
        contours.SetInputConnection(sample.GetOutputPort())
        contours.GenerateValues(1, 0, 0)

        # Deal with facets which are zero-area facets (i.e. lines).
        cleaner = vtk.vtkCleanPolyData()
        cleaner.SetInputConnection(contours.GetOutputPort())
        cleaner.ConvertLinesToPointsOn()
        cleaner.Update()

        pd = cleaner.GetOutput()

        mesh = []
        verts = []
        facet = []

        j = 0
        for i in range(pd.GetNumberOfCells()):
            c = pd.GetCell(i)
            p = c.GetPoints()
            if p.GetNumberOfPoints() < 3:  # lines.
                continue
            # if p.GetNumberOfPoints() > 3: # this shouldn't happen
            #     raise ValueError("2 many poitnts")
            verts.append(np.array(p.GetPoint(2)))
            verts.append(np.array(p.GetPoint(1)))
            verts.append(np.array(p.GetPoint(0)))
            facet.append([3 * j + 0, 3 * j + 1, 3 * j + 2])
            j += 1

        if not verts:
            msg = f"Failed to generate a mesh for QUA {self.name} with bounds {lower} {upper}."
            raise pyg4ometry.exceptions.NullMeshError(msg)

        polygons = []
        for f in facet:
            # This allows for both triangular and quadrilateral facets
            polygon = _Polygon([_Vertex(verts[facet_vertex]) for facet_vertex in f])
            polygons.append(polygon)

        return _CSG.fromPolygons(polygons)

    def geant4Solid(self, reg, aabb=None):
        if aabb is None:
            msg = "QUA must be evaluated with respect to an AABB."
            raise ValueError(msg)

        scale = self._aabbToScaleFactor(aabb)
        lower = aabb.lower - scale
        upper = aabb.upper + scale

        m = self.mesh(lower, upper)

        vertices, facets, _ = m.toVerticesAndPolygons()
        vertices = [list(v) for v in vertices]
        if self.safety is not None:
            # Multiply by -1 to match convention of MeshShrink
            # (positive shrinkFactor = smaller mesh), which is
            # opposite of this.
            vertnormals = MeshShrink([vertices, facets], shrinkFactor=-1 * self.safety)

        return g4.solid.TessellatedSolid(
            self.name,
            [vertices, facets],
            reg,
            g4.solid.TessellatedSolid.MeshType.Freecad,
        )

    def _withLengthSafety(self, safety, reg=None):
        return QUA(
            self.name,
            self.cxx,
            self.cyy,
            self.czz,
            self.cxy,
            self.cxz,
            self.cyz,
            self.cx,
            self.cy,
            self.cz,
            self.c,
            transform=self.transform,
            flukaregistry=reg,
            safety=safety,
        )

    def __repr__(self):
        s = self
        return (
            f"<QUA: {s.name} xx={s.cxx}, yy={s.cyy}, zz={s.czz},"
            f" xy={s.cxy}, xz={s.cxz}, yz={s.cyz}, x={s.cx},"
            f" y={s.cy}, z={s.cz}, c={s.c}>"
        )

    def flukaFreeString(self):
        prefix = ""
        if self.comment:
            prefix = "* " + self.comment + "\n"
        return "{}QUA {} {}".format(
            prefix,
            self.name,
            _iterablesToFreeString(
                [
                    self.cxx,
                    self.cyy,
                    self.czz,
                    self.cxy,
                    self.cxz,
                    self.cyz,
                    self.cx,
                    self.cy,
                    self.cz,
                    self.c,
                ]
            ),
        )

    def hash(self):
        return (
            hash(
                (
                    "QUA",
                    self.cxx,
                    self.cyy,
                    self.czz,
                    self.cxy,
                    self.cxz,
                    self.cyz,
                    self.cx,
                    self.cy,
                    self.cz,
                    self.c,
                )
            )
            ^ self.transform.hash()
        )


def _raiseIfNotAllMutuallyPerpendicular(first, second, third, message):
    if (
        not np.isclose(first.dot(second), 0)
        or not np.isclose(first.dot(third), 0)
        or not np.isclose(second.dot(third), 0)
    ):
        raise ValueError(message)


def _iterablesToFreeString(*iterables):
    return " ".join([str(e) for e in chain(*iterables)])
