# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Раздвижная пара (купе)» (v0.1)
#  Для каждой комнаты с ДВУМЯ створками DOOR_<КОМНАТА>_..._SLIDE:
#   • левая (если смотреть снаружи комнаты) створка: Move = на место правой
#   • правая створка: Move = на место левой
#   • ставит BP_SlidePair в центр проёма: PanelL, PanelR, Normal (наружу)
#  Распашным дверям ставит метку JK3D_Hinge (для клавиши «1»).
#  Требуется Blueprint /Game/JK3D/Blueprints/BP_SlidePair.
#  Повторный запуск безопасен.
# =====================================================================
import unreal, math

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
lab = lambda a: a.get_actor_label()
mov_cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/JK3D/Blueprints/BP_MovablePart")
pair_cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/JK3D/Blueprints/BP_SlidePair")
rep = []


def setp(o, name, v):
    try:
        o.set_editor_property(name, v)
        return True
    except Exception:
        return False


def center_of(mov):
    """центр створки: по всем прикреплённым к MOV_ объектам"""
    mn, mx = [1e20] * 3, [-1e20] * 3
    for ch in mov.get_attached_actors():
        o, e = ch.get_actor_bounds(False)
        for i, (oc, ec) in enumerate(((o.x, e.x), (o.y, e.y), (o.z, e.z))):
            mn[i] = min(mn[i], oc - ec)
            mx[i] = max(mx[i], oc + ec)
    if mn[0] > 1e19:
        return mov.get_actor_location()
    return unreal.Vector((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, (mn[2] + mx[2]) / 2)


floors = {}
for a in A:
    u = lab(a).upper()
    if u.startswith("ROOM_") and "_FLOOR" in u:
        floors[u[5:u.find("_FLOOR")]] = a.get_actor_bounds(False)[0]

if not pair_cls:
    unreal.EditorDialog.show_message("JK3DStudio VR",
        "Не найден /Game/JK3D/Blueprints/BP_SlidePair — сначала создайте его по инструкции.",
        unreal.AppMsgType.OK)
    raise SystemExit

for a in A:
    if a.get_class() == pair_cls:
        EAS.destroy_actor(a)

groups, n_hinge = {}, 0
for a in A:
    if a.get_class() != mov_cls:
        continue
    u = lab(a).upper()
    if "_SLIDE" in u:
        groups.setdefault(u.split("_")[2], []).append(a)      # MOV_DOOR_<ROOM>_...
    else:
        tags = list(a.tags)
        if unreal.Name("JK3D_Hinge") not in tags:
            tags.append(unreal.Name("JK3D_Hinge"))
            a.tags = tags
        n_hinge += 1

for room, movs in groups.items():
    if len(movs) != 2:
        rep.append("[!] %s: створок %d (нужно 2) — пропущено" % (room, len(movs)))
        continue
    c1, c2 = center_of(movs[0]), center_of(movs[1])
    ax, ay = c2.x - c1.x, c2.y - c1.y
    L = math.hypot(ax, ay) or 1.0
    nx, ny = -ay / L, ax / L                                   # нормаль к проёму
    dc = unreal.Vector((c1.x + c2.x) / 2, (c1.y + c2.y) / 2, min(c1.z, c2.z))
    rc = floors.get(room)
    if rc and (rc.x - dc.x) * nx + (rc.y - dc.y) * ny > 0:   # нормаль — наружу из комнаты
        nx, ny = -nx, -ny
    rx, ry = ny, -nx                                          # «вправо» для того, кто смотрит снаружи
    d1, d2 = c1.x * rx + c1.y * ry, c2.x * rx + c2.y * ry
    pl, pr = (movs[0], movs[1]) if d1 < d2 else (movs[1], movs[0])
    w = abs(d2 - d1)
    setp(pl, "RotYaw", 0.0); setp(pr, "RotYaw", 0.0)
    setp(pl, "Invert", False); setp(pr, "Invert", False)
    setp(pl, "Move", unreal.Vector(rx * w, ry * w, 0))
    setp(pr, "Move", unreal.Vector(-rx * w, -ry * w, 0))
    pair = EAS.spawn_actor_from_class(pair_cls, dc, unreal.Rotator(0, 0, 0))
    pair.set_actor_label("PAIR_" + room)
    ok = setp(pair, "PanelL", pl) and setp(pair, "PanelR", pr) and setp(pair, "Normal", unreal.Vector(nx, ny, 0))
    rep.append("%s: левая %s, правая %s, ход %d см%s" %
               (room, lab(pl), lab(pr), round(w), "" if ok else "  [!] проверьте переменные PanelL/PanelR/Normal"))

rep += ["", "Распашных дверей с меткой JK3D_Hinge: %d" % n_hinge,
        "Сохраните: Ctrl+Shift+S"]
unreal.EditorDialog.show_message("JK3DStudio VR — Раздвижная пара", "\n".join(rep), unreal.AppMsgType.OK)
