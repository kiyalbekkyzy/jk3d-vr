# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Настроить открывания» (v0.2)  · Unreal Engine 5.x
#  Запуск: Инструменты > Выполнить сценарий Python… > JK3D_SetupMovables.py
#  Для каждой двери/фасада по имени (DOOR_<КОМНАТА>_<№>_<техника>):
#    • ставит BP_MovablePart на ось (pivot) и прикрепляет к нему дверь
#    • распашная  L/R + IN/OUT + угол : считает, в какую сторону поворачивать
#      (IN — в сторону центра своей комнаты, OUT — от неё)
#    • раздвижная SLIDE_L / SLIDE_R / SLIDE_LR : сдвиг вдоль полотна на его ширину
#  Если дверь открывается не туда — выделите MOV_… и поставьте галочку Invert.
#  Повторный запуск безопасен (пересчитывает, Invert не трогает).
# =====================================================================
import unreal

BP_PATH = "/Game/JK3D/Blueprints/BP_MovablePart"
MOV_PREFIXES = ("DOOR_", "WIN_", "PART_", "FRONT_", "DRAWER_")

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report = []
def L(s):
    report.append(s)
    unreal.log("[JK3D] " + s)

def label(a):
    try:
        return a.get_actor_label()
    except Exception:
        return a.get_name()

def setp(obj, name, val):
    for n in (name, unreal.Name(name)):
        try:
            obj.set_editor_property(n, val)
            return True
        except Exception:
            pass
    return False

bp_class = unreal.EditorAssetLibrary.load_blueprint_class(BP_PATH)
if not bp_class:
    unreal.EditorDialog.show_message("JK3DStudio VR",
        "Не найден Blueprint " + BP_PATH + "\nПроверьте имя и папку.", unreal.AppMsgType.OK)
    raise SystemExit

actors = EAS.get_all_level_actors()

# --- полы комнат: КОМНАТА -> центр
floors = {}
for a in actors:
    lb = label(a).upper()
    if lb.startswith("ROOM_") and "_FLOOR" in lb:
        key = lb[5:lb.find("_FLOOR")]
        o, e = a.get_actor_bounds(False)
        floors[key] = o

def room_center(room, near):
    for k, c in floors.items():
        if k == room:
            return c
    for k, c in floors.items():
        if room in k or k in room:
            return c
    best, bd = None, 1e30
    for k, c in floors.items():
        d = (c.x - near.x) ** 2 + (c.y - near.y) ** 2
        if d < bd:
            best, bd = c, d
    return best

existing = {}
for a in actors:
    if a.get_class() == bp_class:
        existing[label(a)] = a

# --- раздвижные створки по комнатам: чтобы пара разъезжалась в разные стороны
slide_groups = {}
for a in actors:
    LB = label(a).upper()
    if LB.startswith(MOV_PREFIXES) and "_SLIDE" in LB and a.get_class() != bp_class:
        t = LB.split("_")
        o, e = a.get_actor_bounds(False)
        slide_groups.setdefault(t[1] if len(t) > 1 else "", []).append(o)

done, skipped, pairs = [], [], []
for a in actors:
    lb = label(a)
    LB = lb.upper()
    if not LB.startswith(MOV_PREFIXES) or a.get_class() == bp_class:
        continue
    t = LB.split("_")
    room = t[1] if len(t) > 1 else ""
    tech = t[3:] if len(t) > 3 else []
    if "FIX" in tech or not tech:
        skipped.append(lb)
        continue

    p = a.get_actor_location()
    o, e = a.get_actor_bounds(False)

    # родитель BP (если уже ставили)
    par = a.get_attach_parent_actor()
    if par and par.get_class() == bp_class:
        bp = par
        p = bp.get_actor_location()
    else:
        bp = existing.get("MOV_" + lb)
        if not bp:
            bp = EAS.spawn_actor_from_class(bp_class, p, unreal.Rotator(0, 0, 0))
            bp.set_actor_label("MOV_" + lb)
        a.attach_to_actor(bp, "", unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, False)

    yaw, move, how = 0.0, unreal.Vector(0, 0, 0), ""
    if any(x.startswith("SLIDE") for x in tech):
        wide_x = e.x >= e.y
        dist = 2 * max(e.x, e.y) * 0.9
        grp = slide_groups.get(room, [])
        if len(grp) >= 2:
            # пара/группа створок: каждая едет от общего центра проёма наружу
            gx = sum(c.x for c in grp) / len(grp)
            gy = sum(c.y for c in grp) / len(grp)
            d = (o.x - gx) if wide_x else (o.y - gy)
            sgn = 1.0 if d > 0 else -1.0
        else:
            sgn = -1.0 if "SLIDE_L" in LB and "SLIDE_LR" not in LB else 1.0
        move = unreal.Vector(sgn * dist, 0, 0) if wide_x else unreal.Vector(0, sgn * dist, 0)
        how = "сдвиг %d см %s" % (round(dist), "→" if sgn > 0 else "←")
    elif ("L" in tech or "R" in tech) and ("IN" in tech or "OUT" in tech):
        ang = 90.0
        for x in reversed(tech):
            if x.isdigit():
                ang = float(x)
                break
        vx, vy = o.x - p.x, o.y - p.y          # от петли к центру полотна
        rc = room_center(room, o)
        s = 1.0
        if rc is not None:
            dot = (-vy) * (rc.x - o.x) + vx * (rc.y - o.y)
            s = 1.0 if dot > 0 else -1.0
        if "OUT" in tech:
            s = -s
        if abs(vx) + abs(vy) < 5:
            how = "[!] ось в центре полотна — проверьте pivot"
        yaw = ang * s
        how = how or ("поворот %+d°" % round(yaw))
    elif "UP" in tech or "DOWN" in tech:
        skipped.append(lb + " (UP/DOWN — в следующей версии)")
        continue
    else:
        skipped.append(lb)
        continue

    setp(bp, "RotYaw", yaw)
    setp(bp, "Move", move)
    done.append("%s : %s" % (lb, how))
    pairs.append((a, bp))

# --- мелкие детали на полотне (окошко для кошки, ручка, глазок, накладка):
#     объект целиком лежит внутри габарита полотна (+5 см) -> едет вместе с дверью
TOL = 5.0
leaf_set = set(id(p[0]) for p in pairs)
attached = []
for a in actors:
    if id(a) in leaf_set or a.get_class() == bp_class:
        continue
    if not a.get_components_by_class(unreal.StaticMeshComponent):
        continue
    if a.get_components_by_class(unreal.LightComponentBase):
        continue
    LB = label(a).upper()
    if LB.startswith(("ROOM_", "LIGHT_", "LED_")):
        continue
    par = a.get_attach_parent_actor()
    if par and par.get_class() == bp_class:
        continue
    co, ce = a.get_actor_bounds(False)
    for leaf, bp in pairs:
        lo, le = leaf.get_actor_bounds(False)
        # деталь должна быть заметно меньше полотна (коробка/наличник — нет)
        if max(ce.x, ce.y, ce.z) > 0.6 * max(le.x, le.y, le.z):
            continue
        inside = all(abs(c - l) + ec <= el + TOL for c, l, ec, el in
                     ((co.x, lo.x, ce.x, le.x), (co.y, lo.y, ce.y, le.y), (co.z, lo.z, ce.z, le.z)))
        if inside:
            try:
                a.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            except Exception:
                pass
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                try:
                    c.set_can_ever_affect_navigation(False)
                except Exception:
                    pass
            a.attach_to_actor(bp, "", unreal.AttachmentRule.KEEP_WORLD,
                              unreal.AttachmentRule.KEEP_WORLD,
                              unreal.AttachmentRule.KEEP_WORLD, False)
            attached.append("%s → %s" % (label(a), label(leaf)))
            break

L("Настроено подвижных элементов: %d" % len(done))
for d in done:
    L("   " + d)
if attached:
    L("Мелкие детали прикреплены к дверям: %d" % len(attached))
    for s in attached:
        L("   " + s)
if skipped:
    L("Пропущено (нет техники в имени или FIX): %d" % len(skipped))
    for s in skipped:
        L("   " + s)
L("")
L("Если дверь откроется не туда: выделите MOV_<имя> → галочка Invert.")
L("Сохраните: Ctrl+Shift+S")
unreal.EditorDialog.show_message("JK3DStudio VR — Настроить открывания",
                                 "\n".join(report), unreal.AppMsgType.OK)
