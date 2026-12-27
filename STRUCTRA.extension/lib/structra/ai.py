# -*- coding: utf-8 -*-
"""طبقة اختيارية لنموذج لغوي — الإضافة شغالة بالكامل من غيره.

القواعد:
- كل حاجة أساسية (القراءة، الفحص، التسليح، الحصر، اللوحات، BBS) بتشتغل أوفلاين.
- مفيش أي اتصال شبكة إلا لو المستخدم فعّل المزوّد بنفسه في STRUCTRA_config.json.
- الموديل مسموح له في الخطوات الضبابية بس (تصنيف لايرات مبعوظة، قراءة خط، صياغة
  جملة تقرير)، وكل خطوة ليها بديل حتمي أوفلاين، والتقرير بيقول أي مسار اشتغل.
- لو خطوة مش ممكنة أوفلاين ومفيش موديل: بترجع «needs a model» — مش تخمين.
"""
import json
import os

from structra import defaults

PATH_OFFLINE = "offline"
PATH_MODEL = "model"
NEEDS_MODEL = "needs a model"


def settings():
    try:
        return defaults.load().get("ai") or {}
    except Exception:
        return {}


def enabled():
    s = settings()
    return bool(s.get("enabled")) and (s.get("provider") or "none") not in ("none", u"", None)


def available():
    """(متاح؟, السبب) — متاح لو مفعّل وفيه endpoint/مفتاح."""
    s = settings()
    if not enabled():
        return False, u"النموذج مقفول في الإعدادات (offline)"
    prov = (s.get("provider") or u"").lower()
    if prov == "local":
        if not s.get("endpoint"):
            return False, u"مفيش endpoint للنموذج المحلي"
        return True, u"نموذج محلي: %s" % (s.get("endpoint"),)
    key_env = s.get("api_key_env") or u"STRUCTRA_AI_KEY"
    if not os.environ.get(key_env):
        return False, u"مفيش مفتاح في المتغير %s" % (key_env,)
    if not s.get("endpoint"):
        return False, u"مفيش endpoint في الإعدادات"
    return True, u"مزوّد %s" % (prov,)


def _warn(msg):
    """تحذير في اللوج: أي فشل في الخطوات الضبابية لازم يبان."""
    try:
        from structra import sessionlog
        sessionlog.step(u"ai", msg)
    except Exception:
        try:
            print(u"[STRUCTRA] %s" % (msg,))
        except Exception:
            pass


def _call_model(prompt, timeout=20):
    """نداء واحد للموديل — بس لو مفعّل. بيرجع نص أو None."""
    ok, why = available()
    if not ok:
        return None
    s = settings()
    endpoint = (s.get("endpoint") or u"").strip()
    if not endpoint.lower().startswith("https://"):
        _warn(u"مرفوض: الـendpoint لازم https — المفتاح مش بيتبعت على اتصال غير مشفّر (%s)" % (endpoint or u"فاضي",))
        return None
    try:
        import urllib.request
        body = json.dumps({
            "model": s.get("model") or u"",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }).encode("utf-8")
        req = urllib.request.Request(endpoint,
                                     data=body,
                                     headers={"Content-Type": "application/json"})
        key_env = s.get("api_key_env") or u"STRUCTRA_AI_KEY"
        key = os.environ.get(key_env)
        if key:
            req.add_header("Authorization", "Bearer %s" % (key,))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        try:
            return data["choices"][0]["message"]["content"]
        except Exception:
            return data.get("content") or data.get("text")
    except Exception as ex:
        _warn(u"نداء الموديل فشل: %s — بنكمّل بالمسار الحتمي" % (ex,))
        return None


# ---------------------------------------------------------------------------
#  الخطوات الضبابية: كل واحدة ليها مسار أوفلاين حتمي
# ---------------------------------------------------------------------------
KEYWORDS = [
    (u"column", ["column", "col", "عمود", "أعمدة", "اعمدة"]),
    (u"beam", ["beam", "bm", "كمر", "كمرات", "ميدة", "ميدات"]),
    (u"slab", ["slab", "floor", "بلاط", "سقف", "سلاب"]),
    (u"footing", ["footing", "foundation", "قاعد", "قواعد", "لبشة", "raft"]),
    (u"wall", ["wall", "حائط", "حوائط", "جدار"]),
    (u"stairs", ["stair", "سلم", "سلالم"]),
    (u"grid", ["grid", "axis", "محور", "محاور"]),
    (u"level", ["level", "منسوب", "مناسيب", "دور"]),
    (u"rebar", ["rebar", "bar", "حديد", "تسليح", "سيخ"]),
    (u"text", ["text", "txt", "نص", "كتابة", "ملاحظ"]),
    (u"hatch", ["hatch", "fill", "تهشير", "تظليل"]),
]


def classify_layer(layer_name):
    """تصنيف لاير -> (فئة, المسار, الثقة).

    أوفلاين أولًا بالكلمات المفتاحية. لو مفيش تطابق ومفيش موديل: unknown.
    """
    name = (u"%s" % (layer_name or u"",)).lower()
    for cat, words in KEYWORDS:
        for w in words:
            if w in name:
                return cat, PATH_OFFLINE, 0.9
    if enabled():
        out = _call_model(
            u"Classify this CAD layer name into one of: %s. Answer with one word only. Layer: %s"
            % (", ".join([c for c, _ in KEYWORDS]), name))
        if out:
            cand = out.strip().lower().split()[0]
            if cand in [c for c, _ in KEYWORDS]:
                return cand, PATH_MODEL, 0.6
    return u"unknown", PATH_OFFLINE, 0.0


def report_sentence(facts, template=None):
    """جملة تقرير: قالب حتمي أوفلاين، والموديل اختياري."""
    if template:
        try:
            return template % facts, PATH_OFFLINE
        except Exception:
            return template, PATH_OFFLINE
    if enabled():
        out = _call_model(u"اكتب جملة عربية واحدة قصيرة من الأرقام دي: %s" % (facts,))
        if out:
            return out.strip(), PATH_MODEL
    return u"%s" % (facts,), PATH_OFFLINE


def needs_model(step):
    """خطوة مش ممكنة أوفلاين ومفيش موديل مفعّل."""
    ok, why = available()
    if ok:
        return None
    return u"%s: %s — محتاج موديل (شغّل الإعدادات أو اشتغل يدوي)" % (step, NEEDS_MODEL)


def validate_model_output(text, kind):
    """أي مخرج من الموديل بيمر على نفس تحقق الفورم قبل الاستخدام."""
    from structra import validate as _val
    from structra import spec as _spec
    if kind == "bars":
        sp, errs = _val.bars(text, u"تسليح من الموديل")
        return (sp if not errs else None), errs
    if kind == "spec":
        try:
            data = json.loads(text)
        except Exception as ex:
            return None, [u"مخرج الموديل مش JSON: %s" % (ex,)]
        return _spec.validate(data)
    return text, []
