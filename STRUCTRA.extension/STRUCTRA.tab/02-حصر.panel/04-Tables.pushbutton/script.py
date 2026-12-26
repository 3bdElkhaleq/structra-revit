# -*- coding: utf-8 -*-
"""STRUCTRA — الجداول / Schedules"""
from structra import buttons, specs

buttons.run(u"bbs_schedule", specs.ALL.get(u"bbs_schedule") or [],
            u"الجداول", note=u"جدول التسليح العام (Schedule)", needs_selection=False)
