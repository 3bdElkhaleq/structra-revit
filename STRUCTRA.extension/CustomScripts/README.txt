حط هنا سكريبتاتك .py اللي زرار «مخصوص / Custom» هيشغّلها.

كل سكريبت بيشتغل في نطاق فيه:
  doc        = مستند ريفيت الحالي
  uidoc      = الواجهة (للاختيار)
  structra   = مكتبة الإضافة
  params     = structra.params (كتابة بارامترات STRUCTRA)
  sheet_out  = structra.sheet_out (قراءة قيم + جداول على شيت)

مثال بسيط:

    from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory
    from structra import params as sp

    walls = FilteredElementCollector(doc).OfCategory(
        BuiltInCategory.OST_Walls).WhereElementIsNotElementType().ToElements()

    for w in walls:
        sp.write(w, {"STRUCTRA_Notes": "اتظبط من المخصوص"})

قبل التنفيذ الزرار بيعرض:
  - مسار الملف
  - بصمة SHA-256
  - أول سطور من الكود
ويطلب تأكيد. وأي سكريبت فيه نداء شبكة (socket / urllib / requests / http)
مش هيشتغل إلا لو فعّلت «اسمح بالشبكة» بنفسك.
