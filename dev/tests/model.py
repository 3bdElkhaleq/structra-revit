# -*- coding: utf-8 -*-
"""موديل اختبار: مشروع صغير فيه مناسيب ومحاور وحوائط وبلاطات وغرف وأبواب وشبابيك وحديد."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "mock"))

from Autodesk.Revit.DB import (Document, Level, Grid, Wall, Floor, Room, FamilyInstance,
                              XYZ, Line, Rebar, RebarBarType, ElementId, FamilySymbol,
                              TextNoteType, ViewFamilyType, ViewSheet, ViewPlan, Category,
                              BuiltInCategory)
from Autodesk.Revit.DB.Architecture import Area

FT = 304.8


def mm(v):
    return float(v) / FT


def build():
    doc = Document("SAMPLE.rvt")
    gf = Level("Ground Floor", 0.0, doc)
    f1 = Level("First Floor", 3.5, doc)
    doc.Add(gf); doc.Add(f1)

    g1 = Grid("1", XYZ(0, 0, 0), XYZ(0, mm(12000), 0), doc)
    g2 = Grid("2", XYZ(mm(4200), 0, 0), XYZ(mm(4200), mm(12000), 0), doc)
    ga = Grid("A", XYZ(0, 0, 0), XYZ(mm(9000), 0, 0), doc)
    gb = Grid("B", XYZ(0, mm(3500), 0), XYZ(mm(9000), mm(3500), 0), doc)
    for g in (g1, g2, ga, gb):
        doc.Add(g)

    # حوائط إنشائية 20 سم
    w1 = Wall("W-01", XYZ(0, 0, 0), XYZ(mm(9000), 0, 0), gf, mm(200), mm(3000), doc)
    w1._bic = BuiltInCategory.OST_Walls
    w1._p("Mark", "W-01")
    doc.Add(w1)
    w2 = Wall("W-02", XYZ(0, 0, 0), XYZ(0, mm(3500), 0), gf, mm(200), mm(3000), doc)
    w2._bic = BuiltInCategory.OST_Walls
    w2._p("Mark", "W-02")
    doc.Add(w2)

    fl = Floor("S-1", gf, doc=doc)
    fl._bic = BuiltInCategory.OST_Floors
    fl._p("Mark", "S-1")
    doc.Add(fl)

    r1 = Room("Living", "01", gf, mm(1) * 0 + 30.0, doc)
    r2 = Room("Bed 1", "02", gf, 20.0, doc)
    for r in (r1, r2):
        doc.Add(r)

    # حديد: 3 أسياخ STRUCTRA على البلاطة
    bt = RebarBarType("T16", doc)
    doc.Add(bt)
    for i in range(3):
        rb = Rebar("BM-01", bt, mm(6400), doc)
        rb._p("Comments", "STRUCTRA-%d" % (500 + i))
        rb._p("Shape", "00")
        rb._p("Quantity", 1)
        rb._p("Bar Diameter", mm(16))
        rb._p("Bar Length", mm(6400))
        rb._p("Total Length", mm(6400))
        rb._p("Host Mark", "S-1")
        rb._bic = BuiltInCategory.OST_Rebar
        doc.Add(rb)
        fl._rebars = getattr(fl, "_rebars", []) + [rb]

    # تايتل بلوك + أنواع عروض
    tb = FamilySymbol("A1 metric", "Titleblock", doc)
    doc.Add(tb)
    doc._titleblocks = [tb]
    vt = ViewFamilyType("Section", "Section", doc)
    doc.Add(vt)
    dv = ViewFamilyType("Drafting 1", "DraftingView", doc)
    doc.Add(dv)
    doc._view_types = [vt]
    tnt = TextNoteType("Text 2.5mm", doc)
    doc.Add(tnt)
    doc._text_types = [tnt]
    return doc


def build_link():
    """موديل معماري مربوط فيه أبواب وشبابيك."""
    link = Document("ARCH.rvt")
    gf = Level("Ground Floor", 0.0, link)
    link.Add(gf)
    door = FamilyInstance("D-1", "Doors", None, link)
    door._p("Mark", "D-1")
    door._p("Width", mm(1000))
    door._p("Height", mm(2100))
    door._p("Sill Height", 0.0)
    door._p("Host Wall", "W-01")
    door._host_wall = "W-01"
    door._at = (mm(2000), 0.0)
    from Autodesk.Revit.DB import _LocPoint
    door.Location = _LocPoint(XYZ(mm(2000), 0.0, 0.0))
    door._bic = BuiltInCategory.OST_Doors
    link.Add(door)
    win = FamilyInstance("W-1", "Windows", None, link)
    win._p("Mark", "W-1")
    win._p("Width", mm(1200))
    win._p("Height", mm(1500))
    win._p("Sill Height", mm(900))
    win._p("Host Wall", "W-01")
    win._host_wall = "W-01"
    win._at = (mm(5000), 0.0)
    from Autodesk.Revit.DB import _LocPoint
    win.Location = _LocPoint(XYZ(mm(5000), 0.0, 0.0))
    win._bic = BuiltInCategory.OST_Windows
    link.Add(win)
    return link


def bind_params(doc, names=None):
    """يحاكي ربط البارامترات المشتركة بالفئات (زي ما زرار STRUCTRA بيعمل)."""
    names = names or ["STRUCTRA_Area_m2", "STRUCTRA_Element_Type", "STRUCTRA_Tile_Floor_m2",
                      "STRUCTRA_Tile_Wall_m2", "STRUCTRA_Plaster_m2", "STRUCTRA_Paint_m2",
                      "STRUCTRA_Finish_Floor", "STRUCTRA_Finish_Wall", "STRUCTRA_Finish_Ceiling",
                      "STRUCTRA_Notes", "STRUCTRA_BOQ_Item", "STRUCTRA_Contract_Qty",
                      "STRUCTRA_Rate", "STRUCTRA_Executed_Qty", "STRUCTRA_Previous_Qty",
                      "STRUCTRA_Deductions", "STRUCTRA_Retention", "STRUCTRA_Net_Payable",
                      "STRUCTRA_Subcontractor", "STRUCTRA_BOQ_Unit", "STRUCTRA_Progress",
                      "STRUCTRA_IFC_Guid", "STRUCTRA_IFC_Entity", "STRUCTRA_IFC_PredefinedType", "STRUCTRA_Uniformat",
                      "STRUCTRA_OmniClass", "STRUCTRA_StartDate", "STRUCTRA_FinishDate",
                      "STRUCTRA_Status", "STRUCTRA_Cost", "STRUCTRA_BCF_Guid",
                      "STRUCTRA_Revision", "STRUCTRA_Doc_No", "STRUCTRA_Shape_Code",
                      "STRUCTRA_Bar_Mark", "STRUCTRA_Cut_Length", "STRUCTRA_Weight_kg",
                      "STRUCTRA_Dim_A", "STRUCTRA_Dim_B", "STRUCTRA_Dim_C", "STRUCTRA_Stage"]
    for e in doc._elements:
        for n in names:
            if e.LookupParameter(n) is None:
                e._p(n, None)
    return doc
