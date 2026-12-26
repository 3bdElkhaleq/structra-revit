# -*- coding: utf-8 -*-
"""STRUCTRA — التعاقدي والمنفذ / Contract"""
from structra import buttons, specs

buttons.run(u"contract_exec", specs.ALL.get(u"contract_exec") or [],
            u"التعاقدي والمنفذ",
            note=u"بنود زيادة ونقص بقيمها", needs_selection=False)
