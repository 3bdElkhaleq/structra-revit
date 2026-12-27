# -*- coding: utf-8 -*-
from Autodesk.Revit.DB import Room, Element, ElementId, BuiltInCategory


class Area(Room):
    def __init__(self, name="Area", number="A-1", level=None, area_sqft=0.0, doc=None):
        Room.__init__(self, name, number, level, area_sqft, doc)
        self.Category = "Areas"
        self._bic = BuiltInCategory.OST_Areas


class AreaScheme(Element):
    def __init__(self, name="Gross Building", doc=None):
        Element.__init__(self, name, "AreaSchemes", doc)


class AreaPlan(object):
    pass
