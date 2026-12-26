# -*- coding: utf-8 -*-
"""STRUCTRA — الزمن والتكلفة / 4D-5D"""
from structra import buttons, specs

buttons.run(u"time_cost", specs.ALL.get(u"time_cost") or [],
            u"الزمن والتكلفة",
            note=u"الحالة بتتحسب بالنسبة لتاريخ مرجعي بتحدده", needs_selection=False)
