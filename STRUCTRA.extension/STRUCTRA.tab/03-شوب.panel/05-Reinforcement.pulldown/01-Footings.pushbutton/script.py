# -*- coding: utf-8 -*-
"""STRUCTRA — تسليح القواعد المنفصلة

شبكات سفلية وعلوية + روابط + BBS
"""
from structra import buttons, specs

buttons.run(u"footings", specs.ALL.get(u"footings") or [],
            u"تسليح القواعد المنفصلة", note=u"شبكات سفلية وعلوية + روابط + BBS", needs_selection=True)
