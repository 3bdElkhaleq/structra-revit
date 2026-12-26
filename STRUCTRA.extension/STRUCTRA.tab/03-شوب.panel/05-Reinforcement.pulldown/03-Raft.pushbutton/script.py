# -*- coding: utf-8 -*-
"""STRUCTRA — اللبشة

شبكة كاملة سفلي وعلوي
"""
from structra import buttons, specs

buttons.run(u"raft", specs.ALL.get(u"raft") or [],
            u"اللبشة", note=u"شبكة كاملة سفلي وعلوي", needs_selection=True)
