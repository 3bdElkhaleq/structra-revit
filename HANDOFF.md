# STRUCTRA — حالة التسليم (handoff)

## الحزمة
`STRUCTRA_Addin_Revit2023_v2.zip` — مبنية من شجرة العمل الحالية:
`STRUCTRA.extension/` (٤٦ زرار) + `Template/` + `dynamo_scripts/` + `STRUCTRA_template.xlsx`
+ `00_ADDIN_README.md` + `dev/tests/` (محاكي API و١١ ملف اختبار).

## المعمارية
- `lib/structra/elements/*.py` — محرك لكل زرار. توقيع موحد:
  `run(document, uidocument, overrides=None, elements=None)` وبيرجع نص التقرير.
- `lib/structra/elements/_common.py` — **الدوال المشتركة** (كانت متكررة في كل سكريبت
  دينامو، وكانت ناقصة في ١٣ موديول → NameError أول تشغيل). كل محرك شوب دروينج/نمذجة
  بيستورد منها أسماء صريحة، و`_common.set_log(LOG, doc, uidoc)` في أول `run()`
  بيربط LOG/doc/uidoc بالمحرك.
- `params.py` — مخطط البارامترات المشتركة (٥٦ بارامتر) + `preflight` + `write/read`.
- `specs.py` — حقول الفورم لكل زرار. `ui.py` — فورم winforms عربي RTL بوحدات م/سم/مم.
- `buttons.py` — تشغيل موحد: اختيار → فورم → تحويل وحدات → preflight → محرك → تقرير.
- `mapping.py` — خريطة أعمدة الإكسل (JSON قابل للتعديل).
- `boq.py` / `boq_source.py` — منطق المقايسة والمستخلص (خالص، من غير ريفيت).
- `fab.py` — وزن المتر D²/162 وتجميع الـBBS. `cutting.py` — خطة القص (FFD حتمية).
- `bcfcore.py` — BCF 2.1 zip+XML. `ifccore.py` — خريطة فئة ريفيت ← IFC.
- `groups.py` + `picker.py` — مجموعات الأدوات ونافذة WPF واحدة (RTL، ثيم فاتح،
  صف لكل أداة، فاصل، hover/pressed، عناوين أقسام). مفيش pulldowns على الريبون.
- `shd.py` + `elements/shop_drawing.py` — لوحة شوب دروينج لكل عنصر: مسقط وقطاع
  وأبعاد بالسم ومناسيب وكولات حديد من العنصر نفسه وتايتل بلوك وشيت + PDF.
- `sheet_out.py` — تقارير جدولية على شيت (Drafting View بيتشال ويتعمل من جديد = idempotent)
  + قراءة قيم من العناصر (`get_num/get_len_mm/get_txt` بتحترم `HasValue`).

## متعمل ومتجرب (١٥ ملف / ١١٤ فحص على محاكي API)
`dev/tests/run_all.py` بيشغّل: استيراد كل الموديولات (54)، فحص أسماء غير معرّفة (0)،
الفتحات، التشطيبات، المساحات، المستخلص، التعاقدي/المنفذ، BBS، خطة القص، المراجعات،
المستندات، IFC، الزمن/التكلفة، BCF، مقاول الباطن، مستوى الشركة، المخصوص، والفورم (test_ui: enum مش رقم).

## إصلاحات في خط الأساس (لازم تتذكر)
- ١٣ موديول (فتحات، شبابيك… شيتات، BBS، جداول) كانوا بينادوا `err/warn/ok/info/table/F/set_txt/…`
  مش معرّفة → NameError أول تشغيل. اتصلحوا بـ `_common`.
- ١٣ محرك تسليح كانوا بيستخدموا `re` و`unicode` من غير import (و`unicode` مش موجودة في
  CPython3) → اتضاف `import re` وشيم `unicode = str`.
- `ui.py` كان بيعيّن `ComboBox.DropDownStyle = 2` (رقم بدل `ComboBoxStyle.DropDownList`).
  ده بيشتغل في IronPython ويرمي TypeError في CPython3 (pyRevit 4.8+) → بقى enum مع fallback،
  وكل خصائص الكنترولات بتتعيّن بـ`_set()` اللي بيسقط الخاصية بدل ما يوقّع الفورم،
  ومحاكي `System.Windows.Forms` بيرفض أي رقم على خاصية enum فبيمسك الخطأ قبل الجهاز.

## قرارات مفتوحة
- سلّم اللوحات الخمس (مناقصة/تنفيذ/تنسيق/شوب/كما نُفّذ) — تصميم متفق عليه، مش مبني.
- موديول التصميم الإنشائي موقوف على نص الكود الرسمي.
- أعمدة إكسل: الافتراضي قياسي، وملف STRUCTRA_mapping.json هو مكان التعديل.

## كيف تكمّل
1. شغّل `python3 dev/tests/run_all.py` — لازم يطلع كله OK.
2. أي زرار جديد: محرك في `elements/` بنفس التوقيع + حقول في `specs.py` + pushbutton
   (bundle.yaml بعنوان «عربي / English») + اختبار في `dev/tests/`.
3. أي كتابة بارامتر: من `params.FIELDS` بس، ومن غير أسماء جديدة مخترعة.
