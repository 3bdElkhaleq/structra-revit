# العائلات المطلوبة — الأسماء الإنجليزية بالظبط

السكريبتات بتشتغل على **عائلات (Families)** محمّلة في المشروع، مش In-Place.
الملف ده بيقول كل عائلة اسمها إيه، بتتلاقي فين، وإيه البديل لو مش لاقيها.

---

## 1) الملخص — إيه اللي محتاج عائلة وإيه اللي مش محتاج

| العنصر | الفئة في ريفيت | العائلة المطلوبة | السكريبتات |
|---|---|---|---|
| عمود إنشائي | Structural Columns | `Concrete-Rectangular-Column.rfa` | 15، 02 |
| كمرة | Structural Framing | `Concrete-Rectangular Beam.rfa` | 16، 03، 13 |
| ميدة | Structural Framing | نفس عائلة الكمرة | 09 |
| قاعدة منفصلة | Structural Foundations | `Concrete-Rectangular Footing.rfa` | 18، 01، 07 |
| بلاطة | Floors | **مفيش ملف** — Floor Type جوه المشروع | 17، 04، 05، 06 |
| حيطة | Walls | **مفيش ملف** — Wall Type جوه المشروع | 11، 19 |
| سلم | Stairs | **مفيش ملف** — Stairs Type جوه المشروع | 20، 12 |
| حديد التسليح | RebarBarType | **مفيش عائلة** — أنواع حديد جوه المشروع (T10 … T25) | 01 → 13 |

يعني **3 ملفات عائلات بس** انت محتاج تحمّلها. الباقي إما System Family (موجود
افتراضيًا في أي مشروع) أو أنواع بتتعمل جوه المشروع.

---

## 2) مكان المكتبة على الجهاز

مكتبة المحتوى بتتسطّب في المسار اللي اتحدد وقت تسطيب ريفيت. الافتراضي:

```
C:\ProgramData\Autodesk\RVT 2023\
        ├── Libraries\        ← ملفات العائلات (.rfa)
        ├── Family Templates\ ← قوالب العائلات (.rft)
        └── Templates\        ← قوالب المشاريع (.rte)
```

جوه `Libraries\` الفولدر بيعتمد على حزمة المحتوى اللي مسطبة:

| حزمة المحتوى | مسار المكتبة |
|---|---|
| US English (مترية) | `Libraries\English\US\` |
| UK English | `Libraries\English\UK\` |
| **International English – Egypt** | `Libraries\English\Egypt\` |
| US English (إمبراطوري) | `Libraries\English-Imperial\` |

**لينا إحنا: حزمة "International English – Egypt"** أو US English المترية —
الاتنين فيهم عائلات خرسانة مسلحة بالمليمتر.

قوالب العائلات (لو هتعمل عائلة بنفسك):
`C:\ProgramData\Autodesk\RVT 2023\Family Templates\English_I\`
(أو `Family Templates\English\` حسب النسخة).

المصدر: صفحة أوتوديسك «Autodesk Revit 2023 Content» (فيها جدول كل حزمة ومسارها
ولينك تحميلها) — https://www.autodesk.com/support/technical/article/caas/tsarticles/ts/5lnBwHsSn1OTRqm1EwYZZ5.html

ومسارات الملفات الافتراضية:
https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/Default-paths-of-support-files.html

---

## 3) لو المكتبة مش مسطبة أصلًا

1. افتح صفحة المحتوى: https://www.autodesk.com/support/technical/article/caas/tsarticles/ts/5lnBwHsSn1OTRqm1EwYZZ5.html
2. نزّل **International English – Egypt** (أو **US English** — فيها المترية
   والإمبراطوري، خد المترية).
3. سطّبها على نفس مسار محتوى ريفيت 2023.
4. صفحة تنزيل المحتوى العامة (لو اللينك فوق اتغيّر):
   https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/Where-to-find-Revit-Content-Libraries-to-download.html

بعد التسطيب: جوه ريفيت → **Insert → Load Family** → اختار الفولدر → الفئة →
`Concrete` → الملف. (أو Right click على الـ Project Browser → Load Family.)

---

## 4) العائلات الثلاثة بالتفصيل

### أ) عمود: `Concrete-Rectangular-Column.rfa`
- **الفولدر:** `Libraries\<حزمتك>\Structural Columns\Concrete\`
- **الفئة:** Structural Columns
- **البارامترات المطلوبة:** `b` (العرض)، `h` (العمق) — أو `Width` / `Depth`
- **البديل لو مش موجود:**
  - `M_Concrete-Rectangular-Column.rfa` (نفس العائلة بأسماء النسخ الأقدم)
  - أي عائلة تانية في **Structural Columns** — السكريبت بياخدها
  - لو مفيش ولا واحدة: Family Editor من قالب `Structural Columns.rft` وحدد
    الفئة Structural Columns + بارامترات b و h

### ب) كمرة: `Concrete-Rectangular Beam.rfa`
> لاحظ المسافة في الاسم بين `Rectangular` و `Beam`.

- **الفولدر:** `Libraries\<حزمتك>\Structural Framing\Concrete\`
- **الفئة:** Structural Framing
- **البارامترات المطلوبة:** `b` (العرض)، `d` (العمق) — أو `Width` / `Depth`
- **البديل:** `M_Concrete-Rectangular Beam.rfa`، أو أي عائلة Structural Framing،
  أو قالب `Structural Framing - Beams and Braces.rft`
- نفس العائلة دي بتتستخدم للميدات (سكريبت 09)

### ج) قاعدة: `Concrete-Rectangular Footing.rfa`
- **الفولدر:** `Libraries\<حزمتك>\Structural Foundations\Concrete\`
- **الفئة:** Structural Foundations
- **البارامترات المطلوبة:** `b` (العرض)، `l` (الطول)، `t` (السمك)
- **البديل:** في مكتبات أوتوديسك القديمة نفس الفكرة باسم
  `Footing-Rectangular.rfa`، وكمان `Concrete-Stepped Footing.rfa`.
  **أي عائلة في Structural Foundations شغالة** — السكريبت بيدور على الأسماء
  اللي فوق الأول، ولو ملقاهاش بياخد أول عائلة في نفس الفئة.
- لو مفيش ولا واحدة: قالب `Structural Foundation.rft` → الفئة Structural
  Foundations → بارامترات b و l و t.

---

## 5) إزاي تعرف إن العائلة مناسبة قبل ما تشغّل

افتح العائلة في المشروع → **Edit Type** → شوف بارامترات النوع:

- لازم يكون فيه بارامتر طول للعرض (`b` أو `Width`)
- وبارامتر طول للتاني (`h` / `d` / `l`)
- والقاعدة كمان بارامتر سمك (`t` أو `Thickness`)

لو الأسماء مختلفة، عندك اختيارين:

1. **الأسهل:** ضيف اسم عائلتك في القايمة اللي في أول السكريبت:
   `B_PARAMS` / `H_PARAMS` / `D_PARAMS` / `L_PARAMS` / `T_PARAMS`.
2. أو غيّر اسم البارامتر في العائلة نفسها لـ `b` / `h` / `d` / `l` / `t`.

ولو السكريبت ملوش بارامتر مناسب، **مش بيحط مقاس غلط** — بيكتب تحذير باسم
المقاس اللي مش لاقيه ويكمّل.

---

## 6) أسماء العائلات اللي السكريبت بيدور عليها

كل سكريبت بيدور على الأسماء دي بالترتيب (تقدر تضيف اسم عائلتك في CONFIG):

| السكريبت | المفتاح في CONFIG | الأسماء |
|---|---|---|
| 15 | `column_family_pref` | Concrete-Rectangular-Column، M_Concrete-Rectangular-Column، Rectangular Column، عمود خرسانة |
| 16 | `beam_family_pref` | Concrete-Rectangular Beam، M_Concrete-Rectangular Beam، Rectangular Beam، كمرة خرسانة |
| 18 | `footing_family_pref` | Concrete-Rectangular Footing، M_Concrete-Rectangular Footing، Rectangular Footing، قاعدة خرسانة |

**لو مفيش أي عائلة في الفئة أصلًا**، السكريبت بيقف ويكتبلك اسم ملف العائلة
اللي تحمّله — مش بيرمي Error ومش بيكمّل بعناصر غلط.

---

## 7) أنواع الحديد (مش عائلة)

سكريبتات التسليح (01 → 13) محتاجة أنواع حديد في المشروع بالأقطار اللي في
شيتك (T10، T12، T16، T20، T25…). دي **مش عائلات** — دي RebarBarType جوه
المشروع:

- موجودة افتراضيًا في أي مشروع (T8 لحد T32).
- لو قطر مش موجود: اختار أي حديد في المشروع → **Edit Type** → **Duplicate** →
  غيّر `Bar Diameter` (وقطر الانحناء هيتظبط من السكريبت حسب بند 3-3).
- سكريبت التسليح بيقولك بالاسم لو القطر مش موجود ويكمّل باقي العناصر.

---

## 8) تحقق سريع بعد التحميل (دقيقتين)

1. شغّل **14_levels_and_grids.py** → لازم يقولك عدد المحاور والمسافات.
2. شغّل **15_columns_from_grid.py** → أول سطر في التقرير بيقول:
   «عائلة الأعمدة المستخدمة: <اسم العائلة> / <اسم النوع>».
   لو الاسم صح، يبقى العائلة اتقرأت تمام.
3. شغّل **18_footings_from_grid.py** بنفس الطريقة للقواعد.

لو أي واحد قال «مفيش أي عائلة … في المشروع»، يبقى العائلة مش محمّلة في
**المشروع** (مش كفاية تكون موجودة على الجهاز — لازم Load Family جوه المشروع).
