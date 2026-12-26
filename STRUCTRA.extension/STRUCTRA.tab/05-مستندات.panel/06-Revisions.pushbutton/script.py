# -*- coding: utf-8 -*-
"""STRUCTRA — المراجعات / Revisions"""
from structra import buttons, specs

buttons.run(u"revisions", specs.ALL.get(u"revisions") or [],
            u"المراجعات",
            note=u"بيستخدم Revision الحقيقي في ريفيت", needs_selection=False)
