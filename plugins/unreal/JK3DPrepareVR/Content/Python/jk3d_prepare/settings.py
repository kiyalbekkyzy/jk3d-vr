# -*- coding: utf-8 -*-
"""Настройки дизайнера из 3ds Max (jk3d_project.json) — применяются поверх автоматического анализа.

Объекты сопоставляются по имени: Datasmith сохраняет имя объекта 3ds Max как имя актёра в Unreal."""
import json
import os

import unreal

from . import common as C


def load(path):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _by_label():
    out = {}
    for a in C.actors():
        out.setdefault(C.label(a), a)
    return out


def apply_rooms(rep, st):
    s = rep.data.get("settings")
    if not s:
        return
    rooms = rep.data.get("rooms") or {}
    n = 0
    for r in s.get("rooms", []):
        rid = r.get("id")
        if rid in rooms:
            if r.get("area_m2"):
                rooms[rid]["area_m2"] = r["area_m2"]
            if r.get("ceiling_m"):
                rooms[rid]["ceiling_m"] = r["ceiling_m"]
            rooms[rid]["entrance"] = bool(r.get("entrance"))
            n += 1
        for k, v in r.items():                      # name_ru, name_en, name_ky … — любой язык
            if k.startswith("name_") and v:
                C.ROOM_NAMES.setdefault(k[5:], {})[rid] = v
    entr = [r["id"] for r in s.get("rooms", []) if r.get("entrance")]
    if entr:
        C.ENTRANCE_ROOMS[:] = entr + [x for x in C.ENTRANCE_ROOMS if x not in entr]
    # двери и техника, отмеченные дизайнером вручную
    lab = _by_label()
    doors = rep.data.setdefault("doors", [])
    have = {C.label(d) for d in doors}
    for d in s.get("openings", s.get("doors", [])):
        a = lab.get(d.get("node"))
        if a and d.get("node") not in have and d.get("enabled", True):
            doors.append(a)
    appl = rep.data.setdefault("appliances", [])
    have = {C.label(a) for a in appl}
    for d in s.get("appliances", []):
        a = lab.get(d.get("node"))
        if a and d.get("node") not in have:
            appl.append(a)
    C.Report.ok(st, "Настройки дизайнера из 3ds Max применены к комнатам: %d" % n)


def door_params(rep, label):
    s = rep.data.get("settings")
    if not s:
        return None
    for d in s.get("openings", s.get("doors", [])):
        if d.get("node") == label:
            return d
    return None


def apply_lights(rep, st):
    """Сценарии светильников из панели 3ds Max: теги JK3D_<КОМНАТА>, JK3D_<КОМНАТА>_SC<n>."""
    s = rep.data.get("settings")
    if not s:
        return
    lab = _by_label()
    n = 0
    for it in s.get("lights", []) + s.get("glows", []):
        a = lab.get(it.get("node"))
        rid = it.get("room")
        if not a or not rid:
            continue
        keep = [t for t in C.tags(a) if not t.startswith("JK3D_" + rid + "_SC")]
        if "JK3D_" + rid not in keep:
            keep.append("JK3D_" + rid)
        keep += ["JK3D_SC%d" % sc for sc in it.get("scenarios", []) if "JK3D_SC%d" % sc not in keep]
        keep += ["JK3D_%s_SC%d" % (rid, sc) for sc in it.get("scenarios", [])]
        a.tags = [unreal.Name(t) for t in keep]
        n += 1
    for it in s.get("appliances", []):
        a = lab.get(it.get("node"))
        if a:
            a.tags = [unreal.Name(t) for t in C.tags(a) if not t.startswith("JK3D_")] + [unreal.Name("JK3D_Appliance")]
            a.set_actor_hidden_in_game(False)
    C.Report.ok(st, "Сценарии света из 3ds Max применены: %d объектов" % n)


def designer_notes(rep):
    """Тексты, сильные стороны и язык из панели — для шага «Паспорт и голос»."""
    s = rep.data.get("settings")
    if not s:
        return None
    notes = {}
    for rid, t in (s.get("guide", {}).get("texts") or {}).items():
        notes[rid] = {k: v for k, v in t.items() if v}
    g = s.get("guide", {}).get("greeting") or {}
    if any(g.values()):
        notes["GREETING"] = {k: v for k, v in g.items() if v}
    p = s.get("passport", {})
    if "strengths" in p:                                  # схема 2: {lang: [..]}
        notes["strengths"] = [x for v in p["strengths"].values() for x in v]
        notes["strengths_by_lang"] = p["strengths"]
    else:
        notes["strengths"] = (p.get("strengths_ru") or []) + (p.get("strengths_en") or [])
    notes["facts"] = [{"key": f["key"], "ru": f["label_ru"], "en": f["label_en"], "value": f["value"]}
                      for f in p.get("fields", []) if str(f.get("value", "")).strip()]
    notes["approved"] = bool(p.get("approved", True))
    notes["languages"] = s.get("languages") or [{"code": "ru"}, {"code": "en"}]
    notes["language"] = s.get("language", "ru")
    os.makedirs(C.OUT_DIR, exist_ok=True)
    with open(os.path.join(C.OUT_DIR, "designer_notes.json"), "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    return notes
