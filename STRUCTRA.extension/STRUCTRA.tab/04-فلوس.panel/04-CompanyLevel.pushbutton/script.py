# -*- coding: utf-8 -*-
"""STRUCTRA — مستوى الشركة / Company"""
from structra import buttons, specs

buttons.run(u"company", specs.ALL.get(u"company") or [],
            u"مستوى الشركة",
            note=u"بيصدّر ملف لكل مشروع ويجمعهم من فولدر الشركة", needs_selection=False)
