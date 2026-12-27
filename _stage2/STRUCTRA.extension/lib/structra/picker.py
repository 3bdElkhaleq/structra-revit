# -*- coding: utf-8 -*-
"""نافذة اختيار أداة من مجموعة — WPF، عربي RTL، ثيم فاتح، لون STRUCTRA.

كل أداة في صف لوحدها: أيقونة على اليمين، الاسم العربي وتحته الإنجليزي،
خط فاصل رقيق بين الصفوف، مساحة فوق وتحت النص، وتفاعل واضح للماوس (hover/pressed).
القوايم الطويلة بتتقسم بعناوين عربية صغيرة.
"""
import os

TEAL = "#0F7B6C"
TEAL_SOFT = "#E8F5F2"
TEAL_PRESS = "#D3EAE5"
BG = "#F6F7F8"
CARD = "#FFFFFF"
TEXT = "#212529"
MUTED = "#6C757D"
BORDER = "#E3E7EA"
ROW_H = 58


def _icon_path(kind):
    from structra import groups
    return groups.icon_path(kind)


def _wpf(title_ar, title_en, items, sections):
    import clr
    clr.AddReference("PresentationFramework")
    clr.AddReference("PresentationCore")
    clr.AddReference("WindowsBase")

    from System import Uri
    from System.Windows import (Window, Thickness, FlowDirection, WindowStartupLocation,
                                HorizontalAlignment, VerticalAlignment, CornerRadius,
                                GridLength, GridUnitType, GridResizeBehavior)
    from System.Windows.Controls import (StackPanel, ScrollViewer, Button, Image, TextBlock,
                                         Border, Orientation, Grid, ColumnDefinition)
    from System.Windows.Media import (SolidColorBrush, ColorConverter, Stretch,
                                      BitmapEffects)
    from System.Windows.Media.Imaging import BitmapImage

    def brush(hexcolor):
        return SolidColorBrush(ColorConverter.ConvertFromString(hexcolor))

    win = Window()
    win.Title = u"STRUCTRA — %s" % (title_ar,)
    win.Width = 460
    win.MaxHeight = 660
    win.SizeToContent = 2  # Height
    win.Background = brush(BG)
    win.FlowDirection = FlowDirection.RightToLeft
    win.WindowStartupLocation = WindowStartupLocation.CenterScreen

    root = StackPanel()
    root.Margin = Thickness(14, 12, 14, 12)

    # ---- الترويسة
    head = Border()
    head.Background = brush(CARD)
    head.BorderBrush = brush(BORDER)
    head.BorderThickness = Thickness(1)
    head.CornerRadius = CornerRadius(8)
    head.Padding = Thickness(14, 10, 14, 10)
    head.Margin = Thickness(0, 0, 0, 12)
    hp = StackPanel()
    bar = Border()
    bar.Background = brush(TEAL)
    bar.Height = 3
    bar.Width = 42
    bar.CornerRadius = CornerRadius(2)
    bar.HorizontalAlignment = HorizontalAlignment.Right
    bar.Margin = Thickness(0, 0, 0, 8)
    hp.Children.Add(bar)
    t1 = TextBlock()
    t1.Text = title_ar
    t1.FontSize = 19
    t1.FontWeight = 700
    t1.Foreground = brush(TEXT)
    t2 = TextBlock()
    t2.Text = title_en
    t2.FontSize = 12
    t2.Foreground = brush(MUTED)
    t2.Margin = Thickness(0, 3, 0, 0)
    hp.Children.Add(t1)
    hp.Children.Add(t2)
    head.Child = hp
    root.Children.Add(head)

    state = {"picked": None}

    def make_row(entry):
        ar, en, engine, spec_key, icon, note, preset = entry

        outer = Border()
        outer.Background = brush(CARD)
        outer.BorderBrush = brush(BORDER)
        outer.BorderThickness = Thickness(1)
        outer.CornerRadius = CornerRadius(7)
        outer.Margin = Thickness(0, 0, 0, 6)
        outer.MinHeight = ROW_H

        btn = Button()
        btn.Background = brush(CARD)
        btn.BorderThickness = Thickness(0)
        btn.Padding = Thickness(12, 10, 12, 10)
        btn.HorizontalContentAlignment = HorizontalAlignment.Stretch

        grid = Grid()
        c0 = ColumnDefinition()
        c0.Width = GridLength(44)
        c1 = ColumnDefinition()
        c1.Width = GridLength(1, GridUnitType.Star)
        grid.ColumnDefinitions.Add(c0)
        grid.ColumnDefinitions.Add(c1)

        pic = Image()
        pic.Width = 30
        pic.Height = 30
        pic.Stretch = Stretch.Uniform
        pic.HorizontalAlignment = HorizontalAlignment.Center
        pic.VerticalAlignment = VerticalAlignment.Center
        p = _icon_path(icon)
        if p and os.path.exists(p):
            bmp = BitmapImage()
            bmp.BeginInit()
            bmp.UriSource = Uri(p)
            bmp.CacheOption = 1
            bmp.EndInit()
            pic.Source = bmp
        Grid.SetColumn(pic, 0)
        grid.Children.Add(pic)

        texts = StackPanel()
        texts.VerticalAlignment = VerticalAlignment.Center
        a = TextBlock()
        a.Text = ar
        a.FontSize = 14
        a.FontWeight = 600
        a.Foreground = brush(TEXT)
        b = TextBlock()
        b.Text = en
        b.FontSize = 11
        b.Foreground = brush(MUTED)
        b.Margin = Thickness(0, 2, 0, 0)
        texts.Children.Add(a)
        texts.Children.Add(b)
        Grid.SetColumn(texts, 1)
        grid.Children.Add(texts)

        btn.Content = grid

        def on_enter(sender, args):
            btn.Background = brush(TEAL_SOFT)

        def on_leave(sender, args):
            btn.Background = brush(CARD)

        def on_down(sender, args):
            btn.Background = brush(TEAL_PRESS)

        def on_up(sender, args):
            btn.Background = brush(TEAL_SOFT)

        def on_click(sender, args, e=entry):
            state["picked"] = e
            win.Close()

        btn.MouseEnter += on_enter
        btn.MouseLeave += on_leave
        btn.PreviewMouseLeftButtonDown += on_down
        btn.PreviewMouseLeftButtonUp += on_up
        btn.Click += on_click

        outer.Child = btn
        return outer

    for sec_title, i0, i1 in sections:
        if sec_title:
            hdr = TextBlock()
            hdr.Text = sec_title
            hdr.FontSize = 12
            hdr.FontWeight = 700
            hdr.Foreground = brush(TEAL)
            hdr.Margin = Thickness(4, 10, 4, 6)
            root.Children.Add(hdr)
        for entry in items[i0:i1]:
            root.Children.Add(make_row(entry))

    foot = TextBlock()
    foot.Text = u"اختار أداة — Esc للإلغاء"
    foot.FontSize = 11
    foot.Foreground = brush(MUTED)
    foot.Margin = Thickness(4, 10, 4, 0)
    root.Children.Add(foot)

    scroller = ScrollViewer()
    scroller.VerticalScrollBarVisibility = 2  # Auto
    scroller.Content = root
    win.Content = scroller
    win.ShowDialog()
    return state["picked"]


def _winforms(title_ar, title_en, items):
    import clr
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Windows.Forms import (Form, ListBox, Button, Label, DialogResult,
                                      FormBorderStyle, FormStartPosition, RightToLeft,
                                      SelectionMode, DrawMode)
    from System.Drawing import Point, Size

    form = Form()
    form.Text = u"STRUCTRA — %s" % (title_ar,)
    form.Width = 470
    form.Height = 560
    form.RightToLeft = RightToLeft.Yes
    form.RightToLeftLayout = True
    form.FormBorderStyle = FormBorderStyle.FixedDialog
    form.StartPosition = FormStartPosition.CenterScreen

    lb = ListBox()
    lb.Location = Point(12, 12)
    lb.Size = Size(430, 440)
    lb.ItemHeight = 42
    lb.SelectionMode = SelectionMode.One
    for entry in items:
        lb.Items.Add(u"%s\n%s" % (entry[0], entry[1]))
    form.Controls.Add(lb)

    ok = Button()
    ok.Text = u"تشغيل"
    ok.Location = Point(250, 464)
    ok.Size = Size(90, 30)
    ok.DialogResult = DialogResult.OK
    form.Controls.Add(ok)
    cancel = Button()
    cancel.Text = u"إلغاء"
    cancel.Location = Point(350, 464)
    cancel.Size = Size(90, 30)
    cancel.DialogResult = DialogResult.Cancel
    form.Controls.Add(cancel)
    form.AcceptButton = ok
    form.CancelButton = cancel

    if form.ShowDialog() != DialogResult.OK:
        return None
    i = lb.SelectedIndex
    if i is None or i < 0:
        return None
    return items[i]


def choose(title_ar, title_en, items, sections=None):
    if sections is None:
        sections = [(None, 0, len(items))]
    try:
        return _wpf(title_ar, title_en, items, sections)
    except Exception:
        pass
    try:
        return _winforms(title_ar, title_en, items)
    except Exception:
        return None
