# -*- coding: utf-8 -*-
"""STRUCTRA — BCF / BCF 2.1"""
from structra import buttons, specs

buttons.run(u"bcf", specs.ALL.get(u"bcf") or [],
            u"BCF",
            note=u"الملف بيفتح في Solibri / Navisworks / BIMcollab", needs_selection=False)
