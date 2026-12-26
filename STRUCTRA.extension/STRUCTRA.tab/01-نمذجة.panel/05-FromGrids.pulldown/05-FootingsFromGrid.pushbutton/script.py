# -*- coding: utf-8 -*-
"""STRUCTRA — قواعد من المحاور

قاعدة تحت كل عمود
"""
from structra import buttons, specs

buttons.run(u"footings_model", specs.ALL.get(u"footings_model") or [],
            u"قواعد من المحاور", note=u"قاعدة تحت كل عمود", needs_selection=False)
