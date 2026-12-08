# -*- coding: utf-8 -*-
"""Шаг 5. VR-набор: старт игрока у входа, система сцены (свет, солнце, меню), гид, зоны комнат."""
import math

import unreal

from . import common as C

SCENE_BP = "/Game/JK3D/Blueprints/BP_JK3D_Scene"
GUIDE_BP = "/Game/JK3D/Guide/BP_JK3D_Guide"
ZONE_BP = "/Game/JK3D/Guide/BP_JK3D_RoomZone"
ZONE_HEIGHT = 260.0


def _one(class_path, lbl, loc):
    cls = C.load_class(class_path)
    if cls is None:
        return None, "нет ассета %s" % class_path
    found = [a for a in C.actors() if a.get_class() == cls]
    if found:
        for extra in found[1:]:
            C.actor_sub().destroy_actor(extra)
        return found[0], "уже есть"
    return C.spawn(cls, loc, lbl=lbl), "добавлен"


def _walkable(x, y, z):
    try:
        p = unreal.NavigationSystemV1.project_point_to_navigation(
            C.editor_world(), unreal.Vector(x, y, z), None, None, unreal.Vector(60, 60, 80))
        return p
    except Exception:
        return None


def _start_point(rooms):
    order = [rid for rid in C.ENTRANCE_ROOMS if rid in rooms] or \
        sorted(rooms, key=lambda r: -rooms[r]["area_m2"])
    r = rooms[order[0]]
    o, e = r["center"], r["extent"]
    # точка на полу, ближе к центру комнаты, но проходимая
    for k in (0.0, 0.25, 0.5):
        for sx, sy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = o.x + sx * k * e.x, o.y + sy * k * e.y
            p = _walkable(x, y, r["floor_top"])
            if p:
                # смотрим вдоль длинной стороны комнаты
                yaw = 0.0 if e.x >= e.y else 90.0
                return r["id"], unreal.Vector(p.x, p.y, r["floor_top"] + 2.5), yaw
    return r["id"], unreal.Vector(o.x, o.y, r["floor_top"] + 2.5), 0.0


def run(rep):
    st = rep.step("VR-набор: игрок, меню, гид, зоны")
    rooms = rep.data.get("rooms") or {}
    if not rooms:
        C.Report.fail(st, "Нет комнат — шаг пропущен.")
        return st

    # игрок
    rid, loc, yaw = _start_point(rooms)
    ps = C.find_by_class("PlayerStart")
    if ps:
        p = ps[0]
        for extra in ps[1:]:
            C.actor_sub().destroy_actor(extra)
    else:
        p = C.spawn(unreal.PlayerStart, loc, lbl="JK3D_PlayerStart")
    p.set_actor_location(loc, False, False)
    p.set_actor_rotation(unreal.Rotator(0, 0, yaw), False)
    C.Report.ok(st, "Старт игрока: %s (%s)" % (rid, C.room_name(rid)))
    rep.data["start_room"] = rid

    # система сцены: свет по комнатам, солнце, меню
    sc, how = _one(SCENE_BP, "JK3D_Scene", unreal.Vector(0, 0, 0))
    if sc is None:
        C.Report.fail(st, "Система сцены: " + how)
    else:
        C.Report.ok(st, "Система сцены (свет, время суток, меню): " + how)

    # гид рядом со стартом
    g, how = _one(GUIDE_BP, "JK3D_Guide", loc + unreal.Vector(120, -30, 140))
    if g is None:
        C.Report.fail(st, "Гид: " + how)
    else:
        C.Report.ok(st, "ИИ-гид: " + how + " (здоровается после первого шага игрока)")
    rep.data["guide"] = g

    # зоны комнат: по одной на комнату, по размеру пола
    zcls = C.load_class(ZONE_BP)
    zones = {}
    if zcls is None:
        C.Report.fail(st, "Нет ассета зоны комнаты " + ZONE_BP)
    else:
        for a in C.actors():
            if a.get_class() == zcls:
                zones[str(a.get_editor_property("RoomId"))] = a
        added = 0
        for r in rooms.values():
            o, e = r["center"], r["extent"]
            z = zones.get(r["id"])
            if z is None:
                z = C.spawn(zcls, unreal.Vector(o.x, o.y, r["floor_top"] + ZONE_HEIGHT / 2),
                            lbl="JK3D_Zone_" + r["id"])
                z.set_editor_property("RoomId", r["id"])
                zones[r["id"]] = z
                added += 1
            z.set_actor_location(unreal.Vector(o.x, o.y, r["floor_top"] + ZONE_HEIGHT / 2), False, False)
            for b in z.get_components_by_class(unreal.BoxComponent):
                b.set_box_extent(unreal.Vector(max(20, e.x - 10), max(20, e.y - 10), ZONE_HEIGHT / 2))
        C.Report.ok(st, "Зоны комнат для рассказа гида: %d (новых %d)" % (len(zones), added))
        for rid in list(zones):
            if rid not in rooms:
                C.Report.warn(st, "Зона %s есть, а комнаты с таким полом нет — проверьте." % rid)
    rep.data["zones"] = zones
    return st
