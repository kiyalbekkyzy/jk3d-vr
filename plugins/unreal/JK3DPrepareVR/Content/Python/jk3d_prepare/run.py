# -*- coding: utf-8 -*-
"""Запуск JK3D Prepare VR: все шаги по порядку, отчёт в конце."""
import os
import time
import traceback

import unreal

from . import common as C
from . import scan, lighting, doors, nav, vrkit, passport, openings, extras

STEPS = [
    ("scan", scan.run),
    ("lighting", lighting.run),
    ("lighting_rooms", extras.lighting_rooms),
    ("doors", openings.run),
    ("nav", nav.run),
    ("zones", extras.zones),
    ("vrkit", vrkit.run),
    ("viewer", extras.viewer),
    ("variants", extras.variants),
    ("window", extras.window_view),
    ("switches", extras.switches),
    ("passport", passport.run),
]


def prepare_vr(only=None, show_dialog=True, save=True, settings_path=None):
    """Главная кнопка. only=['scan'] — выполнить только выбранные шаги (scan выполняется всегда).
    settings_path — jk3d_project.json из плагина 3ds Max (настройки дизайнера)."""
    from . import settings as S
    rep = C.Report()
    rep.data["settings"] = S.load(settings_path)
    rep.data["settings_path"] = settings_path
    level = C.editor_world().get_name()
    with unreal.ScopedSlowTask(len(STEPS) + 1, "JK3D Prepare VR") as task:
        task.make_dialog(True)
        with unreal.ScopedEditorTransaction("JK3D Prepare VR"):
            for key, fn in STEPS:
                if only and key not in only and key != "scan":
                    continue
                if task.should_cancel():
                    break
                task.enter_progress_frame(1, "JK3D Prepare VR: " + key)
                t0 = time.time()
                try:
                    st = fn(rep)
                except Exception as e:
                    st = rep.step(key)
                    C.Report.fail(st, "Сбой шага: %s" % e)
                    unreal.log_error(traceback.format_exc())
                st["seconds"] = round(time.time() - t0, 1)
                if key == "scan" and not rep.data.get("rooms"):
                    break
        task.enter_progress_frame(1, "Отчёт")
        md = rep.write(level)
    if save:
        try:
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        except Exception:
            pass
    msg = "%s\n\nОтчёт: %s" % (rep.summary_line(), md)
    unreal.log("[JK3D Prepare VR] " + msg.replace("\n", " "))
    if show_dialog:
        unreal.EditorDialog.show_message("JK3D Prepare VR", msg, unreal.AppMsgType.OK)
    return rep


def analyze_only():
    return prepare_vr(only=["scan"], save=False)


def open_report():
    md = os.path.join(C.OUT_DIR, "PrepareVR_report.md")
    if os.path.exists(md):
        os.startfile(md)
    else:
        unreal.EditorDialog.show_message("JK3D Prepare VR", "Отчёта ещё нет — сначала запустите Prepare VR.",
                                         unreal.AppMsgType.OK)


def set_language(lang):
    try:
        import importlib
        import jk3d_language
        importlib.reload(jk3d_language)
        jk3d_language.set_language(lang)
        unreal.EditorDialog.show_message("JK3D", "Язык показа: %s" % lang.upper(), unreal.AppMsgType.OK)
    except Exception as e:
        unreal.EditorDialog.show_message("JK3D", "Не удалось сменить язык: %s" % e, unreal.AppMsgType.OK)
