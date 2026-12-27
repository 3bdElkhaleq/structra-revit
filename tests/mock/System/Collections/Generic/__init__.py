# -*- coding: utf-8 -*-
"""بديل System.Collections.Generic.List للاختبار بره ريفيت."""
class List(list):
    def __init__(self, *args):
        if args and isinstance(args[0], (list, tuple, set)):
            list.__init__(self, args[0])
        else:
            list.__init__(self, args)

    def Add(self, item):
        self.append(item)

    @property
    def Count(self):
        return len(self)

    def get_Item(self, i):
        return self[i]
