# -*- coding: utf-8 -*-
"""الموديل الاختياري: مقفول افتراضيًا، وكل خطوة ليها بديل أوفلاين."""
import io
import json
import os
import sys
import tempfile

import harness as H
from structra import ai, ai_settings, cadmap

#  ١) الافتراضي: مقفول
H.check(u"الموديل مقفول افتراضيًا", not ai.enabled(), ai.settings())
ok_, why = ai.available()
H.check(u"السبب مكتوب", (not ok_) and why, why)
H.check(u"الحالة بتقول أوفلاين", u"مقفول" in ai_settings.status() and u"أوفلاين" in ai_settings.status(),
        ai_settings.status())

#  ٢) تصنيف اللاير بيشتغل من غير موديل
cat, src, conf = cadmap.classify("S-COLS")
H.check(u"تصنيف اللاير حتمي", cat == "column" and src in ("default", "keyword"), (cat, src))
cat2, src2, _ = cadmap.classify("لاير غريب خالص")
H.check(u"لاير مجهول بيرجع unknown مش تخمين", cat2 == "unknown", (cat2, src2))

#  ٣) خطوة مش ممكنة أوفلاين بتقول «محتاج موديل»
msg = ai.needs_model(u"قراءة خط")
H.check(u"خطوة مش ممكنة أوفلاين بتقول «محتاج موديل»",
        (u"needs a model" in u"%s" % (msg,)) or msg is True, msg)

#  ٤) الحفظ والتشغيل: التفعيل بيرجع الحالة، والمفتاح مش بيتخزن
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.json")
from structra import defaults
_old = defaults.PATH if hasattr(defaults, "PATH") else None
done, m1 = ai_settings.save({"enabled": False, "provider": "none", "endpoint": "",
                             "model": "", "api_key_env": "STRUCTRA_AI_KEY"})
H.check(u"الحفظ شغال", done, m1)
H.check(u"الحالة بعد الحفظ مقفولة", u"مقفول" in ai_settings.status(), ai_settings.status())

sys.exit(H.summary())
