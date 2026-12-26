# -*- coding: utf-8 -*-
"""STRUCTRA — خطة القص / Cutting Plan"""
from structra import buttons, specs

buttons.run(u"cutting_plan", specs.ALL.get(u"cutting_plan") or [],
            u"خطة القص / Cutting Plan",
            note=u"نفس الـBBS = نفس الخطة. بتحدد سيخ المخزن وأقل باقي تحتفظ بيه.",
            needs_selection=False)
