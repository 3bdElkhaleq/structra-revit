# -*- coding: utf-8 -*-
"""فاحص واجهة ريفيت: كل استدعاء في كود الإضافة لازم يكون موجود فعلاً في
RevitAPI.dll / RevitAPIUI.dll / WPF / WinForms (2023).

بيمسك الحالات اللي وقعت قبل كده:
  - عضو موجود في WinForms ومش موجود في WPF (أو العكس)
  - قيمة enum مش من الـenum
  - خاصية للقراءة فقط بيتحاول يكتبها
  - constructor / overload بعدد معاملات مش موجود
"""
import ast
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SURFACE = os.path.join(HERE, "surface.json")
SURFACE_GZ = os.path.join(HERE, "surface.json.gz")
def _find_lib():
    env = os.environ.get("STRUCTRA_LIB")
    if env:
        return env
    base = HERE
    for _ in range(4):
        cand = os.path.join(base, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        base = os.path.dirname(base)
    return os.path.join(os.path.dirname(HERE), "STRUCTRA.extension", "lib")


LIB = _find_lib()

_DATA = None


def data():
    global _DATA
    if _DATA is None:
        if os.path.exists(SURFACE):
            _DATA = json.load(io.open(SURFACE, encoding="utf-8"))
        else:
            import gzip
            with gzip.open(SURFACE_GZ, "rb") as f:
                _DATA = json.loads(f.read().decode("utf-8"))
    return _DATA


def all_types():
    out = {}
    for grp in data().values():
        for full, e in grp.items():
            out.setdefault(full.split(".")[-1], []).append(full)
    return out


TYPES_BY_SHORT = None


def short_map():
    global TYPES_BY_SHORT
    if TYPES_BY_SHORT is None:
        TYPES_BY_SHORT = all_types()
    return TYPES_BY_SHORT


def find_type(full):
    for grp in data().values():
        if full in grp:
            return grp[full]
    return None


def with_bases(full, depth=8):
    """النوع + كل آبائه (الوراثة: الخاصية ممكن تكون على الأب)."""
    out = []
    seen = set()
    cur = full
    while cur and cur not in seen and len(out) < depth:
        seen.add(cur)
        e = find_type(cur)
        if not e:
            break
        out.append(e)
        cur = e.get("base")
    return out


def has_member(full, name, kind=None):
    for e in with_bases(full):
        if kind in (None, "method") and name in e["methods"]:
            return ("method", e["methods"][name])
        if kind in (None, "prop") and name in e["props"]:
            return ("prop", e["props"][name])
        if kind in (None, "field") and name in e["fields"]:
            return ("field", e["fields"][name])
        if kind in (None, "event") and name in (e.get("events") or {}):
            return ("event", True)
    #  نوع متداخل (nested type): SpecTypeId.Int / SpecTypeId.String
    ns = full.rsplit(".", 1)[0]
    for cand in (full + "." + name, ns + "." + name):
        if find_type(cand):
            return ("type", True)
    return None


def resolve(short, prefer=()):
    """أسماء كاملة محتملة للاسم المختصر، مع تفضيل مساحات معينة."""
    cands = list(short_map().get(short, []))
    if not cands:
        return []
    out = []
    for p in prefer:
        out.extend([c for c in cands if c.startswith(p)])
    out.extend([c for c in cands if c not in out])
    return out


ENUM_HINTS = ("BuiltInCategory", "BuiltInParameter", "ViewDetailLevel", "RebarStyle",
              "RebarHookOrientation", "GridUnitType", "FlowDirection", "HorizontalAlignment",
              "VerticalAlignment", "WindowStartupLocation", "FormBorderStyle",
              "FormStartPosition", "RightToLeft", "DialogResult", "MessageBoxButtons",
              "MessageBoxIcon", "SelectionMode", "DrawMode", "Stretch", "Orientation",
              "ViewFamily", "CategoryType", "TagOrientation")


class Checker(object):
    def __init__(self):
        self.problems = []
        self.checked = 0

    def add(self, path, line, msg):
        self.problems.append((os.path.basename(path), line, msg))

    # ---- أنواع المتغيرات داخل الدالة
    def scope_types(self, fn):
        types = {}
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                f = node.value.func
                name = None
                if isinstance(f, ast.Name):
                    name = f.id
                if name and name in getattr(self, "_local", set()):
                    continue
                if name:
                    cands = resolve(name)
                    if cands:
                        for t in node.targets:
                            if isinstance(t, ast.Name):
                                #  المتغير ممكن ياخد أكتر من نوع (فروع مختلفة)
                                types[t.id] = list(types.get(t.id, [])) + [
                                    c for c in cands if c not in types.get(t.id, [])]
        return types

    def check_file(self, path):
        src = io.open(path, encoding="utf-8").read()
        self._local = set()
        try:
            tree = ast.parse(src)
        except Exception as ex:
            self.add(path, 0, u"مش قادر أقرا الملف: %s" % (ex,))
            return
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                self._local.add(node.name)
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.Module)):
                continue
            types = self.scope_types(fn) if isinstance(fn, ast.FunctionDef) else {}
            prefer_fn = []
            for _n in ast.walk(fn):
                if isinstance(_n, ast.ImportFrom) and _n.module:
                    prefer_fn.append(_n.module)
            if prefer_fn and types:
                fixed = {}
                for k, cands in types.items():
                    pre = [c for c in cands if any(c.startswith(p + ".") for p in prefer_fn)]
                    fixed[k] = pre + [c for c in cands if c not in pre]
                types = fixed
            #  استيرادات الدالة (بتحدد مساحة الأسماء المفضلة)
            prefer = []
            for node in ast.walk(fn):
                if isinstance(node, ast.ImportFrom) and node.module:
                    prefer.append(node.module)
                    for a in node.names:
                        if a.name in ("*",):
                            continue
                        types[a.asname or a.name] = resolve(a.name, prefer=[node.module])
            self._call_funcs = set()
            for node in ast.walk(fn):
                if isinstance(node, ast.Call):
                    self._call_funcs.add(id(node.func))
            self._assign_targets = set()
            for node in ast.walk(fn):
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Attribute):
                            self._assign_targets.add(id(t))
                elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Attribute):
                    self._assign_targets.add(id(node.target))
            for node in ast.walk(fn):
                self.check_node(path, node, types)

    def check_node(self, path, node, types):
        #  ١) Enum.Member (أي enum معروف، مش بس القائمة) — مش استدعاء دالة
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and \
                id(node) not in getattr(self, "_call_funcs", set()):
            base = node.value.id
            enum_like = False
            if base not in ENUM_HINTS:
                for full in resolve(base)[:4]:
                    e = find_type(full)
                    if e and (e.get("base") or "").endswith("System.Enum"):
                        enum_like = True
                        break
            if base in ENUM_HINTS or enum_like:
                cands = resolve(base)
                self.checked += 1
                ok = False
                for c in cands:
                    e = find_type(c)
                    if e and node.attr in e["fields"]:
                        ok = True
                        break
                if not ok and cands:
                    self.add(path, node.lineno,
                             u"%s.%s — القيمة مش موجودة في الـenum (2023)" % (base, node.attr))
                return

        #  ٢) استدعاء دالة/constructor على نوع معروف
        if isinstance(node, ast.Call):
            fn = node.func
            npos = len([a for a in node.args if not isinstance(a, ast.Starred)])
            nkw = len(node.keywords)
            name = None
            owner = None
            is_ctor_call = False
            if isinstance(fn, ast.Name):
                name = fn.id
                if resolve(name):
                    #  اسم نوع معروف => constructor (مش متغير)
                    owner = None
                    is_ctor_call = True
                else:
                    owner = types.get(name)
            elif isinstance(fn, ast.Attribute):
                name = fn.attr
                if isinstance(fn.value, ast.Name):
                    owner = types.get(fn.value.id)
                    if not owner and resolve(fn.value.id):
                        #  نداء static على اسم نوع: ViewSchedule.CreateSchedule(...)
                        owner = resolve(fn.value.id)
            if not name:
                return
            if owner:
                self.check_member_call(path, node, name, owner, npos, nkw, is_ctor=False)
            elif is_ctor_call:
                cands = resolve(name)
                if cands:
                    self.check_member_call(path, node, name, cands, npos, nkw, is_ctor=True)

        #  ٣) قراءة/كتابة خاصية على كائن معروف النوع
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            owner = types.get(node.value.id)
            if owner:
                self.check_prop(path, node, owner,
                                assigning=(id(node) in getattr(self, "_assign_targets", set())))

    def check_member_call(self, path, node, name, owner, npos, nkw, is_ctor):
        self.checked += 1
        best = None
        for full in owner:
            e = find_type(full)
            if not e:
                continue
            if is_ctor and full.split(".")[-1] == name:
                ct = None
                for b in with_bases(full):
                    ct = b["methods"].get(".ctor") or b["methods"].get("ctor")
                    if ct:
                        break
                if not ct:
                    return
                args = ct["args"]
                if not args:
                    return
                if not (npos > max(args) or (npos + nkw) < min(args)):
                    return
                best = u"%s(...) — عدد المعاملات %d مش من ضمن %s" % (full, npos, args)
                continue
            m = has_member(full, name, "method")
            p = has_member(full, name, "prop") or has_member(full, name, "event")
            if m and m[0] != "method":
                m = None
            if m:
                args = m[1]["args"]
                if not args or not (npos > max(args) or (npos + nkw) < min(args)):
                    return
                best = u"%s.%s(...) — عدد المعاملات %d مش من ضمن %s" % (full, name, npos, args)
                continue
            if p:
                best = u"%s.%s — خاصية مش دالة، منادتها كدالة غلط" % (full, name)
                continue
            #  مش موجود في النوع ده — نكمل بقية المرشحين
        if best:
            self.add(path, node.lineno, best)

    def cross_ui_hint(self, full, name):
        """لو العضو موجود في WinForms وناقص في WPF (أو العكس) — ده الخطأ اللي وقع قبل كده."""
        if "PresentationFramework" in full or full.startswith("System.Windows."):
            other = "System.Windows.Forms." + full.split(".")[-1]
            if has_member(other, name):
                return u" (موجود في WinForms " + other + u" — مش في WPF)"
        if full.startswith("System.Windows.Forms."):
            other = "System.Windows.Controls." + full.split(".")[-1]
            if has_member(other, name):
                return u" (موجود في WPF " + other + u" — مش في WinForms)"
        return u""

    def check_prop(self, path, node, owner, assigning=False):
        name = node.attr
        self.checked += 1
        found = False
        read_only = False
        for full in owner:
            e = find_type(full)
            if not e:
                continue
            hit = has_member(full, name)
            if hit:
                found = True
                if hit[0] == "prop":
                    read_only = (hit[1] is False)
                else:
                    read_only = False
                if not read_only:
                    break
        if not found:
            hint = self.cross_ui_hint(owner[0], name)
            self.add(path, node.lineno,
                     u"%s.%s — العضو مش موجود في الـAPI%s" % (owner[0], name, hint))
        elif read_only and assigning:
            self.add(path, node.lineno,
                     u"%s.%s — خاصية للقراءة فقط ومكتوب عليها" % (owner[0], name))


def main():
    c = Checker()
    files = 0
    for root, dirs, fs in os.walk(LIB):
        if "__pycache__" in root:
            continue
        for f in sorted(fs):
            if f.endswith(".py"):
                files += 1
                c.check_file(os.path.join(root, f))
    print(u"ملفات: %d · استدعاءات/أعضاء اتفحصوا: %d · مشاكل: %d"
          % (files, c.checked, len(c.problems)))
    for f, line, msg in c.problems:
        print(u"  %s:%s — %s" % (f, line, msg))
    return 0 if not c.problems else 1


if __name__ == "__main__":
    sys.exit(main())
