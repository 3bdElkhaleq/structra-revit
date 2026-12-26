# -*- coding: utf-8 -*-
"""STRUCTRA — فتحات / Openings"""
from structra import buttons, specs

buttons.run(u"openings_proj", specs.ALL.get(u"openings_proj") or [],
            u"فتحات",
            note=u"بيقرا الأبواب من الموديل المربوط، بيدوّر على الحيطة، وبيفتح فتحة بنفس المقاس", needs_selection=False)
