# -*- coding: utf-8 -*-
"""Общие функции плагина JK3D Prepare VR: доступ к сцене, правила имён, отчёт."""
import json
import os
import re
import time

import unreal

# ---------------------------------------------------------------- правила имён (из 3ds Max)
# Комната определяется полом:            ROOM_<КОМНАТА>_FLOOR   (например ROOM_LIVING_FLOOR)
# Свет:                                   LIGHT_ / LEDSPOT_ / LEDGLOW_ / LED_ / BOUNCE_ + <КОМНАТА>
# Двери:                                  MOV_DOOR_* или DOOR_*
# Выключатели:                            SWITCH_<КОМНАТА>_<№>
# Техника (не свет, не скрывать):         APPL_<КОМНАТА>_<имя>
# Старое / выключенное:                   OLD_*
RX_FLOOR = re.compile(r"^ROOM_([A-Z0-9]+)_FLOOR", re.I)
RX_DOOR = re.compile(r"^(MOV_)?DOOR", re.I)
RX_LIGHT = re.compile(r"^(LIGHT|LEDSPOT|LEDGLOW|LED|BOUNCE)_", re.I)
RX_GLOW = re.compile(r"^(LEDGLOW|LED)_", re.I)
RX_SWITCH = re.compile(r"^SWITCH_", re.I)
RX_APPL = re.compile(r"^APPL_", re.I)
RX_OLD = re.compile(r"^OLD_", re.I)

ROOM_NAMES = {
    "ru": {"LIVING": "гостиная", "KITCHENHALL": "кухня-прихожая", "KITCHEN": "кухня", "HALL": "прихожая",
           "BEDROOM": "спальня", "BATH": "санузел", "WC": "туалет", "BALCONY": "балкон",
           "KIDS": "детская", "OFFICE": "кабинет", "CORRIDOR": "коридор", "DINING": "столовая"},
    "en": {"LIVING": "living room", "KITCHENHALL": "kitchen and entrance hall", "KITCHEN": "kitchen",
           "HALL": "entrance hall", "BEDROOM": "bedroom", "BATH": "bathroom", "WC": "toilet",
           "BALCONY": "balcony", "KIDS": "children's room", "OFFICE": "study", "CORRIDOR": "corridor",
           "DINING": "dining room"},
}
# Комнаты, где обычно вход в квартиру (для старта игрока), по порядку предпочтения
ENTRANCE_ROOMS = ["HALL", "KITCHENHALL", "CORRIDOR", "KITCHEN", "LIVING"]

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUT_DIR = os.path.join(PROJECT_DIR, "Saved", "JK3D")


def room_name(rid, lang="ru"):
    return ROOM_NAMES.get(lang, {}).get(rid.upper(), rid.lower())


# ---------------------------------------------------------------- сцена
def actor_sub():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def editor_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def actors():
    return list(actor_sub().get_all_level_actors())


def label(a):
    try:
        return a.get_actor_label()
    except Exception:
        return a.get_name()


def cls_name(a):
    return a.get_class().get_name()


def bounds(a):
    o, e = a.get_actor_bounds(False)
    return o, e


def has_light(a):
    try:
        return len(a.get_components_by_class(unreal.LightComponent)) > 0
    except Exception:
        return False


def mesh_components(a):
    try:
        return list(a.get_components_by_class(unreal.StaticMeshComponent))
    except Exception:
        return []


def tags(a):
    return [str(t) for t in a.tags]


def add_tags(a, new):
    cur = tags(a)
    a.tags = [unreal.Name(t) for t in cur + [t for t in new if t not in cur]]


def load_class(path):
    """'/Game/JK3D/Guide/BP_JK3D_Guide' -> UClass (blueprint generated class)."""
    name = path.rsplit("/", 1)[-1]
    return unreal.load_class(None, "%s.%s_C" % (path, name))


def find_by_class(class_name):
    return [a for a in actors() if cls_name(a) == class_name]


def spawn(cls, loc, rot=None, lbl=None, folder="JK3D_VR"):
    a = actor_sub().spawn_actor_from_class(cls, loc, rot or unreal.Rotator(0, 0, 0))
    if lbl:
        a.set_actor_label(lbl)
    if folder:
        try:
            a.set_folder_path(folder)
        except Exception:
            pass
    return a


def point_in_xy(o, e, x, y, margin=0.0):
    return abs(x - o.x) <= e.x + margin and abs(y - o.y) <= e.y + margin


# ---------------------------------------------------------------- отчёт
class Report:
    """Отчёт для дизайнера: что найдено, что сделано, что проверить."""

    def __init__(self):
        self.started = time.time()
        self.steps = []          # [{name, status, items, warnings}]
        self.data = {}           # результаты шагов (комнаты, паспорт и т. п.)

    def step(self, name):
        st = {"name": name, "status": "ok", "items": [], "warnings": [], "seconds": 0.0}
        self.steps.append(st)
        return st

    @staticmethod
    def ok(st, msg):
        st["items"].append(msg)
        unreal.log("[JK3D Prepare VR] %s: %s" % (st["name"], msg))

    @staticmethod
    def warn(st, msg):
        st["warnings"].append(msg)
        if st["status"] == "ok":
            st["status"] = "warn"
        unreal.log_warning("[JK3D Prepare VR] %s: %s" % (st["name"], msg))

    @staticmethod
    def fail(st, msg):
        st["warnings"].append(msg)
        st["status"] = "error"
        unreal.log_error("[JK3D Prepare VR] %s: %s" % (st["name"], msg))

    def summary_line(self):
        n_ok = sum(1 for s in self.steps if s["status"] == "ok")
        n_w = sum(1 for s in self.steps if s["status"] == "warn")
        n_e = sum(1 for s in self.steps if s["status"] == "error")
        return "Шагов: %d, без замечаний: %d, проверить: %d, ошибок: %d" % (len(self.steps), n_ok, n_w, n_e)

    def write(self, level_name=""):
        os.makedirs(OUT_DIR, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M")
        icon = {"ok": "✅", "warn": "⚠️", "error": "❌"}
        lines = ["# JK3D Prepare VR — отчёт", "",
                 "Уровень: `%s`  ·  %s  ·  %.0f с" % (level_name, stamp, time.time() - self.started), "",
                 self.summary_line(), ""]
        for i, s in enumerate(self.steps, 1):
            lines.append("## %s %d. %s" % (icon.get(s["status"], ""), i, s["name"]))
            lines.append("")
            for it in s["items"]:
                lines.append("- " + it)
            if s["warnings"]:
                lines.append("")
                lines.append("**Проверить вручную:**")
                for w in s["warnings"]:
                    lines.append("- " + w)
            lines.append("")
        md = os.path.join(OUT_DIR, "PrepareVR_report.md")
        with open(md, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        with open(os.path.join(OUT_DIR, "PrepareVR_report.json"), "w", encoding="utf-8") as f:
            json.dump({"level": level_name, "time": stamp, "steps": self.steps, "data": self.data},
                      f, ensure_ascii=False, indent=2, default=str)
        return md
