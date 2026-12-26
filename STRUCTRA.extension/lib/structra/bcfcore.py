# -*- coding: utf-8 -*-
"""BCF 2.1 — تصدير واستيراد (zip + XML، من غير أي مكتبة خارجية).

التنسيق العامي (buildingSMART BCF 2.1):
  bcf.version                      نسخة الملف
  <guid>/markup.bcf                الموضوع + التعليقات + العروض
  <guid>/viewpoint.bcfv            كاميرا + عناصر مختارة
  <guid>/snapshot.png              صورة (اختياري)
"""
import io
import os
import zipfile
from xml.etree import ElementTree as ET

VERSION = u"2.1"
MARKUP = u"markup.bcf"
VIEWPOINT = u"viewpoint.bcfv"


def _el(tag, text=None, **attrs):
    e = ET.Element(tag)
    for k, v in attrs.items():
        e.set(k, u"%s" % (v,))
    if text is not None:
        e.text = u"%s" % (text,)
    return e


def _topic_xml(topic):
    m = ET.Element("Markup")
    t = _el("Topic", Guid=topic.get("guid"), TopicType=topic.get("type") or u"Issue",
            TopicStatus=topic.get("status") or u"Open")
    t.append(_el("Title", topic.get("title") or u"STRUCTRA"))
    if topic.get("priority"):
        t.append(_el("Priority", topic["priority"]))
    t.append(_el("CreationDate", topic.get("created") or u""))
    t.append(_el("CreationAuthor", topic.get("author") or u"STRUCTRA"))
    if topic.get("modified"):
        t.append(_el("ModifiedDate", topic["modified"]))
    if topic.get("assigned_to"):
        t.append(_el("AssignedTo", topic["assigned_to"]))
    if topic.get("description"):
        t.append(_el("Description", topic["description"]))
    labels = ET.SubElement(t, "Labels")
    for lb in (topic.get("labels") or []):
        labels.append(_el("Label", lb))
    m.append(t)
    for c in (topic.get("comments") or []):
        cm = _el("Comment", Guid=c.get("guid") or u"")
        cm.append(_el("Date", c.get("date") or u""))
        cm.append(_el("Author", c.get("author") or u"STRUCTRA"))
        cm.append(_el("Comment", c.get("text") or u""))
        m.append(cm)
    vps = ET.SubElement(m, "Viewpoints")
    for vp in (topic.get("viewpoints") or [{}]):
        node = _el("ViewPoint", Guid=vp.get("guid") or u"")
        node.append(_el("Viewpoint", VIEWPOINT))
        if vp.get("snapshot"):
            node.append(_el("Snapshot", u"snapshot.png"))
        vps.append(node)
    return m


def _viewpoint_xml(topic):
    root = ET.Element("VisualizationInfo", Guid=(topic.get("viewpoints") or [{}])[0].get("guid") or u"")
    comps = ET.SubElement(root, "Components")
    sel = ET.SubElement(comps, "Selection")
    for g in ((topic.get("viewpoints") or [{}])[0].get("ifc_guids") or []):
        sel.append(_el("Component", IfcGuid=g))
    cam = (topic.get("viewpoints") or [{}])[0].get("camera") or {}
    if cam:
        pc = ET.SubElement(root, "PerspectiveCamera")
        pc.append(_el("CameraViewPoint",
                      None, X=cam.get("x", 0.0), Y=cam.get("y", 0.0), Z=cam.get("z", 0.0)))
        pc.append(_el("CameraDirection",
                      None, X=cam.get("dx", 0.0), Y=cam.get("dy", 0.0), Z=cam.get("dz", -1.0)))
        pc.append(_el("CameraUpVector",
                      None, X=cam.get("ux", 0.0), Y=cam.get("uy", 1.0), Z=cam.get("uz", 0.0)))
        pc.append(_el("FieldOfView", cam.get("fov", 60.0)))
    return root


def export(path, topics, project_name=u"", project_guid=u""):
    """يكتب ملف BCF 2.1. بيرجع المسار."""
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(u"bcf.version",
                   u'<?xml version="1.0" encoding="UTF-8"?>\n'
                   u'<Version VersionId="%s"><DetailedVersion>%s</DetailedVersion></Version>'
                   % (VERSION, VERSION))
        if project_name or project_guid:
            z.writestr(u"project.bcfp",
                       u'<?xml version="1.0" encoding="UTF-8"?>\n'
                       u'<ProjectExtension><Project ProjectId="%s"><Name>%s</Name></Project>'
                       u'<ExtensionSchema>extensions.xsd</ExtensionSchema></ProjectExtension>'
                       % (project_guid or u"", project_name or u""))
        for topic in topics:
            g = topic.get("guid") or u"topic"
            z.writestr(u"%s/%s" % (g, MARKUP),
                       u'<?xml version="1.0" encoding="UTF-8"?>\n' +
                       ET.tostring(_topic_xml(topic), encoding="unicode"))
            z.writestr(u"%s/%s" % (g, VIEWPOINT),
                       u'<?xml version="1.0" encoding="UTF-8"?>\n' +
                       ET.tostring(_viewpoint_xml(topic), encoding="unicode"))
            snap = ((topic.get("viewpoints") or [{}])[0].get("snapshot_bytes"))
            if snap:
                z.writestr(u"%s/snapshot.png" % (g,), snap)
    return path


def read(path):
    """يقرا BCF. بيرجع {version, topics:[...]}."""
    out = {"version": u"", "topics": [], "error": None}
    if not os.path.exists(path):
        out["error"] = u"الملف مش موجود: %s" % (path,)
        return out
    try:
        z = zipfile.ZipFile(path)
    except Exception as ex:
        out["error"] = u"مش قادر أفتح الـ zip: %s" % (ex,)
        return out
    names = z.namelist()
    if u"bcf.version" in names:
        try:
            v = ET.fromstring(z.read(u"bcf.version"))
            out["version"] = v.get("VersionId") or u""
        except Exception:
            pass
    for n in names:
        if not n.endswith(MARKUP):
            continue
        try:
            root = ET.fromstring(z.read(n))
        except Exception as ex:
            out["topics"].append({"title": u"(ملف تالف) %s" % n, "error": u"%s" % (ex,)})
            continue
        t = root.find("Topic")
        if t is None:
            continue
        comments = []
        for c in root.findall("Comment"):
            comments.append({"author": (c.findtext("Author") or u""),
                             "date": (c.findtext("Date") or u""),
                             "text": (c.findtext("Comment") or u"")})
        out["topics"].append({
            "guid": t.get("Guid") or u"",
            "title": t.findtext("Title") or u"",
            "status": t.get("TopicStatus") or u"",
            "type": t.get("TopicType") or u"",
            "priority": t.findtext("Priority") or u"",
            "author": t.findtext("CreationAuthor") or u"",
            "assigned_to": t.findtext("AssignedTo") or u"",
            "description": t.findtext("Description") or u"",
            "created": t.findtext("CreationDate") or u"",
            "labels": [l.text or u"" for l in t.findall("Labels/Label")],
            "comments": comments,
            "folder": n.split("/")[0],
        })
    return out
