# -*- coding: utf-8 -*-
"""STRUCTRA — بيانات IFC / IFC Data"""
from structra import buttons, specs

buttons.run(u"ifc_data", specs.ALL.get(u"ifc_data") or [],
            u"بيانات IFC",
            note=u"الخريطة قابلة للتعديل في STRUCTRA_ifc_mapping.json", needs_selection=False)
