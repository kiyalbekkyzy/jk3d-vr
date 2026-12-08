# -*- coding: utf-8 -*-
"""Настройки панели JK3DVR (схема 2), которые применяются в Unreal отдельными шагами:
  свет по комнатам (K, яркость), зоны ходьбы, зритель и старт, варианты отделки, вид из окна, выключатели."""
import math
import os

import unreal

from . import common as C


def _settings(rep):
    return rep.data.get("settings") or {}


def _by_label():
    out = {}
    for a in C.actors():
        out.setdefault(C.label(a), a)
    return out


# ------------------------------------------------------------------ свет: K и яркость по комнатам
def lighting_rooms(rep):
    st = rep.step("Свет: температура и яркость по комнатам")
    s = _settings(rep)
    lr = (s.get("lighting") or {}).get("rooms") or {}
    if not lr:
        C.Report.ok(st, "Настроек нет — оставлены значения по умолчанию.")
        return st
    rooms_cls = C.find_by_class("BP_JK3D_LightRoom_C")
    by_room = {str(r.get_editor_property("RoomId")).upper(): r for r in rooms_cls}
    lab = _by_label()
    for rid, v in lr.items():
        k = float(v.get("kelvin") or 3000)
        b = float(v.get("brightness") or 100)
        lroom = by_room.get(rid.upper())
        if lroom is not None:
            try:
                lroom.set_editor_property("Temperature", k)
            except Exception:
                pass
        n = 0
        if abs(b - 100) > 0.5:
            for it in s.get("lights", []) + s.get("glows", []):
                if (it.get("room") or "").upper() != rid.upper():
                    continue
                a = lab.get(it.get("node"))
                if a is None:
                    continue
                for comp in a.get_components_by_class(unreal.LightComponent):
                    try:
                        comp.set_intensity(comp.intensity * b / 100.0)
                        n += 1
                    except Exception:
                        pass
        C.Report.ok(st, "%s: %d K, яркость %d%%%s" % (rid, k, b, (" (изменено светильников %d)" % n) if n else ""))
        if lroom is None:
            C.Report.warn(st, "Для комнаты %s нет системы света — температура не применена." % rid)
    days = (s.get("lighting") or {}).get("daytimes") or []
    if days:
        C.Report.ok(st, "Время суток из 3ds Max: " + ", ".join("%s %s" % (d.get("name_ru"), _hhmm(d.get("hour")))
                                                             for d in days))
    return st


def _hhmm(h):
    try:
        h = float(h)
        return "%02d:%02d" % (int(h), int(round((h - int(h)) * 60)))
    except Exception:
        return str(h)


# ------------------------------------------------------------------ зоны ходьбы
def _null_volume(lbl, o, e):
    vol = C.spawn(unreal.NavModifierVolume, o, lbl=lbl, folder="JK3D_VR/Zones")
    try:
        vol.set_editor_property("area_class", unreal.NavArea_Null)
    except Exception:
        pass
    # брашевый объём 200×200×200 по умолчанию — масштабируем под нужный габарит
    vol.set_actor_scale3d(unreal.Vector(max(e.x, 5) / 100.0, max(e.y, 5) / 100.0, max(e.z, 100) / 100.0))
    return vol


def zones(rep):
    st = rep.step("Зоны ходьбы")
    s = _settings(rep)
    lab = _by_label()
    for a in C.actors():                         # повторный запуск: убираем свои старые объёмы
        if C.label(a).startswith("JK3D_NoWalk_"):
            C.actor_sub().destroy_actor(a)
    n_block = 0
    for r in s.get("rooms", []):
        if r.get("walkable", True):
            continue
        f = lab.get(r.get("floor_node"))
        if f is None:
            continue
        o, e = f.get_actor_bounds(False)
        _null_volume("JK3D_NoWalk_ROOM_" + r["id"], unreal.Vector(o.x, o.y, o.z + 100), unreal.Vector(e.x, e.y, 150))
        n_block += 1
        C.Report.ok(st, "Комната %s закрыта для ходьбы" % r["id"])
    n_walk = 0
    for z in s.get("zones", []):
        a = lab.get(z.get("node"))
        if a is None:
            C.Report.warn(st, "Зона «%s» не найдена в Unreal." % z.get("node"))
            continue
        o, e = a.get_actor_bounds(False)
        if z.get("type") == "block":
            _null_volume("JK3D_NoWalk_" + z["node"], unreal.Vector(o.x, o.y, o.z), unreal.Vector(e.x, e.y, max(e.z, 150)))
            a.set_actor_hidden_in_game(True)
            n_block += 1
        else:
            for c in C.mesh_components(a):          # по этой плоскости можно ходить, но её не видно
                try:
                    c.set_collision_profile_name("BlockAll")
                    c.set_editor_property("hidden_in_game", True)
                    c.set_can_ever_affect_navigation(True)
                except Exception:
                    pass
            n_walk += 1
    C.Report.ok(st, "Своих зон: можно ходить %d, нельзя ходить %d" % (n_walk, n_block))
    try:
        unreal.SystemLibrary.execute_console_command(C.editor_world(), "RebuildNavigation")
    except Exception:
        pass
    return st


# ------------------------------------------------------------------ зритель: старт и рост
def viewer(rep):
    st = rep.step("Зритель: старт и высота глаз")
    s = _settings(rep)
    v = s.get("viewer") or {}
    ps = C.find_by_class("PlayerStart")
    p = ps[0] if ps else None
    lab = _by_label()
    if p is not None:
        node = lab.get(v.get("start_node") or "")
        rooms = rep.data.get("rooms") or {}
        if node is not None:
            loc = node.get_actor_location()
            p.set_actor_location(unreal.Vector(loc.x, loc.y, p.get_actor_location().z), False, False)
            C.Report.ok(st, "Старт: объект «%s»" % v["start_node"])
        elif v.get("start_room") and v["start_room"] in rooms:
            r = rooms[v["start_room"]]
            p.set_actor_location(unreal.Vector(r["center"].x, r["center"].y, r["floor_top"] + 2.5), False, False)
            C.Report.ok(st, "Старт: центр комнаты %s" % v["start_room"])
        if v.get("start_yaw") not in (None, ""):
            p.set_actor_rotation(unreal.Rotator(0, 0, float(v.get("start_yaw") or 0)), False)
            C.Report.ok(st, "Направление взгляда на старте: %d°" % int(v.get("start_yaw") or 0))
    if v.get("use_real_height", True):
        C.Report.ok(st, "Высота глаз: реальный рост из очков (отслеживание от пола)")
    else:
        h = float(v.get("eye_height_cm") or 165)
        rep.data["eye_height_cm"] = h
        C.Report.ok(st, "Высота глаз задана: %d см" % h)
        C.Report.warn(st, "Фиксированная высота глаз пока не включается в пешке автоматически — "
                          "используется реальный рост из очков.")
    return st


# ------------------------------------------------------------------ варианты отделки
def variants(rep):
    st = rep.step("Варианты отделки")
    s = _settings(rep)
    vs = s.get("variants") or []
    if not vs:
        C.Report.ok(st, "Вариантов нет.")
        return st
    lab = _by_label()
    first = vs[0]["id"]
    for v in vs:
        n = 0
        for nm in v.get("nodes", []):
            a = lab.get(nm)
            if a is None:
                continue
            C.add_tags(a, ["JK3D_Var", "JK3D_Var_" + v["id"]])
            hide = v["id"] != first
            a.set_actor_hidden_in_game(hide)
            a.set_actor_enable_collision(not hide)
            n += 1
        C.Report.ok(st, "Вариант %s «%s»: объектов %d%s" % (v["id"], v.get("name_ru", ""), n,
                                                           " — показан при старте" if v["id"] == first else ""))
    return st


# ------------------------------------------------------------------ вид из окна
def window_view(rep):
    st = rep.step("Вид из окна")
    s = _settings(rep)
    wv = s.get("window_view") or {}
    if wv.get("mode") != "panorama":
        C.Report.ok(st, "Не задан (в окне — небо сцены).")
        return st
    img = wv.get("image", "")
    req_dir = os.path.dirname(rep.data.get("settings_path") or "")
    for cand in (img, os.path.join(req_dir, "window_view" + os.path.splitext(img)[1].lower())):
        if cand and os.path.exists(cand):
            img = cand
            break
    else:
        C.Report.fail(st, "Файл панорамы не найден: %s" % img)
        return st
    task = unreal.AssetImportTask()
    task.filename = img
    task.destination_path = "/Game/JK3D_Projects/WindowView"
    task.destination_name = "T_WindowView"
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.load_asset("/Game/JK3D_Projects/WindowView/T_WindowView")
    if tex is None:
        C.Report.fail(st, "Панорама не импортирована: %s" % img)
        return st
    floor_h = (int(wv.get("floor") or 1) - 1) * 300.0 + 150.0
    sphere_mesh = unreal.load_asset("/Engine/BasicShapes/Sphere")
    mat = _panorama_material(tex)
    old = [a for a in C.actors() if C.label(a) == "JK3D_WindowView"]
    for a in old:
        C.actor_sub().destroy_actor(a)
    sph = C.spawn(unreal.StaticMeshActor, unreal.Vector(0, 0, -floor_h), unreal.Rotator(0, 0, float(wv.get("rotation") or 0)),
                  lbl="JK3D_WindowView", folder="JK3D_VR")
    comp = sph.static_mesh_component
    comp.set_static_mesh(sphere_mesh)
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("cast_shadow", False)
    sph.set_actor_scale3d(unreal.Vector(-1000, 1000, 1000))  # сфера 1 км, отрицательный X — видно изнутри
    if mat:
        comp.set_material(0, mat)
    C.Report.ok(st, "Панорама «%s», этаж %s (горизонт %.0f м), поворот %s°"
                % (os.path.basename(img), wv.get("floor"), floor_h / 100, wv.get("rotation") or 0))
    return st


def _panorama_material(tex):
    path = "/Game/JK3D_Projects/WindowView/M_WindowView"
    mel = unreal.MaterialEditingLibrary
    at = unreal.AssetToolsHelpers.get_asset_tools()
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    m = at.create_asset("M_WindowView", "/Game/JK3D_Projects/WindowView", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    ts = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
    ts.texture = tex
    mel.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_asset(path)
    return m


# ------------------------------------------------------------------ выключатели
def switches(rep):
    st = rep.step("Выключатели")
    s = _settings(rep)
    sws = s.get("switches") or []
    if not sws:
        C.Report.ok(st, "Выключателей нет — свет включается в VR-меню.")
        return st
    lab = _by_label()
    n = 0
    for sw in sws:
        a = lab.get(sw.get("node"))
        if a is None:
            C.Report.warn(st, "Выключатель «%s» не найден в Unreal." % sw.get("node"))
            continue
        t = ["JK3D_Switch", "JK3D_SwitchRoom_" + (sw.get("room") or ""), "JK3D_SwitchKeys_%s" % sw.get("keys", 1)]
        if sw.get("dimmer"):
            t.append("JK3D_Dimmer")
        for i in range(1, 5):
            if sw.get("k%d" % i):
                t.append("JK3D_Key%d_%s" % (i, str(sw["k%d" % i]).upper()))
        C.add_tags(a, t)
        n += 1
    C.Report.ok(st, "Выключателей размечено: %d (клавиши и сценарии записаны в метки)" % n)
    C.Report.warn(st, "Нажатие выключателя рукой в VR — отложенная функция; сейчас свет включается в VR-меню.")
    return st
