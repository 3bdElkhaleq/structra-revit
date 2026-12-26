# -*- coding: utf-8 -*-
"""STRUCTRA — مخصوص / Custom"""
from structra import buttons, specs

buttons.run(u"custom", specs.ALL.get(u"custom") or [],
            u"مخصوص",
            note=u"بيعرض المسار وبصمة الملف وأول سطور قبل التنفيذ", needs_selection=False)
