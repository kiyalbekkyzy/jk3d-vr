# -*- coding: utf-8 -*-
"""Шаг 1. Анализ сцены: комнаты, высоты, свет, двери, выключатели, техника, подозрительные имена."""
import unreal

from . import common as C

CEILING_MIN = 200.0     # потолок ищем не ниже 2 м над полом
CEILING_MAX = 450.0


def _ceiling_height(room, all_actors):
    """Высота потолка: плоский объект над комнатой, покрывающий большую часть её площади.
    Запасной вариант — верх светящейся подсветки (LEDGLOW) комнаты."""
    o, e, fz = room["center"], room["extent"], room["floor_top"]
    best = None
    for a in all_actors:
        if a is room["actor"] or not C.mesh_components(a):
            continue
        ao, ae = C.bounds(a)
        if ae.z > 15:                       # не плоский объект
            continue
        h = ao.z - ae.z - fz                # нижняя грань над полом
        if not (CEILING_MIN <= h <= CEILING_MAX):
            continue
        ox = max(0.0, min(o.x + e.x, ao.x + ae.x) - max(o.x - e.x, ao.x - ae.x))
        oy = max(0.0, min(o.y + e.y, ao.y + ae.y) - max(o.y - e.y, ao.y - ae.y))
        cover = (ox * oy) / max(1.0, 4 * e.x * e.y)
        if cover >= 0.5 and (best is None or h < best):
            best = h
    if best is None:
        glows = [g for g in room["glow"]]
        if glows:
            best = max(C.bounds(g)[0].z + C.bounds(g)[1].z for g in glows) - fz
    return round(best / 100.0, 2) if best else None


def run(rep):
    st = rep.step("Анализ сцены")
    acts = C.actors()
    rooms = {}
    for a in acts:
        m = C.RX_FLOOR.match(C.label(a))
        if m and C.mesh_components(a):
            o, e = C.bounds(a)
            rid = m.group(1).upper()
            rooms[rid] = {"id": rid, "actor": a, "label": C.label(a), "center": o, "extent": e,
                          "floor_top": o.z + e.z, "size_m": (round(2 * e.x / 100, 2), round(2 * e.y / 100, 2)),
                          "area_m2": round(4 * e.x * e.y / 1e4, 1),
                          "lights": [], "glow": [], "doors": [], "switches": [], "appliances": []}
    if not rooms:
        C.Report.fail(st, "Не найдено ни одного пола ROOM_<КОМНАТА>_FLOOR. Переименуйте полы в 3ds Max и "
                          "повторите экспорт — без комнат плагин не сможет расставить свет, зоны и навигацию.")
        rep.data["rooms"] = {}
        return st

    def room_of(a):
        o, _ = C.bounds(a)
        hits = [r for r in rooms.values() if C.point_in_xy(r["center"], r["extent"], o.x, o.y, 5)]
        if not hits:
            return None
        return min(hits, key=lambda r: r["extent"].x * r["extent"].y)    # самая маленькая подходящая

    doors, lights, glows, switches, appl, old, suspicious, unassigned = [], [], [], [], [], [], [], []
    for a in acts:
        lb = C.label(a)
        if C.RX_OLD.match(lb):
            old.append(lb)
            continue
        if C.RX_DOOR.match(lb):
            doors.append(a)
            r = room_of(a)
            if r:
                r["doors"].append(a)
            continue
        if C.RX_APPL.match(lb):
            appl.append(a)
            r = room_of(a)
            if r:
                r["appliances"].append(a)
            continue
        if C.RX_SWITCH.match(lb):
            switches.append(a)
            r = room_of(a)
            if r:
                r["switches"].append(a)
            continue
        if C.RX_LIGHT.match(lb):
            r = room_of(a)
            if C.has_light(a):
                lights.append(a)
                if r:
                    r["lights"].append(a)
            elif C.RX_GLOW.match(lb) and C.mesh_components(a):
                # Светящаяся геометрия подсветки обычно тонкая (лента). Объёмный объект с именем LED_
                # — подозрительно: так духовка и микроволновка попали в «подсветку».
                _, e = C.bounds(a)
                dims = sorted([e.x, e.y, e.z])
                if dims[0] > 8 and dims[1] > 15:
                    suspicious.append((lb, round(2 * e.x), round(2 * e.y), round(2 * e.z)))
                glows.append(a)
                if r:
                    r["glow"].append(a)
            if r is None:
                unassigned.append(lb)

    for r in rooms.values():
        r["ceiling_m"] = _ceiling_height(r, acts)

    # ---------- отчёт
    C.Report.ok(st, "Комнат: %d — %s" % (len(rooms), ", ".join(
        "%s (%s, ≈%s м²)" % (r["id"], C.room_name(r["id"]), r["area_m2"]) for r in rooms.values())))
    heights = sorted({r["ceiling_m"] for r in rooms.values() if r["ceiling_m"]})
    if heights:
        C.Report.ok(st, "Высота потолка: " + ", ".join("%.2f м" % h for h in heights))
    else:
        C.Report.warn(st, "Высоту потолка определить не удалось — укажите её в паспорте вручную.")
    C.Report.ok(st, "Источников света: %d, светящейся подсветки: %d, выключателей: %d, дверей: %d, техники (APPL_): %d"
                % (len(lights), len(glows), len(switches), len(doors), len(appl)))
    if old:
        C.Report.ok(st, "Старых объектов OLD_ (будут скрыты): %d" % len(old))
    for lb, x, y, z in suspicious:
        C.Report.warn(st, "«%s» назван как подсветка, но это объёмный предмет %d×%d×%d см. Если это техника или мебель, "
                          "переименуйте в APPL_<КОМНАТА>_<имя> — иначе он будет исчезать вместе с выключенным светом."
                      % (lb, x, y, z))
    for lb in unassigned[:20]:
        C.Report.warn(st, "«%s» не попадает ни в одну комнату (нет пола ROOM_..._FLOOR под ним)." % lb)
    for r in rooms.values():
        if not r["lights"] and not r["glow"]:
            C.Report.warn(st, "В комнате %s не найдено ни одного светильника." % r["id"])
    C.Report.ok(st, "Площади посчитаны по габаритам пола — для Г-образных комнат это завышение, уточните в паспорте.")

    rep.data["rooms"] = rooms
    if rep.data.get("settings"):
        from . import settings as S
        S.apply_rooms(rep, st)
    rep.data["doors"] = doors
    rep.data["lights"] = lights
    rep.data["glows"] = glows
    rep.data["switches"] = switches
    rep.data["appliances"] = appl
    rep.data["suspicious"] = suspicious
    return st
