# -*- coding: utf-8 -*-
"""قراءة إكسل (.xlsx) و CSV جوه الإضافة — من غير أي مكتبة خارجية.

xlsx = ملف مضغوط فيه XML، فبنقراه بـ zipfile + ElementTree (موجودين في IronPython).
بيرجع: (headers, rows) حيث كل صف dict {اسم العمود: نص} + رقم الصف في إكسل.
"""

import csv
import io
import re
import zipfile

try:
    import xml.etree.ElementTree as ET
except Exception:
    ET = None

NS = u"{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = u"{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _col_index(ref):
    """A1 -> 1، B7 -> 2 ..."""
    m = re.match(r"([A-Z]+)", (ref or u"").upper())
    if not m:
        return 0
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n


def _cell_text(c, shared):
    t = c.get(u"t")
    if t == u"s":
        v = c.find(NS + u"v")
        try:
            return shared[int(v.text)]
        except Exception:
            return u""
    if t == u"inlineStr":
        node = c.find(NS + u"is")
        if node is not None:
            tn = node.find(NS + u"t")
            if tn is not None:
                return tn.text or u""
        return u""
    if t == u"str":
        v = c.find(NS + u"v")
        return (v.text or u"") if v is not None else u""
    v = c.find(NS + u"v")
    if v is None or v.text is None:
        return u""
    return v.text


def read_xlsx(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()

    shared = []
    if u"xl/sharedStrings.xml" in names:
        root = ET.fromstring(z.read(u"xl/sharedStrings.xml"))
        for si in root.findall(NS + u"si"):
            txt = u""
            for t in si.iter(NS + u"t"):
                txt += (t.text or u"")
            shared.append(txt)

    sheet_name = None
    for n in names:
        if n.startswith(u"xl/worksheets/sheet") and n.endswith(u".xml"):
            sheet_name = n
            break
    if sheet_name is None:
        raise Exception(u"ملف الإكسل مفيهوش شيت.")

    root = ET.fromstring(z.read(sheet_name))
    grid = {}
    max_col = 0
    max_row = 0
    for row in root.iter(NS + u"row"):
        try:
            rnum = int(row.get(u"r"))
        except Exception:
            rnum = max_row + 1
        for c in row.findall(NS + u"c"):
            ci = _col_index(c.get(u"r"))
            if ci <= 0:
                continue
            grid[(rnum, ci)] = _cell_text(c, shared)
            max_col = max(max_col, ci)
            max_row = max(max_row, rnum)

    if max_row == 0:
        return [], []
    headers = [grid.get((1, i), u"") for i in range(1, max_col + 1)]
    rows = []
    for r in range(2, max_row + 1):
        vals = [grid.get((r, i), u"") for i in range(1, max_col + 1)]
        if not any((v or u"").strip() for v in vals):
            continue
        d = {}
        for i, h in enumerate(headers):
            d[(h or u"").strip()] = vals[i]
        d["__row__"] = r
        rows.append(d)
    return [h.strip() for h in headers], rows


def read_csv(path):
    raw = io.open(path, "rb").read()
    txt = None
    for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
        try:
            txt = raw.decode(enc)
            break
        except Exception:
            continue
    if txt is None:
        txt = raw.decode("latin-1", "ignore")
    rd = csv.reader(io.StringIO(txt))
    all_rows = [r for r in rd]
    if not all_rows:
        return [], []
    headers = [(h or u"").strip() for h in all_rows[0]]
    rows = []
    for i, r in enumerate(all_rows[1:], start=2):
        if not any((x or u"").strip() for x in r):
            continue
        d = {}
        for j, h in enumerate(headers):
            d[h] = r[j] if j < len(r) else u""
        d["__row__"] = i
        rows.append(d)
    return headers, rows


def read_table(path):
    p = (path or u"").strip().lower()
    if p.endswith(u".xlsx") or p.endswith(u".xlsm"):
        return read_xlsx(path)
    if p.endswith(u".csv"):
        return read_csv(path)
    raise Exception(u"الملف لازم يكون .xlsx أو .csv")


# ---------------------------------------------------------------------------
#  مطابقة الأعمدة + التحقق
# ---------------------------------------------------------------------------
def find_column(headers, candidates):
    """بيرجع اسم العمود الموجود فعلاً (مطابقة مرنة: مش حساس لحالة الحروف/المسافات)."""
    norm = {}
    for h in headers:
        key = (h or u"").strip().lower().replace(u"_", u" ").replace(u"-", u" ")
        norm[key] = h
    for cand in candidates or []:
        key = (cand or u"").strip().lower().replace(u"_", u" ").replace(u"-", u" ")
        if key in norm:
            return norm[key]
    # مطابقة جزئية: عمود عنوانه "النوع / Type" يطابق "النوع"
    for cand in candidates or []:
        key = (cand or u"").strip().lower().replace(u"_", u" ").replace(u"-", u" ")
        if not key or len(key) < 3:
            continue
        for k, orig in norm.items():
            if key in k:
                return orig
    return None


def map_columns(headers, mapping):
    """mapping = {مفتاح: [أسماء محتملة]} -> ({مفتاح: اسم العمود}, [مفاتيح ناقصة])"""
    out, missing = {}, []
    for key, cands in mapping.items():
        col = find_column(headers, cands)
        if col is None:
            missing.append(key)
        else:
            out[key] = col
    return out, missing


def cell(row, cols, key):
    col = cols.get(key)
    if col is None:
        return u""
    v = row.get(col, u"")
    return u"" if v is None else (u"%s" % (v,)).strip()


def to_number(txt):
    """نص إكسل -> رقم (بيرجع None لو فاضي، وبيرمي لو مش رقم)."""
    t = (txt or u"").strip().replace(u",", u".")
    if t == u"":
        return None
    return float(t)


def to_int(txt):
    n = to_number(txt)
    return None if n is None else int(round(n))
