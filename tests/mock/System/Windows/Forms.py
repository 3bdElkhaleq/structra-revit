# -*- coding: utf-8 -*-
"""بديل System.Windows.Forms — صارم زي .NET الحقيقي في نقطة الـenums.

الهدف: أي كود بيعيّن رقم بدل enum (زي DropDownStyle = 2) يرمي TypeError هنا
في المحاكي، مش على جهاز المستخدم.
"""


class _Enum(object):
    def __init__(self, name, value):
        self._name = name
        self.value = value

    def __repr__(self):
        return "%s.%s" % (self.__class__.__name__, self._name)

    def __eq__(self, o):
        return isinstance(o, _Enum) and o.value == self.value and \
            o.__class__ is self.__class__

    def __hash__(self):
        return hash((self.__class__.__name__, self.value))


class ComboBoxStyle(_Enum):
    Simple = None
    DropDown = None
    DropDownList = None


ComboBoxStyle.Simple = ComboBoxStyle("Simple", 0)
ComboBoxStyle.DropDown = ComboBoxStyle("DropDown", 1)
ComboBoxStyle.DropDownList = ComboBoxStyle("DropDownList", 2)


class DialogResult(_Enum):
    pass


setattr(DialogResult, "None", DialogResult("None", 0))
DialogResult.OK = DialogResult("OK", 1)
DialogResult.Cancel = DialogResult("Cancel", 2)
DialogResult.Yes = DialogResult("Yes", 6)
DialogResult.No = DialogResult("No", 7)


class FormBorderStyle(_Enum):
    pass


setattr(FormBorderStyle, "None", FormBorderStyle("None", 0))
FormBorderStyle.FixedDialog = FormBorderStyle("FixedDialog", 3)
FormBorderStyle.Sizable = FormBorderStyle("Sizable", 2)


class FormStartPosition(_Enum):
    pass


FormStartPosition.CenterScreen = FormStartPosition("CenterScreen", 1)
FormStartPosition.WindowsDefaultLocation = FormStartPosition("WindowsDefaultLocation", 0)


class AutoScaleMode(_Enum):
    pass


AutoScaleMode.Font = AutoScaleMode("Font", 3)
setattr(AutoScaleMode, "None", AutoScaleMode("None", 0))


class RightToLeft(_Enum):
    pass


RightToLeft.Yes = RightToLeft("Yes", 1)
RightToLeft.No = RightToLeft("No", 0)


class MessageBoxButtons(_Enum):
    pass


MessageBoxButtons.OK = MessageBoxButtons("OK", 0)
MessageBoxButtons.YesNo = MessageBoxButtons("YesNo", 4)


class MessageBoxIcon(_Enum):
    pass


MessageBoxIcon.Information = MessageBoxIcon("Information", 64)
MessageBoxIcon.Warning = MessageBoxIcon("Warning", 48)
MessageBoxIcon.Question = MessageBoxIcon("Question", 32)


_ENUM_PROPS = {
    "DropDownStyle": ComboBoxStyle,
    "DialogResult": DialogResult,
    "FormBorderStyle": FormBorderStyle,
    "StartPosition": FormStartPosition,
    "AutoScaleMode": AutoScaleMode,
    "RightToLeft": RightToLeft,
}


class Control(object):
    """كنترول بقواعد صارمة على خصائص الـenum."""

    def __init__(self):
        object.__setattr__(self, "_props", {})

    def __setattr__(self, name, value):
        if name.startswith("_"):
            object.__setattr__(self, name, value)
            return
        enum = _ENUM_PROPS.get(name)
        if enum is not None and not isinstance(value, enum):
            if isinstance(value, int):
                raise TypeError(
                    "Cannot convert numeric value %s to %s. The value must be zero."
                    % (value, enum.__name__))
            raise TypeError("Cannot convert %r to %s" % (value, enum.__name__))
        self._props[name] = value

    def __getattr__(self, name):
        if name in self._props:
            return self._props[name]
        raise AttributeError(name)


class ControlCollection(list):
    def Add(self, c):
        self.append(c)


class _Items(list):
    def Add(self, item):
        self.append(item)


class Form(Control):
    def __init__(self):
        Control.__init__(self)
        self._props["Controls"] = ControlCollection()
        self._props["DialogResult"] = getattr(DialogResult, "None")

    def ShowDialog(self):
        return DialogResult.OK


class Label(Control):
    pass


class TextBox(Control):
    def __init__(self):
        Control.__init__(self)
        self._props["Text"] = ""


class CheckBox(Control):
    def __init__(self):
        Control.__init__(self)
        self._props["Checked"] = False


class ComboBox(Control):
    def __init__(self):
        Control.__init__(self)
        self._props["Items"] = _Items()
        self._props["SelectedItem"] = None
        self._props["DropDownStyle"] = ComboBoxStyle.DropDown

    def __setattr__(self, name, value):
        if name == "SelectedItem":
            if value is not None and value not in self._props.get("Items", []):
                raise ValueError("SelectedItem must be in Items")
            self._props[name] = value
            return
        Control.__setattr__(self, name, value)


class Button(Control):
    pass


class OpenFileDialog(Control):
    def __init__(self):
        Control.__init__(self)
        self._props["FileName"] = ""
        self._props["Filter"] = ""
        self._props["Title"] = ""

    def ShowDialog(self):
        return DialogResult.Cancel


class MessageBox(object):
    shown = []

    @staticmethod
    def Show(text, caption="", buttons=None, icon=None):
        MessageBox.shown.append((text, caption))
        return DialogResult.Yes if buttons == MessageBoxButtons.YesNo else DialogResult.OK
