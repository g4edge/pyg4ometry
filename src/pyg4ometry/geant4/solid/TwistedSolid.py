from ... import config as _config

if _config.meshing == _config.meshingType.pycsg:
    from ...pycsg.core import CSG as _CSG
    from ...pycsg.geom import Vector as _Vector
    from ...pycsg.geom import Vertex as _Vertex
    from ...pycsg.geom import Polygon as _Polygon
elif _config.meshing == _config.meshingType.cgal_sm:
    from ...pycgal.core import CSG as _CSG
    from ...pycgal.geom import Vector as _Vector
    from ...pycgal.geom import Vertex as _Vertex
    from ...pycgal.geom import Polygon as _Polygon

from .Layer import Layer as _Layer


class TwistedSolid:
    def _makeLayers(self, pl1, pl2, pl3, pl4, pu1, pu2, pu3, pu4, pDz, twist, nsl, centre=None):
        """
        Corners are interpolated linearly from the lower (pl) to the upper (pu) face at -pDz
        and +pDz, then rotated from -twist / 2 to +twist / 2 as in Geant4. The face centres
        are then moved along a line through the origin to the optional centre at +pDz.
        """
        lower = [pl1, pl2, pl3, pl4]
        upper = [pu1, pu2, pu3, pu4]
        layers = []
        for i in range(nsl + 1):
            t = float(i) / nsl
            z = -pDz + 2 * pDz * t
            layer = _Layer(*[pl + t * (pu - pl) for pl, pu in zip(lower, upper)], z)
            layer = layer.Rotated(twist * (t - 0.5))
            if centre is not None:
                c = (2 * t - 1) * centre
                layer = _Layer(layer.p1 + c, layer.p2 + c, layer.p3 + c, layer.p4 + c, z)
            layers.append(layer)
        return layers

    def _makeFaceFromLayer(self, layer, nsl, reverse=False):
        # Each edge is divided into nsl segments as in makeSide, so the face shares its edges
        # with the sides and the mesh is closed.
        corners = [layer.p1, layer.p2, layer.p3, layer.p4]
        vertices = []
        for pa, pb in zip(corners, corners[1:] + corners[:1]):
            vertices += [pa + float(i) * (pb - pa) / nsl for i in range(nsl)]
        if reverse:
            vertices.reverse()
        return _Polygon([_Vertex(_Vector(p.x, p.y, layer.z)) for p in vertices])

    def _makeSide(self, pal, pbl, pau, pbu, zl, zu, nsl):
        """
        p = point
        a = first
        b = second
        u = upper
        l = lower
        """
        pols = []
        for i in range(nsl):
            pll = pal + float(i) * (pbl - pal) / nsl
            plr = pal + float(i + 1) * (pbl - pal) / nsl
            pul = pau + float(i) * (pbu - pau) / nsl
            pur = pau + float(i + 1) * (pbu - pau) / nsl

            pol1 = _Polygon(
                [
                    _Vertex(_Vector(pll.x, pll.y, zl)),
                    _Vertex(_Vector(pur.x, pur.y, zu)),
                    _Vertex(_Vector(pul.x, pul.y, zu)),
                ]
            )
            pols.append(pol1)

            pol2 = _Polygon(
                [
                    _Vertex(_Vector(pll.x, pll.y, zl)),
                    _Vertex(_Vector(plr.x, plr.y, zl)),
                    _Vertex(_Vector(pur.x, pur.y, zu)),
                ]
            )
            pols.append(pol2)
        return pols

    def _meshFromLayers(self, layers, nsl):
        l = layers  # shortcut
        allPolygons = []

        bottom = self._makeFaceFromLayer(l[-1], nsl)
        allPolygons.append(bottom)

        for zi in range(len(l) - 1):
            ll = l[zi]
            ul = l[zi + 1]

            pols = self._makeSide(ll.p1, ll.p2, ul.p1, ul.p2, ll.z, ul.z, nsl)
            allPolygons.extend(pols)

            pols = self._makeSide(ll.p2, ll.p3, ul.p2, ul.p3, ll.z, ul.z, nsl)
            allPolygons.extend(pols)

            pols = self._makeSide(ll.p3, ll.p4, ul.p3, ul.p4, ll.z, ul.z, nsl)
            allPolygons.extend(pols)

            pols = self._makeSide(ll.p4, ll.p1, ul.p4, ul.p1, ll.z, ul.z, nsl)
            allPolygons.extend(pols)

        top = self._makeFaceFromLayer(l[0], nsl, reverse=True)
        allPolygons.append(top)

        mesh = _CSG.fromPolygons(allPolygons, cgalTest=False)

        return mesh
