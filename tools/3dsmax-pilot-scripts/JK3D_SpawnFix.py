# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Появляться на полу» (v0.1)
#  1) BP_JK3D_XRPawn: при появлении НЕ выталкивать (Always Spawn)
#  2) Удаляет лишние PlayerStart (оставляет один)
#  3) Ставит PlayerStart на пол прихожей (ROOM_*HALL*_FLOOR),
#     в 1,2 м от входной двери, лицом в квартиру (если дверь найдена)
#  Показывает отчёт в окне.
# =====================================================================
import unreal, math

EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
rep = ["Уровень: " + world.get_name()]

# 1. не выталкивать
P = "/Game/JK3D/Blueprints/BP_JK3D_XRPawn"
try:
    d = unreal.get_default_object(EAL.load_blueprint_class(P))
    d.set_editor_property("spawn_collision_handling_method",
                          unreal.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN)
    EAL.save_asset(P)
    rep.append("1. BP_JK3D_XRPawn: выталкивание при появлении выключено")
except Exception as e:
    rep.append("1. [!] не удалось: %s" % e)

A = EAS.get_all_level_actors()
lab = lambda a: a.get_actor_label().upper()

# 2. один PlayerStart
ps = [a for a in A if isinstance(a, unreal.PlayerStart)]
rep.append("2. PlayerStart найдено: %d" % len(ps))
for i, p in enumerate(ps):
    l = p.get_actor_location()
    rep.append("     было: x=%d y=%d z=%d" % (l.x, l.y, l.z))
for p in ps[1:]:
    EAS.destroy_actor(p)
if not ps:
    ps = [EAS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))]
p = ps[0]

# 3. на пол прихожей
floors = [a for a in A if lab(a).startswith("ROOM_") and "_FLOOR" in lab(a)]
hall = [f for f in floors if "HALL" in lab(f)] or floors
if not hall:
    rep.append("3. [!] нет полов ROOM_..._FLOOR — это не уровень квартиры!")
else:
    fo, fe = hall[0].get_actor_bounds(False)
    fz = fo.z + fe.z
    door = next((a for a in A if lab(a).startswith("DOOR_HALL")), None)
    if door:
        do = door.get_actor_bounds(False)[0]
        dx, dy = fo.x - do.x, fo.y - do.y
        n = math.hypot(dx, dy) or 1.0
        dx, dy = dx / n, dy / n
        loc = unreal.Vector(do.x + dx * 120, do.y + dy * 120, fz + 2)
        yaw = math.degrees(math.atan2(dy, dx))
    else:
        loc, yaw = unreal.Vector(fo.x, fo.y, fz + 2), 0.0
    p.set_actor_location(loc, False, False)
    p.set_actor_rotation(unreal.Rotator(0, 0, yaw), False)
    rep.append("3. PlayerStart поставлен на пол %s: x=%d y=%d z=%d"
               % (hall[0].get_actor_label(), loc.x, loc.y, loc.z))

rep.append("\nСохраните: Ctrl+Shift+S")
msg = "\n".join(rep)
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Появление на полу", msg, unreal.AppMsgType.OK)
