# -*- coding: utf-8 -*-
from Autodesk.Revit.DB import (Rebar, RebarBarType, RebarHostData, RebarStyle,
                               RebarHookOrientation, StructuralType, Element,
                               ElementId, XYZ, Curve, Line, Transform)


class RebarShape(Element):
    def __init__(self, name="Shape", doc=None):
        Element.__init__(self, name, "RebarShapes", doc)


class RebarShapeDrivenAccessor(object):
    def __init__(self, rebar=None):
        self.Rebar = rebar

    def SetLayoutAsSingle(self):
        return True

    def SetLayoutAsFixedNumber(self, n, spacing, include_first, include_last):
        return True


class RebarSpliceType(object):
    pass


class RebarCrankType(object):
    pass


class RebarShapeConstraint(object):
    pass


class RebarConstraintsManager(object):
    pass
