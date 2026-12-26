# -*- coding: utf-8 -*-
"""بيانات العناصر المعيارية: فئة ريفيت -> كيان IFC + النوع + تصنيف Uniformat.

أسماء كيانات IFC وأنواعها من مخطط buildingSMART العام (IFC4).
أكواد Uniformat متروكة فاضية لما مش متأكد منها، وبتتظبط من
STRUCTRA_ifc_mapping.json لو مكتبه بيستخدم ترميز مختلف.
"""
import io
import json
import os

# فئة ريفيت: (كيان IFC, النوع المحدد مسبقًا, Uniformat)
CATEGORY_MAP = {
    u"OST_Walls": (u"IfcWall", u"STANDARD", u""),
    u"OST_Floors": (u"IfcSlab", u"FLOOR", u"B1010"),
    u"OST_Roofs": (u"IfcRoof", u"FLAT_ROOF", u"B1020"),
    u"OST_Ceilings": (u"IfcCovering", u"CEILING", u"C3030"),
    u"OST_StructuralColumns": (u"IfcColumn", u"COLUMN", u""),
    u"OST_Columns": (u"IfcColumn", u"COLUMN", u""),
    u"OST_StructuralFraming": (u"IfcBeam", u"BEAM", u""),
    u"OST_StructuralFoundation": (u"IfcFooting", u"PAD_FOOTING", u"A1010"),
    u"OST_Stairs": (u"IfcStair", u"STRAIGHT_RUN_STAIR", u"C2010"),
    u"OST_Ramps": (u"IfcRamp", u"STRAIGHT_RUN_RAMP", u""),
    u"OST_Doors": (u"IfcDoor", u"DOOR", u""),
    u"OST_Windows": (u"IfcWindow", u"WINDOW", u""),
    u"OST_Rooms": (u"IfcSpace", u"INTERNAL", u""),
    u"OST_Areas": (u"IfcSpace", u"GFA", u""),
    u"OST_Furniture": (u"IfcFurniture", u"NOTDEFINED", u""),
    u"OST_StairsRailing": (u"IfcRailing", u"HANDRAIL", u""),
    u"OST_GenericModel": (u"IfcBuildingElementProxy", u"NOTDEFINED", u""),
    u"OST_PlumbingFixtures": (u"IfcSanitaryTerminal", u"NOTDEFINED", u""),
    u"OST_LightingFixtures": (u"IfcLightFixture", u"NOTDEFINED", u""),
}

# تصنيف Uniformat II للأسطح والتشطيبات (بيتكتب على الغرف في بند التشطيبات)
FINISH_UNIFORMAT = {
    "floor": u"C3020",
    "wall": u"C3010",
    "ceiling": u"C3030",
}


def path(folder=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ext_root = os.path.dirname(os.path.dirname(here))
    for cand in ([os.path.join(folder, "STRUCTRA_ifc_mapping.json")] if folder else []) + \
                [os.path.join(ext_root, "STRUCTRA_ifc_mapping.json"),
                 os.path.join(os.path.expanduser("~"), "STRUCTRA_ifc_mapping.json")]:
        d = os.path.dirname(cand)
        try:
            if os.path.isdir(d) and (os.path.exists(cand) or os.access(d, os.W_OK)):
                return cand
        except Exception:
            continue
    return os.path.join(os.path.expanduser("~"), "STRUCTRA_ifc_mapping.json")


def load(file_path=None):
    """يقرا تعديلات المستخدم على الخريطة (لو موجودة)."""
    p = file_path or path()
    out = dict((k, list(v)) for k, v in CATEGORY_MAP.items())
    try:
        if os.path.exists(p):
            data = json.loads(io.open(p, encoding="utf-8").read())
            for k, v in (data or {}).items():
                if isinstance(v, (list, tuple)) and len(v) >= 2:
                    out[k] = [u"%s" % (v[0],), u"%s" % (v[1],),
                              u"%s" % (v[2] if len(v) > 2 else u"")]
    except Exception:
        pass
    return out


def save_defaults(file_path=None):
    p = file_path or path()
    try:
        d = os.path.dirname(p)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        data = dict((k, list(v)) for k, v in CATEGORY_MAP.items())
        io.open(p, "w", encoding="utf-8").write(
            u"%s\n" % json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
        return p
    except Exception:
        return None


def map_category(bic_name, table=None):
    """(كيان, نوع, uniformat) لفئة ريفيت. لو مش موجودة → (None, None, None)."""
    t = table or load()
    v = t.get(bic_name)
    if not v:
        return (None, None, None)
    return (v[0], v[1], v[2] if len(v) > 2 else u"")
