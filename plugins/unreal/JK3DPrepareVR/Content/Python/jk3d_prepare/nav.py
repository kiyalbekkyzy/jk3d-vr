# -*- coding: utf-8 -*-
"""Шаг 4. Стены, мебель и навигация: ходить можно только по полу, проходы свободны,
на крышу и мебель попасть нельзя."""
import os

import unreal

from . import common as C

MARGIN = 20.0          # запас вокруг пола, см
Z_BELOW = 50.0         # объём навигации: от пола −50 см ...
Z_ABOVE = 30.0         # ... до +30 см — сетка не строится на мебели и крыше


def _doors_off_nav(doors):
    n = 0
    for d in doors:
        for c in d.get_components_by_class(unreal.PrimitiveComponent):
            try:
                if c.get_editor_property("can_ever_affect_navigation"):
                    c.set_editor_property("can_ever_affect_navigation", False)
                    n += 1
            except Exception:
                pass
    return n


def _collision(rep_step):
    """Все статические сетки квартиры должны блокировать игрока (стены и мебель непроходимы)."""
    fixed = 0
    for a in C.actors():
        if C.RX_LIGHT.match(C.label(a)) and not C.mesh_components(a):
            continue
        for m in C.mesh_components(a):
            try:
                if m.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION and m.is_visible():
                    m.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
                    fixed += 1
            except Exception:
                pass
    C.Report.ok(rep_step, "Коллизия включена у %d сеток, где её не было" % fixed if fixed
                else "Коллизия у всех видимых сеток уже включена")


def run(rep):
    st = rep.step("Стены, двери и навигация")
    rooms = rep.data.get("rooms") or {}
    if not rooms:
        C.Report.fail(st, "Нет комнат — шаг пропущен.")
        return st
    _collision(st)

    n = _doors_off_nav(rep.data.get("doors", []))
    C.Report.ok(st, "Двери не перекрывают проходы в навигации: изменено компонентов — %d" % n)

    xs0 = min(r["center"].x - r["extent"].x for r in rooms.values()) - MARGIN
    xs1 = max(r["center"].x + r["extent"].x for r in rooms.values()) + MARGIN
    ys0 = min(r["center"].y - r["extent"].y for r in rooms.values()) - MARGIN
    ys1 = max(r["center"].y + r["extent"].y for r in rooms.values()) + MARGIN
    fz = min(r["floor_top"] for r in rooms.values())
    zc = fz + (Z_ABOVE - Z_BELOW) / 2
    ze = (Z_ABOVE + Z_BELOW) / 2

    vols = C.find_by_class("NavMeshBoundsVolume")
    if vols:
        v = vols[0]
        for extra in vols[1:]:
            C.actor_sub().destroy_actor(extra)
    else:
        v = C.spawn(unreal.NavMeshBoundsVolume, unreal.Vector(0, 0, 0), lbl="JK3D_NavBounds")
    # у стандартного объёма габарит ±100 см, поэтому масштаб = половина размера / 100
    v.set_actor_location(unreal.Vector((xs0 + xs1) / 2, (ys0 + ys1) / 2, zc), False, False)
    v.set_actor_scale3d(unreal.Vector((xs1 - xs0) / 200, (ys1 - ys0) / 200, ze / 100))
    C.Report.ok(st, "Объём навигации: %.1f × %.1f м, высота от пола −%d…+%d см (без крыши и мебели)"
                % ((xs1 - xs0) / 100, (ys1 - ys0) / 100, Z_BELOW, Z_ABOVE))

    unreal.SystemLibrary.execute_console_command(C.editor_world(), "RebuildNavigation")

    if os.environ.get("JK3D_BUILD_REQUEST"):
        C.Report.ok(st, "Сборка в фоне: навигация построится при запуске программы (RuntimeGeneration=Dynamic)")
        return st
    # проверка: сколько точек пола каждой комнаты доступно для ходьбы
    w = C.editor_world()
    for r in rooms.values():
        o, e = r["center"], r["extent"]
        ok = tot = 0
        step = 40.0
        x = o.x - e.x + 20
        while x < o.x + e.x - 10:
            y = o.y - e.y + 20
            while y < o.y + e.y - 10:
                tot += 1
                try:
                    if unreal.NavigationSystemV1.project_point_to_navigation(
                            w, unreal.Vector(x, y, r["floor_top"]), None, None, unreal.Vector(5, 5, 60)):
                        ok += 1
                except Exception:
                    pass
                y += step
            x += step
        share = ok / tot if tot else 0
        r["walkable_share"] = round(share, 2)
        msg = "%s: доступно для ходьбы %d%% пола" % (r["id"], round(share * 100))
        if share < 0.3:
            C.Report.warn(st, msg + " — мало: возможно, сетка ещё строится или пол перекрыт мебелью. "
                                    "Запустите шаг ещё раз через несколько секунд.")
        else:
            C.Report.ok(st, msg)
    return st
