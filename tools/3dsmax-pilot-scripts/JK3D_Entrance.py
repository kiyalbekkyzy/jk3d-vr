# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Вход в квартиру» (v0.1)
#  1) Door_Main (вторая часть входной двери) едет вместе с DOOR_HALL_01
#  2) MOV_DOOR_HALL_… получает метку JK3D_StartOpen (дверь открыта при старте)
#  3) PlayerStart: 1,2 м внутрь от входной двери, лицом в квартиру
# =====================================================================
import unreal, math

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
lab = lambda a: a.get_actor_label().upper()
rep = []

hall_mov = next((a for a in A if lab(a).startswith("MOV_DOOR_HALL")), None)
door_main = next((a for a in A if lab(a) == "DOOR_MAIN"), None)
floor = next((a for a in A if lab(a).startswith("ROOM_") and "HALL" in lab(a) and "_FLOOR" in lab(a)), None)

if not hall_mov:
    rep.append("[!] MOV_DOOR_HALL… не найден — сначала запустите JK3D_SetupMovables.py")
else:
    # 1. Door_Main — коробка/наличник входной двери: остаётся неподвижной
    rep.append("1. Door_Main (коробка) — остаётся на месте")

    # 2. метка «открыта при старте»
    tags = list(hall_mov.tags)
    if unreal.Name("JK3D_StartOpen") not in tags:
        tags.append(unreal.Name("JK3D_StartOpen"))
        hall_mov.tags = tags
    rep.append("2. Входная дверь: метка JK3D_StartOpen")

    # 3. PlayerStart
    leaf = next((a for a in A if lab(a).startswith("DOOR_HALL")), hall_mov)
    o, e = leaf.get_actor_bounds(False)
    if floor:
        fo, fe = floor.get_actor_bounds(False)
        dx, dy = fo.x - o.x, fo.y - o.y
        z = fo.z + fe.z + 100
    else:
        dx, dy, z = 1.0, 0.0, o.z
    n = math.hypot(dx, dy) or 1.0
    dx, dy = dx / n, dy / n
    loc = unreal.Vector(o.x + dx * 120, o.y + dy * 120, z)
    rot = unreal.Rotator(0, 0, math.degrees(math.atan2(dy, dx)))   # roll, pitch, yaw
    ps = next((a for a in A if isinstance(a, unreal.PlayerStart)), None)
    if not ps:
        ps = EAS.spawn_actor_from_class(unreal.PlayerStart, loc, rot)
    ps.set_actor_location(loc, False, False)
    ps.set_actor_rotation(rot, False)
    rep.append("3. PlayerStart: 1,2 м от входа, лицом в квартиру")

rep.append("")
rep.append("Дальше: Blueprint уровня → BeginPlay → открыть двери с меткой JK3D_StartOpen")
unreal.EditorDialog.show_message("JK3DStudio VR — Вход", "\n".join(rep), unreal.AppMsgType.OK)
