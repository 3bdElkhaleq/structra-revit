# -*- coding: utf-8 -*-
"""بديل مبسّط لـ Autodesk.Revit.DB للاختبار بره ريفيت.

مش محاكاة كاملة: بيغطي اللي الإضافة بتستخدمه (عناصر، بارامترات، معاملات،
جداول، شيتات، وحدات). أي كلاس تاني بيتعمل كـ dummy عشان الـ import يمشي.
"""
import math


class ElementTypeGroup(object):
    TagNoteType = "TagNoteType"
    TextNoteType = "TextNoteType"
    DimensionType = "DimensionType"


class CategoryType(object):
    Model = "Model"
    Annotation = "Annotation"
    AnalyticalModel = "AnalyticalModel"


class ElementId(object):
    InvalidElementId = None  # بيتظبط تحت بعد تعريف الكلاس
    def __init__(self, v=0):
        if isinstance(v, ElementId):
            v = v.IntegerValue
        self.IntegerValue = int(v)

    @property
    def Value(self):
        return self.IntegerValue

    def __eq__(self, o):
        try:
            return self.IntegerValue == ElementId(o).IntegerValue
        except Exception:
            return False

    def __hash__(self):
        return hash(self.IntegerValue)

    def __repr__(self):
        return "ElementId(%d)" % self.IntegerValue



ElementId.InvalidElementId = ElementId(-1)

class XYZ(object):
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.X, self.Y, self.Z = float(x), float(y), float(z)

    def __repr__(self):
        return "XYZ(%.3f, %.3f, %.3f)" % (self.X, self.Y, self.Z)

    def __add__(self, o):
        return XYZ(self.X + o.X, self.Y + o.Y, self.Z + o.Z)

    def __sub__(self, o):
        return XYZ(self.X - o.X, self.Y - o.Y, self.Z - o.Z)

    def DistanceTo(self, o):
        return math.sqrt((self.X - o.X) ** 2 + (self.Y - o.Y) ** 2 + (self.Z - o.Z) ** 2)


class Transform(object):
    def __init__(self):
        self.Origin = XYZ()
        self.BasisX = XYZ(1, 0, 0)
        self.BasisY = XYZ(0, 1, 0)
        self.BasisZ = XYZ(0, 0, 1)

    @staticmethod
    def _identity():
        return Transform()

    @staticmethod
    def CreateTranslation(v):
        t = Transform()
        t.Origin = v
        return t

    def OfPoint(self, p):
        return XYZ(p.X + self.Origin.X, p.Y + self.Origin.Y, p.Z + self.Origin.Z)


class Curve(object):
    def __init__(self, p0=None, p1=None):
        self.p0 = p0 or XYZ()
        self.p1 = p1 or XYZ()

    def GetEndPoint(self, i):
        return self.p0 if i == 0 else self.p1

    @property
    def Length(self):
        return self.p0.DistanceTo(self.p1)

    def Evaluate(self, t, normalized=True):
        f = t if not normalized else t
        return XYZ(self.p0.X + (self.p1.X - self.p0.X) * f,
                   self.p0.Y + (self.p1.Y - self.p0.Y) * f,
                   self.p0.Z + (self.p1.Z - self.p0.Z) * f)


class Line(Curve):
    @property
    def Reference(self):
        #  زي ريفيت: منحنى المحور بيدي مرجع يتعمل بيه بُعد
        return Reference(None)

    @staticmethod
    def CreateBound(a, b):
        return Line(a, b)

    @staticmethod
    def CreateUnbound(a, b):
        return Line(a, b)


class Arc(Curve):
    """قوس/دايرة: بنحفظ المركز ونصف القطر عشان المعاينة ترسمهم."""

    def __init__(self, center=None, radius=0.0, p0=None, p1=None, p2=None):
        self.Center = center or XYZ(0, 0, 0)
        self.Radius = float(radius)
        self._p0, self._p1, self._p2 = p0, p1, p2

    @staticmethod
    def Create(center, radius, start_angle, end_angle):
        return Arc(center, radius)

    @staticmethod
    def CreateByCenterStartEnd(center, start, end):
        return Arc(center, 0.0)

    def GetEndPoint(self, i):
        return self.Center


class PolyLine(Curve):
    pass


class CurveArray(list):
    def Append(self, c):
        self.append(c)

    @property
    def Size(self):
        return len(self)


class CurveLoop(list):
    def Append(self, c):
        self.append(c)

    @staticmethod
    def Create(loop):
        return CurveLoop(loop)


class BoundingBoxXYZ(object):
    def __init__(self):
        self.Min = XYZ()
        self.Max = XYZ()
        self.Transform = Transform()


class Options(object):
    def __init__(self):
        self.ComputeReferences = False
        self.DetailLevel = None


class StorageType(object):
    String = "String"
    Double = "Double"
    Integer = "Integer"
    ElementId = "ElementId"
    None_ = "None"


class ParameterType(object):
    Text = "Text"
    Length = "Length"
    Number = "Number"
    Integer = "Integer"
    Area = "Area"
    Currency = "Currency"
    YesNo = "YesNo"


class BuiltInParameterGroup(object):
    PG_DATA = "PG_DATA"
    PG_GEOMETRY = "PG_GEOMETRY"
    PG_IDENTITY_DATA = "PG_IDENTITY_DATA"


class GroupTypeId(object):
    Data = "Data"
    Geometry = "Geometry"
    IdentityData = "IdentityData"


class SpecTypeId(object):
    class String(object):
        Text = "Text"
    Length = "Length"
    Number = "Number"
    Area = "Area"
    Currency = "Currency"
    Volume = "Volume"
    Angle = "Angle"

    class Int(object):
        Integer = "Integer"


class UnitTypeId(object):
    Millimeters = "Millimeters"
    Centimeters = "Centimeters"
    Meters = "Meters"
    SquareMeters = "SquareMeters"
    SquareMillimeters = "SquareMillimeters"
    CubicMeters = "CubicMeters"
    Currency = "Currency"
    Degrees = "Degrees"
    Kilograms = "Kilograms"


_FT_PER = {
    UnitTypeId.Millimeters: 304.8,
    UnitTypeId.Centimeters: 30.48,
    UnitTypeId.Meters: 0.3048,
}
_SQ_PER = {UnitTypeId.SquareMeters: 0.09290304,
           UnitTypeId.SquareMillimeters: 92903.04}
_CU_PER = {UnitTypeId.CubicMeters: 0.0283168}


class UnitUtils(object):
    @staticmethod
    def ConvertToInternalUnits(v, unit):
        v = float(v)
        if unit in _FT_PER:
            return v / _FT_PER[unit]
        if unit in _SQ_PER:
            return v / _SQ_PER[unit]
        if unit in _CU_PER:
            return v / _CU_PER[unit]
        return v

    @staticmethod
    def ConvertFromInternalUnits(v, unit):
        v = float(v)
        if unit in _FT_PER:
            return v * _FT_PER[unit]
        if unit in _SQ_PER:
            return v * _SQ_PER[unit]
        if unit in _CU_PER:
            return v * _CU_PER[unit]
        return v


class _Def(object):
    def __init__(self, name, spec=None):
        self.Name = name
        self.ParameterType = spec
        self.ParameterGroup = None


class Parameter(object):
    def __init__(self, name, value=None, builtin=None):
        self.Definition = _Def(name)
        self._v = value
        self.Id = ElementId(0)
        self._builtin = builtin

    def _kind(self):
        if isinstance(self._v, bool):
            return "int"
        if isinstance(self._v, (int, float)):
            return "double"
        return "string"

    @property
    def StorageType(self):
        if self._v is None:
            return StorageType.None_
        return {"int": StorageType.Integer, "double": StorageType.Double,
                "string": StorageType.String}[self._kind()]

    def HasValue(self):
        return self._v is not None

    def AsString(self):
        return self._v if isinstance(self._v, str) else ("" if self._v is None else str(self._v))

    def AsValueString(self):
        return self.AsString()

    def AsDouble(self):
        try:
            return float(self._v)
        except Exception:
            return 0.0

    def AsInteger(self):
        try:
            return int(self._v)
        except Exception:
            return 0

    def AsElementId(self):
        return ElementId(self._v if isinstance(self._v, int) else 0)

    def Set(self, v):
        if isinstance(v, str) and self._kind() == "double":
            raise Exception("bad value type")
        self._v = v
        return True


class ParameterSet(list):
    pass


class _Bindings(list):
    """doc.ParameterBindings — بيتكرر عليه بـ for b in ... و b.Definition.Name."""

    def __init__(self, doc=None):
        list.__init__(self)
        self.doc = doc

    def Insert(self, definition, binding, group):
        for b in self:
            if b.Definition.Name == getattr(definition, "Name", definition):
                return True
        self.append(_Binding(definition, binding))
        # زي ريفيت: الربط بيضيف البارامتر لكل عناصر الفئة
        name = getattr(definition, "Name", u"%s" % (definition,))
        doc = self.doc
        if doc is not None:
            cats = []
            try:
                for c in binding.Categories:
                    cats.append(c)
            except Exception:
                pass
            for el in doc._elements:
                for c in cats:
                    same = (getattr(c, "_bic", None) == getattr(el, "_bic", None))
                    if same or getattr(c, "Name", None) == getattr(el, "_bic", None):
                        if el.LookupParameter(name) is None:
                            el._p(name, None)
                        break
        return True


class _Binding(object):
    def __init__(self, definition, binding):
        self.Definition = definition
        self.Binding = binding


class Element(object):
    _next = [1000]

    def __init__(self, name="", category=None, doc=None):
        Element._next[0] += 1
        self.Id = ElementId(Element._next[0])
        self.Name = name
        self.Category = category
        self._params = {}
        self.Document = doc
        self.LevelId = ElementId(0)
        if doc is not None:
            doc._elements.append(self)

    def _p(self, name, value=None, builtin=None):
        self._params[name] = Parameter(name, value, builtin)
        return self._params[name]

    def LookupParameter(self, name):
        p = self._params.get(name)
        if p is not None:
            return p
        #  زي ريفيت: بارامتر مشروع مربوط بيبقى موجود على أي عنصر جديد
        doc = getattr(self, "Document", None)
        if doc is not None:
            for b in getattr(doc, "ParameterBindings", []) or []:
                try:
                    if getattr(b.Definition, "Name", None) == name:
                        return self._p(name, None)
                except Exception:
                    continue
        return None

    def get_Parameter(self, bp):
        for p in self._params.values():
            if p._builtin is not None and p._builtin == bp:
                return p
        return None

    @property
    def Parameters(self):
        return ParameterSet(self._params.values())

    def get_BoundingBox(self, view=None):
        return None

    def __repr__(self):
        return "%s(%s,%s)" % (self.__class__.__name__, self.Id.IntegerValue, self.Name)


class Level(Element):
    def __init__(self, name="Level", elevation_ft=0.0, doc=None):
        Element.__init__(self, name, "Levels", doc)
        self._bic = BuiltInCategory.OST_Levels
        self.Elevation = float(elevation_ft)
        self.ProjectElevation = float(elevation_ft)

    @staticmethod
    def Create(doc, elevation):
        #  زي ريفيت: Level.Create(doc, elevation in feet)
        n = len([e for e in doc._elements if isinstance(e, Level)]) + 1
        lv = Level("Level %d" % n, elevation, doc)
        doc.Add(lv)
        doc.Created.append(("level", lv))
        return lv

    def __repr__(self):
        return "Level(%s, %.2f)" % (self.Name, self.Elevation)


class DatumExtentType(object):
    Model = "Model"
    ViewSpecific = "ViewSpecific"


class Grid(Element):
    def __init__(self, name="A", p0=None, p1=None, doc=None):
        Element.__init__(self, name, "Grids", doc)
        self._bic = BuiltInCategory.OST_Grids
        self.Curve = Line(p0 or XYZ(0, 0, 0), p1 or XYZ(0, 100, 0))

    def GetCurvesInView(self, extent, view):
        return List([self.Curve])


class Wall(Element):
    @staticmethod
    def Create(doc, line, wall_type_id, level_id, height, offset=0.0,
               flip=False, structural=False):
        w = Wall("Wall", line.GetEndPoint(0), line.GetEndPoint(1), None,
                 height_ft=height, doc=doc)
        w.LevelId = level_id
        w.WallType = wall_type_id
        doc.Created.append(("wall", w))
        return w

    def __init__(self, name="Wall", p0=None, p1=None, level=None, width_ft=0.65,
                 height_ft=10.0, doc=None):
        Element.__init__(self, name, "Walls", doc)
        self.Location = _Loc(Line(p0 or XYZ(), p1 or XYZ(10, 0, 0)))
        self.Width = width_ft
        self.Height = height_ft
        self.WallType = None
        if level is not None:
            self.LevelId = level.Id
        self._bic = BuiltInCategory.OST_Walls

    def get_BoundingBox(self, view=None):
        c = self.Location.Curve
        a, b = c.GetEndPoint(0), c.GetEndPoint(1)
        z = 0.0
        bb = BoundingBoxXYZ()
        bb.Min = XYZ(min(a.X, b.X), min(a.Y, b.Y), z)
        bb.Max = XYZ(max(a.X, b.X), max(a.Y, b.Y), z + self.Height)
        return bb


class Floor(Element):
    def __init__(self, name="Floor", level=None, outline=None, doc=None):
        Element.__init__(self, name, "Floors", doc)
        self._outline = outline or [(0, 0), (9.0, 0), (9.0, 3.5), (0, 3.5)]
        if level is not None:
            self.LevelId = level.Id
        self.Level = level
        self._bic = BuiltInCategory.OST_Floors

    def get_BoundingBox(self, view=None):
        xs = [p[0] for p in self._outline]
        ys = [p[1] for p in self._outline]
        bb = BoundingBoxXYZ()
        z = self.Level.Elevation if self.Level is not None else 0.0
        bb.Min = XYZ(min(xs), min(ys), z)
        bb.Max = XYZ(max(xs), max(ys), z + 0.15)
        return bb


class Room(Element):
    def __init__(self, name="Room", number="01", level=None, area_sqft=0.0, doc=None):
        Element.__init__(self, name, "Rooms", doc)
        self.Number = number
        self.Area = float(area_sqft)
        self.Level = level
        if level is not None:
            self.LevelId = level.Id
        self._p("Number", number)
        self._p("Name", name)
        self._p("Area", float(area_sqft))
        self._bic = BuiltInCategory.OST_Rooms


class FamilyInstance(Element):
    def __init__(self, name="Instance", category="Doors", host=None, doc=None):
        Element.__init__(self, name, category, doc)
        self.Host = host
        self.Symbol = None
        self.Location = _Loc(Line(XYZ(), XYZ(1, 0, 0)))
        self._link = None

    def get_Geometry(self, options=None):
        return None


Transform.Identity = Transform()


class _Loc(object):
    def __init__(self, curve):
        self.Curve = curve


class Dimension(Element):
    def __init__(self, name="Dim", doc=None):
        Element.__init__(self, name, "Dimensions", doc)
        self.View = None
        self.Curve = None
        self._refs = []

    @property
    def References(self):
        return self._refs


class Document(object):
    def __init__(self, name="SAMPLE.rvt"):
        self.Title = name
        self.PathName = "C:\\projects\\" + name
        self._elements = []
        self.ParameterBindings = _Bindings(self)
        self._tx = 0
        self.ActiveView = None
        self.Application = _App()
        self.Created = []
        self.Exported = []

    def GetElement(self, eid):
        i = ElementId(eid).IntegerValue
        for e in self._elements:
            if e.Id.IntegerValue == i:
                return e
        return None

    def Add(self, el):
        if el not in self._elements:
            el.Document = self
            self._elements.append(el)
        return el

    def Delete(self, eid):
        e = self.GetElement(eid)
        if e is not None:
            self._elements.remove(e)
            self.Created.append(("delete", e))
        return True


class _App(object):
    def __init__(self):
        self.SharedParametersFilename = ""
        self._shared = None

    def OpenSharedParameterFile(self):
        import os
        if not self.SharedParametersFilename:
            return None
        if not os.path.exists(self.SharedParametersFilename):
            return None
        if self._shared is None:
            self._shared = DefinitionFile()
            try:
                for line in open(self.SharedParametersFilename, encoding="utf-8"):
                    if line.startswith("PARAM\t"):
                        parts = line.strip().split("\t")
                        if len(parts) >= 3:
                            self._shared.Groups.Create("STRUCTRA").Definitions.Create(parts[2])
            except Exception:
                pass
        return self._shared


class Transaction(object):
    def __init__(self, doc, name="Transaction"):
        self.doc = doc
        self.name = name
        self.started = False
        self.committed = False

    def Start(self):
        self.started = True
        return True

    def Commit(self):
        self.committed = True
        return True

    def RollBack(self):
        self.committed = False
        return True

    def HasStarted(self):
        return self.started and not self.committed


class TransactionGroup(Transaction):
    def Assimilate(self):
        return True


class FilteredElementCollector(object):
    def __init__(self, doc, view_id=None):
        self.doc = doc
        self._els = list(doc._elements) if doc is not None else []
        self._cls = None
        self._cat = None

    def OfClass(self, cls):
        self._cls = cls
        return self

    def OfCategory(self, bic):
        self._cat = bic
        return self

    def WhereElementIsNotElementType(self):
        return self

    def WhereElementIsElementType(self):
        self._els = []
        return self

    def WhereElementIsViewIndependent(self):
        return self

    def OwnedByView(self, vid):
        return self

    def ToElements(self):
        out = list(self._els)
        if self._cls is not None:
            out = [e for e in out if isinstance(e, self._cls)]
        if self._cat is not None:
            want = getattr(BuiltInCategory, self._cat, self._cat) if isinstance(self._cat, str) else self._cat
            out = [e for e in out if getattr(e, "_bic", None) == want or getattr(e, "Category", None) == want]
        return out

    def __iter__(self):
        # زي ريفيت: FilteredElementCollector قابل للـiteration مباشرة
        return iter(self.ToElements())

    def FirstElement(self):
        r = self.ToElements()
        return r[0] if r else None

    def Count(self):
        return len(self.ToElements())


class _BIC(int):
    """زي BuiltInCategory في ريفيت: قيمة int واسم، و.value__ موجودة."""
    _names = {}

    def __new__(cls, v, name):
        o = int.__new__(cls, v)
        o._name = name
        cls._names[int(v)] = name
        return o

    @property
    def value__(self):
        return int(self)

    def __str__(self):
        return self._name

    def __repr__(self):
        return "BuiltInCategory.%s" % (self._name,)


class BuiltInCategory(object):
    pass


for _i, _nm in enumerate([
    "OST_Rebar", "OST_Walls", "OST_Floors", "OST_StructuralFoundation",
    "OST_StructuralColumns", "OST_StructuralFraming", "OST_Stairs", "OST_Doors",
    "OST_Windows", "OST_Rooms", "OST_Levels", "OST_Grids", "OST_Sheets", "OST_Views",
    "OST_TextNotes", "OST_Lines", "OST_ImportObjectStyles", "OST_TitleBlocks",
    "OST_Areas", "OST_GenericModel", "OST_Ceilings", "OST_Roofs", "OST_Furniture",
    "OST_Ramps", "OST_StairsRailing", "OST_Columns", "OST_WallFoundation",
]):
    setattr(BuiltInCategory, _nm, _BIC(-2000000 - _i, _nm))


class BuiltInParameter(object):
    ALL_MODEL_MARK = "ALL_MODEL_MARK"
    DOOR_WIDTH = "DOOR_WIDTH"
    DOOR_HEIGHT = "DOOR_HEIGHT"
    FAMILY_BASE_LEVEL_PARAM = "FAMILY_BASE_LEVEL_PARAM"
    ROOM_AREA = "ROOM_AREA"
    HOST_ID_PARAM = "HOST_ID_PARAM"
    REBAR_BAR_DIAMETER = "REBAR_BAR_DIAMETER"
    REBAR_SCHEDULE_MARK = "REBAR_SCHEDULE_MARK"
    SHEET_NUMBER = "SHEET_NUMBER"
    SHEET_NAME = "SHEET_NAME"
    VIEW_NAME = "VIEW_NAME"


class Category(object):
    def __init__(self, name, bic=None):
        self.Name = name
        self._bic = bic
        try:
            self.Id = ElementId(int(bic) if bic is not None else 0)
        except Exception:
            self.Id = ElementId(0)
        self.Id._bic = bic

    @staticmethod
    def GetCategory(doc, bic):
        try:
            nm = str(bic)
        except Exception:
            nm = "cat"
        return Category(nm, bic)

    @staticmethod
    def GetCategoryById(doc, cid):
        return Category(str(getattr(cid, "_bic", "cat")), getattr(cid, "_bic", None))


class CategorySet(list):
    def Insert(self, c):
        self.append(c)


class InstanceBinding(object):
    def __init__(self, catset):
        self.Categories = catset


class TypeBinding(InstanceBinding):
    pass


class DefinitionFile(object):
    def __init__(self):
        self.Groups = _Groups()


class _Groups(object):
    def __init__(self):
        self._g = {}

    def get_Item(self, name):
        return self._g.get(name)

    def Create(self, name):
        g = _Group(name)
        self._g[name] = g
        return g


class _Group(object):
    def __init__(self, name):
        self.Name = name
        self.Definitions = _Defs()


class _Defs(object):
    def __init__(self):
        self._d = {}

    def get_Item(self, name):
        return self._d.get(name)

    def Create(self, opt, spec=None):
        name = getattr(opt, "Name", opt)
        d = _Def(name, spec)
        self._d[name] = d
        return d


class ExternalDefinitionCreationOptions(object):
    def __init__(self, name, spec):
        self.Name = name
        self.Type = spec


class SharedParameterElement(Element):
    pass


class LabelUtils(object):
    @staticmethod
    def GetLabelFor(t):
        return str(t)


class View(Element):
    """عرض: زي ريفيت، الاسم لازم يكون فريد — التعيين لاسم موجود بيرمي استثناء."""

    def __init__(self, name="View", vtype="ThreeD", doc=None):
        Element.__init__(self, name, "Views", doc)
        self._name = name
        self.ViewType = _Enum(vtype)
        self.ViewName = name
        self.Scale = 100
        self.GenLevel = None
        self.Origin = XYZ(0, 0, 0)
        self.RightDirection = XYZ(1, 0, 0)
        self.UpDirection = XYZ(0, 1, 0)

    @property
    def Name(self):
        return self._name

    @Name.setter
    def Name(self, v):
        doc = getattr(self, "Document", None)
        if doc is not None and v:
            for other in getattr(doc, "_elements", []):
                if other is self or not isinstance(other, View):
                    continue
                if (getattr(other, "Name", "") or "").strip().lower() == ("%s" % (v,)).strip().lower():
                    raise Exception("Name must be unique. Parameter name: name")
        self._name = v
        self.ViewName = v

    @property
    def Title(self):
        return self.Name


class _Enum(object):
    def __init__(self, v):
        self._v = v

    def ToString(self):
        return str(self._v)

    def __eq__(self, o):
        return str(self._v) == str(o)

    def __repr__(self):
        return str(self._v)


class ViewPlan(View):
    def __init__(self, name="Level 1", level=None, doc=None):
        View.__init__(self, name, "FloorPlan", doc)
        self.GenLevel = level


class ViewSection(View):
    def __init__(self, name="Section", doc=None):
        View.__init__(self, name, "Section", doc)
        self.BoundingBox = None

    @staticmethod
    def CreateSection(doc, bbox, family_type_id=None):
        v = ViewSection("Section", doc)
        v.BoundingBox = bbox
        return v

    @staticmethod
    def CreateDetail(doc, bbox, family_type_id=None):
        v = ViewSection("Detail", doc)
        v.BoundingBox = bbox
        return v


class Outline(object):
    """حدود مستطيلة (زي Outline في ريفيت) — بالمليمتر داخليًا محوّلة لقدم."""

    def __init__(self, minimum=None, maximum=None):
        self.MinimumPoint = minimum or XYZ(0, 0, 0)
        self.MaximumPoint = maximum or XYZ(1, 1, 0)

    @property
    def Min(self):
        return self.MinimumPoint

    @property
    def Max(self):
        return self.MaximumPoint

    @property
    def Min(self):
        return self.MinimumPoint


class ViewSheet(Element):
    def __init__(self, number="S-101", name="Sheet", doc=None):
        Element.__init__(self, name, "Sheets", doc)
        self.SheetNumber = number
        self.SheetName = name
        self._viewports = []
        self._placed = []

    @staticmethod
    def Create(doc, titleblock_id):
        n = len([e for e in doc._elements if isinstance(e, ViewSheet)]) + 1
        s = ViewSheet("S-%03d" % n, "Sheet %d" % n, doc)
        #  مقاس الشيت من التايتل بلوك زي ريفيت
        w_mm, h_mm = 841.0, 594.0
        try:
            sym = doc.GetElement(titleblock_id) if titleblock_id is not None else None
            nm = u"%s" % (getattr(sym, "Name", u""),)
            if u"A3" in nm:
                w_mm, h_mm = 420.0, 297.0
            elif u"A4" in nm:
                w_mm, h_mm = 297.0, 210.0
        except Exception:
            pass
        s.Outline = Outline(XYZ(0, 0, 0), XYZ(w_mm / 304.8, h_mm / 304.8, 0))
        doc.Created.append(("sheet", s))
        return s

    def GetAllPlacedViews(self):
        return List([v.Id for v in self._placed])

    def GetAllViewports(self):
        return List([vp.Id for vp in self._viewports])


class Viewport(Element):
    def __init__(self, view=None, sheet=None, center=None, doc=None):
        Element.__init__(self, "Viewport", "Viewports", doc)
        self.ViewId = view.Id if view is not None else ElementId(0)
        self.SheetId = sheet.Id if sheet is not None else ElementId(0)
        self._center = center or XYZ()
        self._box = BoundingBoxXYZ()

    @staticmethod
    def Create(doc, sheet_id, view_id, center):
        #  نفس ترتيب ريفيت: Viewport.Create(doc, sheetId, viewId, point)
        vp = Viewport()
        vp.ViewId = view_id
        vp.SheetId = sheet_id
        vp._center = center
        doc.Created.append(("viewport", vp))
        sh = doc.GetElement(sheet_id)
        if sh is not None:
            sh._viewports.append(vp)
            v = doc.GetElement(view_id)
            if v is not None:
                sh._placed.append(v)
        return vp

    def GetBoxOutline(self):
        return self._box

    def SetBoxCenter(self, p):
        self._center = p
        return True


class ScheduleField(object):
    def __init__(self, name, idx):
        self._name = name
        self.FieldId = ElementId(idx)
        self.SheetColumnWidth = 0.1

    def GetName(self):
        return self._name


class SchedulableField(object):
    def __init__(self, name, pid):
        self._name = name
        self.ParameterId = pid

    def GetName(self, doc=None):
        return self._name


class ScheduleSortGroupField(object):
    def __init__(self, field_id, sort_order=None, show_header=True):
        self.FieldId = field_id
        self.ShowHeader = show_header
        self.ShowBlankLine = False
        self.SortOrder = sort_order


class ScheduleFilterType(object):
    BeginsWith = "BeginsWith"
    Contains = "Contains"
    Equal = "Equal"
    NotEqual = "NotEqual"
    GreaterThan = "GreaterThan"
    LessThan = "LessThan"
    HasValue = "HasValue"


class ScheduleFilter(object):
    def __init__(self, field_id, ftype=None, value=None):
        self.FieldId = field_id
        self.FilterType = ftype
        self.Value = value


_REBAR_FIELDS = ["Mark", "Bar Type", "Shape", "Bar Diameter", "Quantity", "Bar Length",
                 "Total Length", "Host Mark", "Comments", "Rebar Number", "Rebar Shape",
                 "Bar Diameter (mm)", "Cut Length", "Total Weight"]
_ROOM_FIELDS = ["Number", "Name", "Area", "Level", "Comments", "Perimeter", "Volume",
                "STRUCTRA_Area_m2", "STRUCTRA_Tile_Floor_m2", "STRUCTRA_Tile_Wall_m2",
                "STRUCTRA_Plaster_m2", "STRUCTRA_Paint_m2", "STRUCTRA_Element_Type",
                "STRUCTRA_Finish_Floor", "STRUCTRA_BOQ_Item"]
_GENERIC_FIELDS = ["Mark", "Name", "Type", "Comments", "Level", "Area", "Count",
                   "STRUCTRA_Mark", "STRUCTRA_b", "STRUCTRA_h", "STRUCTRA_BOQ_Item"]


class ScheduleDefinition(object):
    def __init__(self, category="Rebar"):
        self.Category = category
        self._fields = []
        self._sorts = []
        self._filters = []
        self.IsItemized = True
        self.ShowGrandTotals = False
        self.IncludeLinkedFiles = False

    def _pool(self):
        cat = str(self.Category)
        if cat == "OST_Rebar":
            return _REBAR_FIELDS
        if cat == "OST_Rooms":
            return _ROOM_FIELDS
        return _GENERIC_FIELDS

    def GetSchedulableFields(self):
        return List([SchedulableField(n, ElementId(i + 1)) for i, n in enumerate(self._pool())])

    def AddField(self, sf):
        f = ScheduleField(sf.GetName() if hasattr(sf, "GetName") else str(sf),
                          len(self._fields) + 1)
        self._fields.append(f)
        return f

    def AddFields(self, sfs):
        return List([self.AddField(s) for s in sfs])

    def GetFieldCount(self):
        return len(self._fields)

    def GetField(self, i):
        return self._fields[i]

    def AddSortGroupField(self, sgf):
        self._sorts.append(sgf)

    def AddFilter(self, flt):
        self._filters.append(flt)

    def GetFilters(self):
        return List(self._filters)

    def GetSortGroupFields(self):
        return List(self._sorts)


class ViewSchedule(View):
    def __init__(self, name="Schedule", category="Rebar", doc=None):
        View.__init__(self, name, "Schedule", doc)
        self.Definition = ScheduleDefinition(category)
        self.IsTitle = False
        self.Exported = None

    @staticmethod
    def CreateSchedule(doc, cat_id):
        cat = getattr(cat_id, "_bic", None) or "Rebar"
        s = ViewSchedule("Schedule", cat, doc)
        doc.Created.append(("schedule", s))
        return s

    def Export(self, folder, name, options=None):
        self.Exported = (folder, name)
        return True


class ViewScheduleExportOptions(object):
    def __init__(self):
        self.FieldDelimiter = "\t"
        self.TextQualifier = "none"
        self.ColumnHeaders = "OneRow"


class ScheduleSheetInstance(Element):
    def __init__(self, sched=None, sheet=None, point=None, doc=None):
        Element.__init__(self, "ScheduleInstance", "ScheduleInstances", doc)
        self.ScheduleId = sched.Id if sched is not None else ElementId(0)
        self.OwnerViewId = sheet.Id if sheet is not None else ElementId(0)

    @staticmethod
    def Create(doc, sheet_id, sched_id, point):
        inst = ScheduleSheetInstance()
        inst.ScheduleId = sched_id
        inst.OwnerViewId = sheet_id
        inst.Point = point
        inst._pt = point
        doc.Add(inst)
        doc.Created.append(("schedule_instance", inst))
        return inst


class TextNote(Element):
    def __init__(self, text="", doc=None):
        Element.__init__(self, "TextNote", "TextNotes", doc)
        self.Text = text

    @staticmethod
    def Create(doc, view_id, point, text, text_type_id=None):
        t = TextNote(text, doc)
        #  بنحتفظ بالمكان ونوع النص عشان معاينة الشيت تتطابق مع اللي اترسم
        t._pt = point
        try:
            tt = doc.GetElement(text_type_id) if text_type_id is not None else None
            t._tt_name = getattr(tt, "Name", u"") if tt is not None else u""
            t._tt_size_mm = (float(getattr(tt, "TextSize", 0.0)) * 304.8) if tt is not None else 2.5
        except Exception:
            t._tt_name, t._tt_size_mm = u"", 2.5
        t._view_id = view_id
        t.HorizontalAlignment = None
        doc.Created.append(("text", t))
        return t


class TextNoteType(Element):
    def __init__(self, name="Text", doc=None, size_mm=2.5):
        Element.__init__(self, name, "TextTypes", doc)
        self.TextSize = float(size_mm) / 304.8
        self._p("Text Size", self.TextSize)

    def get_Parameter(self, bip):
        if bip in ("TEXT_SIZE", getattr(BuiltInParameter, "TEXT_SIZE", None)):
            return self._p("Text Size", self.TextSize)
        return None

    def Duplicate(self, name):
        t = TextNoteType(name, getattr(self, "Document", None), self.TextSize * 304.8)
        try:
            self.Document.Add(t)
        except Exception:
            pass
        return t


class ViewFamily(object):
    ThreeD = "ThreeD"
    FloorPlan = "FloorPlan"
    Section = "Section"
    Detail = "Detail"
    DraftingView = "DraftingView"


class ViewFamilyType(Element):
    def __init__(self, name="Section", family="Section", doc=None):
        Element.__init__(self, name, "ViewFamilyTypes", doc)
        self.ViewFamily = _Enum(family)


class ViewDetailLevel(object):
    Coarse = "Coarse"
    Medium = "Medium"
    Fine = "Fine"


class StructuralType(object):
    NonStructural = "NonStructural"
    Beam = "Beam"
    Column = "Column"
    Footing = "Footing"


class HorizontalTextAlignment(object):
    Left = "Left"
    Center = "Center"
    Right = "Right"


class VerticalTextAlignment(object):
    Top = "Top"
    Middle = "Middle"
    Bottom = "Bottom"


class RebarStyle(object):
    Standard = "Standard"
    StirrupTie = "StirrupTie"


class RebarHookOrientation(object):
    Left = "Left"
    Right = "Right"


class MultiplanarOption(object):
    IncludeOnlyPlanarCurves = "IncludeOnlyPlanarCurves"
    IncludeAllCurves = "IncludeAllCurves"


class ViewType(object):
    FloorPlan = "FloorPlan"
    EngineeringPlan = "EngineeringPlan"
    Section = "Section"
    Elevation = "Elevation"
    Detail = "Detail"
    ThreeD = "ThreeD"


class RebarBarType(Element):
    def __init__(self, name="T16", doc=None):
        Element.__init__(self, name, "RebarBarType", doc)
        self.BarDiameter = 16.0 / 304.8


class MultiReferenceAnnotationOptions(object):
    def __init__(self, mra_type):
        self.MultiReferenceAnnotationType = mra_type
        self._refs = []
        self.TagHeadPosition = None
        self.DimensionLineOrigin = None
        self.DimensionLineDirection = None
        self.DimensionPlaneNormal = None
        self.TagHasLeader = True

    def SetAdditionalReferencesToDimension(self, refs):
        self._refs = list(refs)

    def GetAdditionalReferencesToDimension(self):
        return List(self._refs)


class MultiReferenceAnnotationType(Element):
    def __init__(self, name="MRA", doc=None):
        Element.__init__(self, name, "MultiReferenceAnnotationTypes", doc)

    @staticmethod
    def CreateDefault(doc):
        t = MultiReferenceAnnotationType("MRA", doc)
        doc.Add(t)
        return t


class MultiReferenceAnnotation(Element):
    def __init__(self, name="MRA", doc=None):
        Element.__init__(self, name, "MultiReferenceAnnotations", doc)

    @staticmethod
    def Create(doc, view_id, options):
        m = MultiReferenceAnnotation("MRA", doc)
        m.ViewId = view_id
        m.Options = options
        m.References = list(getattr(options, "_refs", []))
        doc.Created.append(("mra", m))
        return m


class Rebar(Element):
    def __init__(self, mark="", bar_type=None, length_ft=1.0, doc=None):
        Element.__init__(self, "Rebar", "Rebar", doc)
        self.BarType = bar_type
        self.Quantity = 1
        self.TotalLength = length_ft
        self.ScheduleMark = mark
        self._p("Mark", mark)
        self._p("Comments", "")
        self._p("Bar Diameter", 16.0 / 304.8)
        self._p("Bar Length", length_ft)
        self._p("Total Length", length_ft)
        self._p("Host Mark", "")
        self._p("Shape", "")
        self._line = None      # (p1, p2) بالقدم لو محدد
        self._host = None

    @staticmethod
    def CreateFromCurves(doc, style, bar_type, start_hook, end_hook, host, norm, curves,
                         start_orient=None, end_orient=None,
                         use_existing=True, create_new=False):
        """زي ريفيت 2023: 12 وسيط. بيرجع Rebar وبيضيفه للـhost وللمستند."""
        rb = Rebar(mark=getattr(bar_type, "Name", "") or "", bar_type=bar_type, doc=doc)
        try:
            cl = list(curves)
            if len(cl) >= 2:
                rb._line = (cl[0].GetEndPoint(0), cl[-1].GetEndPoint(1))
                rb.TotalLength = sum(getattr(c, "Length", 1.0) for c in cl)
                rb._p("Bar Length", rb.TotalLength)
                rb._p("Total Length", rb.TotalLength)
        except Exception:
            pass
        rb._host = host
        if host is not None:
            if not hasattr(host, "_rebars"):
                host._rebars = []
            host._rebars.append(rb)
        if doc is not None:
            doc.Add(rb)
        return rb

    def GetShapeDrivenAccessor(self):
        if getattr(self, "_acc", None) is None:
            self._acc = RebarShapeDrivenAccessor(self)
        return self._acc

    def GetHostId(self):
        return getattr(self._host, "Id", ElementId(0))

    def GetCenterlineCurves(self, a=False, b=False, c=False, opt=None, pos=0):
        class _Curves(list):
            @property
            def Count(self):
                return len(self)

            def get_Item(self, i):
                return self[i]
        if self._line is None:
            return _Curves([])
        p1, p2 = self._line
        return _Curves([Line.CreateBound(p1, p2)])


class RebarShapeDrivenAccessor(object):
    """زي ريفيت: بيتحكم في توزيع الأسياخ على المسار."""

    def __init__(self, rebar):
        self.rebar = rebar
        self.ArrayLength = 1.0
        self.NumberOfBarPositions = 1
        self.BarsOnNormalSide = True
        self.Normal = None
        self._layout = "single"

    def SetLayoutAsSingle(self):
        self._layout = "single"
        self.NumberOfBarPositions = 1

    def SetLayoutAsFixedNumber(self, number, array_length, bars_on_normal_side=True,
                               include_first=True, include_last=True):
        self._layout = "fixed"
        self.NumberOfBarPositions = int(number)
        self.ArrayLength = float(array_length)
        self.BarsOnNormalSide = bool(bars_on_normal_side)
        self.rebar.Quantity = int(number)

    def SetLayoutAsNumberWithSpacing(self, number, spacing, bars_on_normal_side=True,
                                     include_first=True, include_last=True):
        self._layout = "number_with_spacing"
        self.NumberOfBarPositions = int(number)
        self.rebar.Quantity = int(number)

    def SetLayoutAsMaximumSpacing(self, spacing, array_length, bars_on_normal_side=True,
                                  include_first=True, include_last=True):
        self._layout = "max_spacing"
        try:
            self.NumberOfBarPositions = int(float(array_length) / float(spacing)) + 1
        except Exception:
            self.NumberOfBarPositions = 1
        self.rebar.Quantity = self.NumberOfBarPositions

    def GetDistributionPath(self):
        return None


def List(items=None):
    """زي List<T> بتاع .NET: قابلة للـiteration وليها Count/get_Item/Add."""
    class _List(list):
        @property
        def Count(self):
            return len(self)

        def get_Item(self, i):
            return self[i]

        def Add(self, v):
            self.append(v)
    return _List(items or [])


class RebarHostData(object):
    def __init__(self, host):
        self.host = host

    @staticmethod
    def GetRebarHostData(host):
        return RebarHostData(host)

    def GetRebarsInHost(self):
        return List([e for e in getattr(self.host, "_rebars", [])])

    def IsValidHost(self):
        return True


class FloorType(Element):
    def __init__(self, name="Floor", doc=None):
        Element.__init__(self, name, "FloorTypes", doc)


class WallKind(object):
    Basic = "Basic"
    Curtain = "Curtain"
    Stacked = "Stacked"


class WallType(Element):
    def __init__(self, name="Wall 200", doc=None):
        Element.__init__(self, name, "WallTypes", doc)
        self.Kind = WallKind.Basic
        self.Width = 0.65


class FamilySymbol(Element):
    def __init__(self, name="Symbol", family=None, doc=None):
        Element.__init__(self, name, "Symbols", doc)
        self.Family = _Fam(family or name)
        self.Category = None
        self.Category = Category("Title Blocks", BuiltInCategory.OST_TitleBlocks)

    def Activate(self):
        return True


class _Fam(object):
    def __init__(self, name):
        self.Name = name


class GeometryInstance(object):
    def __init__(self, symbol=None, transform=None):
        self.Symbol = symbol
        self.Transform = transform or Transform()

    def GetSymbolGeometry(self):
        return []

    def GetInstanceGeometry(self):
        return []


class Edge(object):
    """حد هندسي: نقاط متصلة (Tessellate زي ريفيت)."""

    def __init__(self, points):
        self._pts = list(points)

    def Tessellate(self):
        return list(self._pts)


class EdgeArray(list):
    @property
    def Size(self):
        return len(self)

    def get_Item(self, i):
        return self[i]


class Face(object):
    def __init__(self, normal, loops):
        self.FaceNormal = normal
        self.Reference = Reference()
        self.EdgeLoops = EdgeArray()
        for lp in loops:
            self.EdgeLoops.append(EdgeArray(lp) if isinstance(lp, (list, tuple)) else lp)
        try:
            self.Area = 0.0
        except Exception:
            pass


class FaceArray(list):
    @property
    def Size(self):
        return len(self)


class Solid(object):
    """صلب هندسي: حجم + أوجه + حدود — بيحاكي Solid في ريفيت."""

    def __init__(self, volume=0.0, faces=None, edges=None):
        self.Volume = float(volume)
        self.Faces = FaceArray(faces or [])
        self.Edges = EdgeArray(edges or [])


class SolidElement(Element):
    """عنصر بحجم صلب حقيقي (prism) — للاختبارات اللي محتاجة هندسة مش بوكس بس."""

    def __init__(self, name, bic, polygon_mm, z0_mm, z1_mm, doc=None,
                 category=u"Structural"):
        Element.__init__(self, name, category, doc)
        self._bic = bic
        self._poly = list(polygon_mm)
        self._z0 = float(z0_mm)
        self._z1 = float(z1_mm)
        self._rebars = []
        try:
            self.Category = Category(category, bic)
        except Exception:
            pass
        #  مساحة المضلع (shoelace) بالمم²
        a = 0.0
        n = len(self._poly)
        for i in range(n):
            x1, y1 = self._poly[i]
            x2, y2 = self._poly[(i + 1) % n]
            a += x1 * y2 - x2 * y1
        self._area_mm2 = abs(a) / 2.0
        self._h_mm = abs(self._z1 - self._z0)
        vol_mm3 = self._area_mm2 * self._h_mm
        self._vol_ft3 = vol_mm3 / (304.8 ** 3)
        self._solid = None
        self._type_el = None
        self._build()

    def _build(self):
        F = 304.8

        def P(x, y, z):
            return XYZ(x / F, y / F, z / F)

        pts = [P(x, y, self._z0) for (x, y) in self._poly]
        edges_loop = [Edge([pts[i], pts[(i + 1) % len(pts)]]) for i in range(len(pts))]
        loops = [edges_loop]
        faces = [Face(XYZ(0, 0, -1), loops), Face(XYZ(0, 0, 1), loops)]
        #  أوجه جانبية باتجاهاتها الحقيقية — عشان الأبعاد والمراجع تشتغل زي ريفيت
        n = len(self._poly)
        for i in range(n):
            a, b = self._poly[i], self._poly[(i + 1) % n]
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = (dx * dx + dy * dy) ** 0.5
            if ln < 1e-9:
                continue
            nx, ny = dy / ln, -dx / ln
            side = [Edge([P(a[0], a[1], self._z0), P(b[0], b[1], self._z0)]),
                    Edge([P(b[0], b[1], self._z0), P(b[0], b[1], self._z1)]),
                    Edge([P(b[0], b[1], self._z1), P(a[0], a[1], self._z1)]),
                    Edge([P(a[0], a[1], self._z1), P(a[0], a[1], self._z0)])]
            faces.append(Face(XYZ(nx, ny, 0.0), [side]))
        edges = []
        for i in range(len(self._poly)):
            a = self._poly[i]
            b = self._poly[(i + 1) % len(self._poly)]
            edges.append(Edge([P(a[0], a[1], self._z0), P(b[0], b[1], self._z0)]))
            edges.append(Edge([P(a[0], a[1], self._z1), P(b[0], b[1], self._z1)]))
        self._solid = Solid(self._vol_ft3, faces, edges)

    def get_Geometry(self, options=None):
        return [self._solid]

    def GetTypeId(self):
        return self._type_el.Id if getattr(self, "_type_el", None) is not None else ElementId(0)

    def GetTransform(self):
        return Transform.Identity

    def get_BoundingBox(self, view=None):
        bb = BoundingBoxXYZ()
        xs = [p[0] for p in self._poly]
        ys = [p[1] for p in self._poly]
        bb.Min = XYZ(min(xs) / 304.8, min(ys) / 304.8, self._z0 / 304.8)
        bb.Max = XYZ(max(xs) / 304.8, max(ys) / 304.8, self._z1 / 304.8)
        return bb


class ImportInstance(Element):
    def __init__(self, name="DWG", doc=None):
        Element.__init__(self, name, "Import", doc)
        self._geoms = []

    def get_Geometry(self, options=None):
        return List(self._geoms)


class StairsType(Element):
    pass


class StairsRun(Element):
    @staticmethod
    def CreateStraightRun(doc, stairs_id, curve, justification):
        return StairsRun("Run", "Stairs", doc)


class StairsRunJustification(object):
    Center = "Center"
    Left = "Left"
    Right = "Right"


class StairsLanding(Element):
    @staticmethod
    def CreateSketchedLanding(doc, stairs_id, curve, width):
        return StairsLanding("Landing", "Stairs", doc)


class StairsEditScope(object):
    def __init__(self, doc, name="Stairs"):
        self.doc = doc

    def Start(self, level_id):
        return ElementId(0)

    def Commit(self, id_):
        return True

    def Cancel(self):
        return True


class FailureProcessingResult(object):
    Continue = "Continue"
    ProceedWithRollBack = "ProceedWithRollBack"


class IFailuresPreprocessor(object):
    pass


class _Create(object):
    def __init__(self, doc):
        self.doc = doc

    def NewOpening(self, *args):
        o = Opening("Opening", self.doc)
        o._opening_args = args
        bb = BoundingBoxXYZ()
        pts = [a for a in args if isinstance(a, XYZ)]
        if len(pts) >= 2:
            bb.Min = XYZ(min(p.X for p in pts), min(p.Y for p in pts), min(p.Z for p in pts))
            bb.Max = XYZ(max(p.X for p in pts), max(p.Y for p in pts), max(p.Z for p in pts))
        o._bb = bb
        self.doc.Created.append(("opening", o))
        return o

    def NewFamilyInstance(self, *args):
        fi = FamilyInstance("Instance", "Instances", doc=self.doc)
        self.doc.Created.append(("instance", fi))
        return fi

    def NewDimension(self, view, line, ref_array):
        d = Dimension("Dim", self.doc)
        d.View = view
        d.Curve = line
        d._refs = list(ref_array or [])
        self.doc.Created.append(("dimension", d))
        return d

    def NewDetailCurve(self, view, line):
        self.doc.Created.append(("detail_curve", line))
        return line

    def NewFloor(self, *args):
        f = Floor("Floor", doc=self.doc)
        self.doc.Created.append(("floor", f))
        return f


def _install_document_extras():
    def _create(self):
        if not hasattr(self, "_create_obj"):
            self._create_obj = _Create(self)
        return self._create_obj
    Document.Create = property(_create)

    def _export(self, folder, ids, options=None):
        self.Exported.append((folder, [ElementId(i).IntegerValue for i in ids], options))
        return True
    Document.Export = _export


_install_document_extras()


def __getattr__(name):
    """أي اسم ريفيت مش متعرّف: كلاس dummy عشان الـ import يمشي."""
    if name.startswith("_"):
        raise AttributeError(name)
    cls = type(name, (object,), {
        "__init__": lambda self, *a, **k: None,
        "__getattr__": lambda self, item: _DummyCall(),
    })
    globals()[name] = cls
    return cls


class _DummyCall(object):
    def __call__(self, *a, **k):
        return _DummyCall()

    def __getattr__(self, item):
        return _DummyCall()

    def __bool__(self):
        return True


# أسماء بتتستورد بـ * في المحركات: لازم تكون موجودة وقت الـ import
_PREDEFINED = [
    "DefinitionGroup", "Area", "AreaScheme", "SpatialElement", "SpatialElementBoundaryOptions",
    "RoomTag", "FilteredElementIdIterator", "ElementFilter", "ElementClassFilter",
    "ElementCategoryFilter", "LogicalOrFilter", "LogicalAndFilter", "BuiltInParameterGroup",
    "ViewDrafting", "Dimension", "DimensionType", "DetailLine", "DetailCurve", "FilledRegion",
    "FilledRegionType", "GraphicsStyle", "OverrideGraphicSettings", "Color", "Material",
    "RebarShape", "RebarShapeDefinition", "RebarShapeDrivenAccessor", "RebarConstraintsManager",
    "RebarUpdateCurvesData", "RebarFreeFormAccessor", "BarTerminationsData", "RebarDeformedBarOrientation",
    "RebarSpliceType", "RebarCrankType", "RebarSpliceGeometry", "RebarShapeConstraint",
    "ScheduleHeightsOnSheet", "TableData", "TableSectionData", "ViewScheduleExportOptions",
    "ViewPlacementOnSheetStatus", "Zone", "HVACZoneData", "Phase", "PhaseArray",
    "ParameterFilterElement", "SelectionFilterElement", "Workset", "WorksetId", "WorksharingUtils",
    "DocumentDifference", "IFCExportOptions", "ExportIFCCategoryKey", "ExportIFCCategoryInfo",
    "ProjectLocation", "SiteLocation", "WeatherStation", "SunAndShadowSettings",
    "DisplayUnitType", "FormatOptions", "Units", "UnitSystem", "DimensionType",
    "Revision", "RevisionCloud", "RevisionSettings", "ExportUtils",
    "IndependentTag", "Reference", "TagMode", "TagOrientation",
]
for _n in _PREDEFINED:
    if _n not in globals():
        globals()[_n] = type(_n, (object,), {
            "__init__": lambda self, *a, **k: None,
            "__getattr__": lambda self, item: _DummyCall(),
        })


class ViewDrafting(View):
    def __init__(self, name="Drafting", doc=None):
        View.__init__(self, name, "DraftingView", doc)

    @staticmethod
    def Create(doc, family_type_id=None):
        n = len([e for e in doc._elements if isinstance(e, ViewDrafting)]) + 1
        v = ViewDrafting("Drafting %d" % n, doc)
        doc.Created.append(("drafting", v))
        return v


class PDFExportOptions(object):
    def __init__(self):
        self.FileName = "STRUCTRA"
        self.Combine = False
        self.ColorDepth = None


class _LocPoint(object):
    def __init__(self, p):
        self.Point = p


class RevitLinkInstance(Element):
    def __init__(self, name="Link", link_doc=None, transform=None, doc=None):
        Element.__init__(self, name, "RevitLinks", doc)
        self._link_doc = link_doc
        self._transform = transform or Transform()

    def GetLinkDocument(self):
        return self._link_doc

    def GetTotalTransform(self):
        return self._transform


class Opening(Element):
    def __init__(self, name="Opening", doc=None):
        Element.__init__(self, name, "Openings", doc)
        self._bic = BuiltInCategory.OST_GenericModel
        self.Host = None
        self._bb = None

    def get_BoundingBox(self, view=None):
        return self._bb


class Revision(Element):
    """مراجعة المشروع (زي Autodesk.Revit.DB.Revision)."""
    def __init__(self, doc=None):
        Element.__init__(self, "Revision", "Revisions", doc)
        self.Number = "0"
        self.Description = ""
        self.RevisionDate = ""
        self.IssuedBy = ""
        self.IssuedTo = ""
        self.Issued = False
        self.Visibility = "CloudAndTagVisible"

    @staticmethod
    def Create(doc):
        n = len([e for e in doc._elements if isinstance(e, Revision)]) + 1
        r = Revision(doc)
        r.Number = "%d" % (n - 1)
        doc.Created.append(("revision", r))
        return r


class _Guid(object):
    def __init__(self, v):
        self._v = v

    def ToString(self):
        return self._v

    def __str__(self):
        return self._v


class ExportUtils(object):
    """GUID التصدير (نفس اللي ريفيت بيستخدمه في IFC)."""
    @staticmethod
    def GetExportId(doc, element_id):
        i = ElementId(element_id).IntegerValue
        return _Guid("3xAbc%08d-0000-4000-8000-000000000000" % (i % 100000000))


class ReferenceArray(list):
    @property
    def Size(self):
        return len(self)

    def Append(self, r):
        self.append(r)


class Reference(object):
    def __init__(self, el=None):
        self.ElementId = ElementId(getattr(el, "Id", 0) if el is not None else 0)
        self.Element = el


class TagMode(object):
    TM_ADDBY_CATEGORY = "TM_ADDBY_CATEGORY"
    TM_ADDBY_MATERIAL = "TM_ADDBY_MATERIAL"


class TagOrientation(object):
    Horizontal = "Horizontal"
    Vertical = "Vertical"
    AnyModelDirection = "AnyModelDirection"


class IndependentTag(Element):
    def __init__(self, name="Tag", doc=None):
        Element.__init__(self, name, "Tags", doc)
        self.TaggedLocalElementId = ElementId(0)

    @staticmethod
    def Create(doc, *args):
        t = IndependentTag("Tag", doc)
        doc.Created.append(("tag", t))
        return t
