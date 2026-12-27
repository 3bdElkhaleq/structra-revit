# -*- coding: utf-8 -*-
"""بديل System.Drawing."""


class Point(object):
    def __init__(self, x=0, y=0):
        self.X, self.Y = x, y

    def __repr__(self):
        return "Point(%s, %s)" % (self.X, self.Y)


class Size(object):
    def __init__(self, w=0, h=0):
        self.Width, self.Height = w, h

    def __repr__(self):
        return "Size(%s, %s)" % (self.Width, self.Height)
