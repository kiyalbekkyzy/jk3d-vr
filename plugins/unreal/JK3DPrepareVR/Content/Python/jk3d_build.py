# -*- coding: utf-8 -*-
"""Сборка VR-проекта из экспорта 3ds Max — запускается Unreal без окна:

  UnrealEditor-Cmd.exe <проект>.uproject -ExecutePythonScript="<...>/jk3d_build.py" -unattended

Путь к заданию берётся из переменной окружения JK3D_BUILD_REQUEST (build_request.json, его пишет
плагин 3ds Max). Шаги: уровень из шаблона → импорт Datasmith → JK3D Prepare VR с настройками
дизайнера → сохранение → карта по умолчанию для упаковки → файлы для JK3D VR Player → выход."""
import json
import os
import re
import shutil
import traceback

import unreal

TEMPLATE_MAP = "/Game/JK3D/Maps/L_JK3D_Template"     # окружение: солнце, небо, туман, пост-обработка
PROJECTS_ROOT = "/Game/JK3D_Projects"


def log(msg):
    unreal.log("[JK3D build] " + msg)
    req = os.environ.get("JK3D_BUILD_REQUEST")
    if req:
        try:
            with open(os.path.join(os.path.dirname(req), "build_log.txt"), "a", encoding="utf-8") as f:
                f.write("[Unreal] " + msg + "\n")
        except Exception:
            pass


def _safe(s):
    return re.sub(r"[^A-Za-z0-9_]+", "_", s)[:40] or "Project"


def _new_level(name):
    path = "%s/%s/L_%s" % (PROJECTS_ROOT, name, name)
    eal = unreal.EditorAssetLibrary
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if eal.does_asset_exist(TEMPLATE_MAP):
        eal.duplicate_asset(TEMPLATE_MAP, path)
        les.load_level(path)
        log("Уровень создан из шаблона %s" % TEMPLATE_MAP)
    else:
        les.new_level(path)
        _basic_environment()
        log("Шаблон не найден — создано базовое окружение (солнце, небо, свет неба, туман)")
    return path


def _basic_environment():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sun = sub.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1000), unreal.Rotator(0, -40, 30))
    sun.set_actor_label("JK3D_SunSky")
    try:
        sun.light_component.set_editor_property("atmosphere_sun_light", True)
        sun.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    except Exception:
        pass
    sub.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    sky = sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    try:
        sky.light_component.set_editor_property("real_time_capture", True)
        sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    except Exception:
        pass
    sub.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    pp = sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    pp.set_editor_property("unbound", True)


def _import_datasmith(path, name):
    dest = "%s/%s/Datasmith" % (PROJECTS_ROOT, name)
    scene = unreal.DatasmithSceneElement.construct_datasmith_scene_from_file(path)
    if scene is None:
        raise RuntimeError("Не удалось открыть сцену Datasmith: " + path)
    try:
        opts = scene.get_options()
        opts.base_options.scene_handling = unreal.DatasmithImportScene.CURRENT_LEVEL
    except Exception:
        pass
    result = scene.import_scene(dest)
    scene.destroy_scene()
    n = len(result.imported_actors) if result and hasattr(result, "imported_actors") else -1
    log("Импорт Datasmith: актёров %s" % n)
    return result


def _set_default_map(map_path):
    proj = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_config_dir())
    ini = os.path.join(proj, "DefaultEngine.ini")
    full = "%s.%s" % (map_path, map_path.rsplit("/", 1)[-1])
    s = open(ini, encoding="utf-8").read() if os.path.exists(ini) else ""
    sec = "[/Script/EngineSettings.GameMapsSettings]"
    if sec not in s:
        s += "\n%s\n" % sec
    i = s.index(sec)
    j = s.find("\n[", i + 1)
    j = len(s) if j < 0 else j
    body = re.sub(r"\n(GameDefaultMap|EditorStartupMap)=.*", "", s[i:j]).rstrip("\n")
    body += "\nGameDefaultMap=%s\nEditorStartupMap=%s\n" % (full, full)
    s = s[:i] + body + s[j:]
    gsec = "[/Script/EngineSettings.GeneralProjectSettings]"
    if gsec in s and "bStartInVR" not in s:
        s = s.replace(gsec, gsec + "\nbStartInVR=True")
    elif gsec not in s:
        s += "\n%s\nbStartInVR=True\n" % gsec
    # навигация строится при запуске программы: в фоновом Unreal она не успевает построиться
    nsec = "[/Script/NavigationSystem.RecastNavMesh]"
    if nsec not in s:
        s += "\n%s\nRuntimeGeneration=Dynamic\n" % nsec
    elif "RuntimeGeneration" not in s:
        s = s.replace(nsec, nsec + "\nRuntimeGeneration=Dynamic")
    with open(ini, "w", encoding="utf-8") as f:
        f.write(s)


def _player_files(export_dir):
    """Файлы для JK3D VR Player: озвучка и тексты гида рядом с экспортом."""
    proj = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    src = os.path.join(proj, "Saved", "JK3D_Audio")
    dst = os.path.join(export_dir, "audio")
    if os.path.isdir(src):
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            if f.lower().endswith(".wav"):
                shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
    for f in ("passport.json", "passport.md", "PrepareVR_report.md", "PrepareVR_report.json", "designer_notes.json"):
        p = os.path.join(proj, "Saved", "JK3D", f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(export_dir, f))
    texts = os.path.join(proj, "Content", "Python", "jk3d_guide_texts.json")
    if os.path.exists(texts):
        shutil.copy2(texts, os.path.join(export_dir, "guide_texts.json"))


def main():
    req_path = os.environ.get("JK3D_BUILD_REQUEST")
    if not req_path or not os.path.exists(req_path):
        unreal.log_error("[JK3D build] нет задания JK3D_BUILD_REQUEST")
        return
    with open(req_path, encoding="utf-8") as f:
        req = json.load(f)
    out = req["export_dir"]
    name = _safe(req["name"])
    try:
        map_path = _new_level(name)
        _import_datasmith(req["datasmith"], name)
        import jk3d_prepare
        rep = jk3d_prepare.prepare_vr(show_dialog=False, save=True, settings_path=req.get("settings"))
        log(rep.summary_line())
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        _set_default_map(map_path)
        _player_files(out)
        with open(os.path.join(out, "prepare_map.txt"), "w", encoding="utf-8") as f:
            f.write(map_path)
        with open(os.path.join(out, "prepare_result.json"), "w", encoding="utf-8") as f:
            json.dump({"map": map_path, "summary": rep.summary_line(),
                       "steps": [{"name": s["name"], "status": s["status"]} for s in rep.steps]},
                      f, ensure_ascii=False, indent=2)
        log("Готово: " + map_path)
    except Exception as e:
        log("ОШИБКА: %s" % e)
        unreal.log_error(traceback.format_exc())
    finally:
        unreal.SystemLibrary.quit_editor()


main()
