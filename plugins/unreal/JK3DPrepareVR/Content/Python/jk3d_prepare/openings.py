# -*- coding: utf-8 -*-
"""Шаг «Открывание»: двери, окна, перегородки, фасады и ящики по настройкам вкладки «Открывание» в 3ds Max.

Каждый открывающийся объект прикрепляется к BP_MovablePart (MOV_<имя>), который в игре плавно
поворачивает его на RotYaw или сдвигает на вектор Move. Пешка находит такие объекты (FindDoor) и
открывает курком. Виды:
  swing / fold  — поворот вокруг оси (pivot объекта в 3ds Max = петля); IN — в свою комнату, OUT — наружу
  slide         — сдвиг вдоль полотна на «ход» (пара створок разъезжается от центра проёма)
  lift / drop   — подъём вверх / опускание вниз на «ход»
  pull          — выдвижение (ящик) от стены в комнату на «ход»
  anim          — анимация из 3ds Max: пока не переносится, объект остаётся на месте (в отчёте)
Мелкие детали внутри габарита полотна (ручки, накладки) едут вместе с ним."""
import unreal

from . import common as C

BP_PATH = "/Game/JK3D/Blueprints/BP_MovablePart"
TOL = 5.0


def _setp(obj, name, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def _floors():
    out = {}
    for a in C.actors():
        m = C.RX_FLOOR.match(C.label(a))
        if m:
            o, _ = a.get_actor_bounds(False)
            out[m.group(1).upper()] = o
    return out


def _room_center(floors, room, near):
    if room in floors:
        return floors[room]
    if not floors:
        return None
    return min(floors.values(), key=lambda c: (c.x - near.x) ** 2 + (c.y - near.y) ** 2)


def _mover(a, bp_class, existing):
    par = a.get_attach_parent_actor()
    if par and par.get_class() == bp_class:
        return par
    lbl = "MOV_" + C.label(a)
    bp = existing.get(lbl)
    if not bp:
        bp = C.actor_sub().spawn_actor_from_class(bp_class, a.get_actor_location(), unreal.Rotator(0, 0, 0))
        bp.set_actor_label(lbl)
        try:
            bp.set_folder_path("JK3D_VR/Openings")
        except Exception:
            pass
    for c in a.get_components_by_class(unreal.SceneComponent):     # до прикрепления: статичное к подвижному
        try:                                                        # Unreal не прикрепляет
            c.set_mobility(unreal.ComponentMobility.MOVABLE)
        except Exception:
            pass
    a.attach_to_actor(bp, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                      unreal.AttachmentRule.KEEP_WORLD, False)
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        try:
            c.set_can_ever_affect_navigation(False)
        except Exception:
            pass
    return bp


def _motion(o, a, floors, groups):
    """Вычисляет (yaw, move, описание) для одного объекта."""
    kind = o.get("kind") or "swing"
    room = (o.get("room") or "").upper()
    p = a.get_actor_location()
    c, e = a.get_actor_bounds(False)
    wide_x = e.x >= e.y
    travel = float(o.get("travel_cm") or 0)
    yaw, move = 0.0, unreal.Vector(0, 0, 0)
    if kind in ("swing", "fold"):
        ang = float(o.get("angle") or 90)
        vx, vy = c.x - p.x, c.y - p.y                      # от петли к центру полотна
        rc = _room_center(floors, room, c)
        s = 1.0
        if rc is not None:
            s = 1.0 if (-vy) * (rc.x - c.x) + vx * (rc.y - c.y) > 0 else -1.0
        if (o.get("dir") or "").upper() == "OUT":
            s = -s
        yaw = ang * s
        note = "поворот %+d°" % round(yaw)
        if abs(vx) + abs(vy) < 5:
            note += " [!] ось в центре полотна — поставьте pivot на петлю в 3ds Max"
        if kind == "fold":
            note += " (складная: показана поворотом всей створки)"
        return yaw, move, note
    if kind == "slide":
        dist = travel or 2 * max(e.x, e.y) * 0.9
        grp = groups.get(room, [])
        side = (o.get("side") or "").upper()
        if side in ("L", "R"):
            sgn = -1.0 if side == "L" else 1.0
        elif len(grp) >= 2:
            gx = sum(g.x for g in grp) / len(grp)
            gy = sum(g.y for g in grp) / len(grp)
            sgn = 1.0 if ((c.x - gx) if wide_x else (c.y - gy)) > 0 else -1.0
        else:
            sgn = 1.0
        move = unreal.Vector(sgn * dist, 0, 0) if wide_x else unreal.Vector(0, sgn * dist, 0)
        return yaw, move, "сдвиг %d см" % round(dist)
    if kind in ("lift", "drop"):
        dist = travel or 2 * e.z * 0.95
        move = unreal.Vector(0, 0, dist if kind == "lift" else -dist)
        return yaw, move, ("подъём" if kind == "lift" else "опускание") + " %d см" % round(dist)
    if kind == "pull":
        dist = travel or 40.0
        rc = _room_center(floors, room, c)
        # ящик выдвигается по своей тонкой оси — в сторону центра комнаты
        if wide_x:
            sgn = 1.0 if rc is None or rc.y > c.y else -1.0
            move = unreal.Vector(0, sgn * dist, 0)
        else:
            sgn = 1.0 if rc is None or rc.x > c.x else -1.0
            move = unreal.Vector(sgn * dist, 0, 0)
        return yaw, move, "выдвижение %d см" % round(dist)
    return None


def run(rep):
    st = rep.step("Открывание (двери, окна, мебель)")
    s = rep.data.get("settings") or {}
    items = [o for o in s.get("openings", []) if o.get("node")]
    if not items:
        from . import doors
        return doors.run(rep)                        # старый путь: по именам в Unreal
    bp_class = unreal.EditorAssetLibrary.load_blueprint_class(BP_PATH)
    if not bp_class:
        C.Report.fail(st, "Нет Blueprint %s — открывание не настроено." % BP_PATH)
        return st
    by_label = {}
    existing = {}
    for a in C.actors():
        if a.get_class() == bp_class:
            existing[C.label(a)] = a
        else:
            by_label.setdefault(C.label(a), a)
    floors = _floors()
    groups = {}
    for o in items:
        a = by_label.get(o["node"])
        if a is not None and o.get("kind") == "slide":
            groups.setdefault((o.get("room") or "").upper(), []).append(a.get_actor_bounds(False)[0])

    done, skipped, missing, pairs = [], [], [], []
    counts = {}
    for o in items:
        a = by_label.get(o["node"])
        if a is None:
            missing.append(o["node"])
            continue
        if not o.get("enabled", True):
            skipped.append(o["node"] + " (выключено в 3ds Max)")
            continue
        if o.get("kind") == "anim":
            skipped.append(o["node"] + " (анимация из 3ds Max — пока не переносится)")
            continue
        mot = _motion(o, a, floors, groups)
        if mot is None:
            skipped.append(o["node"])
            continue
        yaw, move, note = mot
        bp = _mover(a, bp_class, existing)
        _setp(bp, "RotYaw", yaw)
        _setp(bp, "Move", move)
        cat = o.get("category") or "door"
        C.add_tags(a, ["JK3D_Door", "JK3D_Open_" + (o.get("kind") or "swing").upper(), "JK3D_OpenCat_" + cat.upper()])
        C.add_tags(bp, ["JK3D_Open_" + (o.get("kind") or "swing").upper(), "JK3D_OpenCat_" + cat.upper()])
        counts[o.get("kind")] = counts.get(o.get("kind"), 0) + 1
        done.append("%s: %s" % (o["node"], note))
        pairs.append((a, bp))

    # мелкие детали (ручки, накладки) — едут вместе с полотном
    leaf_ids = {id(p[0]) for p in pairs}
    attached = 0
    for a in C.actors():
        if id(a) in leaf_ids or a.get_class() == bp_class or not C.mesh_components(a) or C.has_light(a):
            continue
        lb = C.label(a).upper()
        if lb.startswith(("ROOM_", "LIGHT_", "LED_", "APPL_")):
            continue
        par = a.get_attach_parent_actor()
        if par and par.get_class() == bp_class:
            continue
        co, ce = a.get_actor_bounds(False)
        for leaf, bp in pairs:
            lo, le = leaf.get_actor_bounds(False)
            if max(ce.x, ce.y, ce.z) > 0.6 * max(le.x, le.y, le.z):
                continue
            if all(abs(cc - ll) + ec <= el + TOL for cc, ll, ec, el in
                   ((co.x, lo.x, ce.x, le.x), (co.y, lo.y, ce.y, le.y), (co.z, lo.z, ce.z, le.z))):
                for comp in a.get_components_by_class(unreal.SceneComponent):
                    try:
                        comp.set_mobility(unreal.ComponentMobility.MOVABLE)
                    except Exception:
                        pass
                a.attach_to_actor(bp, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                                  unreal.AttachmentRule.KEEP_WORLD, False)
                attached += 1
                break

    names = {"swing": "распашных", "slide": "раздвижных", "fold": "складных", "lift": "подъёмных",
             "drop": "опускающихся", "pull": "выдвижных"}
    C.Report.ok(st, "Открывается курком: %d (%s)" % (len(done), ", ".join(
        "%s %d" % (names.get(k, k), v) for k, v in counts.items())))
    for d in done:
        C.Report.ok(st, "  " + d)
    if attached:
        C.Report.ok(st, "Ручки и мелкие детали прикреплены к створкам: %d" % attached)
    for m in missing:
        C.Report.warn(st, "Объект «%s» из 3ds Max не найден в Unreal (переименован или не экспортирован)." % m)
    for sk in skipped:
        C.Report.warn(st, "Не открывается: " + sk)
    C.Report.ok(st, "Если створка открывается не в ту сторону — выделите MOV_<имя> и поставьте Invert.")
    rep.data["doors"] = [p[0] for p in pairs]
    return st
