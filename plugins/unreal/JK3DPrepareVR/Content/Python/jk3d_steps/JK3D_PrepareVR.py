# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Подготовить VR» (v0.1)  · Unreal Engine 5.x
#  Запуск: Инструменты > Выполнить скрипт Python… > JK3D_PrepareVR.py
#  Что делает:
#   1) свет: все источники -> Movable (живой свет, без запекания),
#      метки комнат Room_<КОМНАТА> по имени LIGHT_/LED_
#   2) коллизия: Use Complex As Simple + BlockAll — по полу можно ходить/телепортироваться
#   3) двери/фасады (DOOR_ WIN_ PART_ FRONT_ DRAWER_): Movable, метка JK3D_Movable,
#      не перекрывают NavMesh (чтобы телепорт проходил через проёмы)
#   4) полы ROOM_*_FLOOR: метки JK3D_Floor + Room_<КОМНАТА>
#   5) NavMeshBoundsVolume (если уже поставлен) — подгоняет под квартиру
#   6) PlayerStart — ставит в центр прихожей (ROOM_HALL_FLOOR)
#  Повторный запуск безопасен.
# =====================================================================
import unreal

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

report = []
def L(s):
    report.append(s)
    unreal.log("[JK3D] " + s)

MOV_PREFIXES = ("DOOR_", "WIN_", "PART_", "FRONT_", "DRAWER_")
MOVABLE = unreal.ComponentMobility.MOVABLE

def label(a):
    try:
        return a.get_actor_label()
    except Exception:
        return a.get_name()

def add_tag(a, t):
    tags = list(a.tags)
    if unreal.Name(t) not in tags:
        tags.append(unreal.Name(t))
        a.tags = tags

def room_from(lbl, prefix):
    # LIGHT_BEDROOM_03 -> BEDROOM ; ROOM_HALL_FLOOR -> HALL
    s = lbl.upper()[len(prefix):]
    if prefix == "ROOM_":
        i = s.find("_FLOOR")
        return s[:i] if i >= 0 else s
    parts = s.split("_")
    return "_".join(parts[:-1]) if len(parts) > 1 else s

actors = EAS.get_all_level_actors()
L("Акторов в уровне: %d" % len(actors))

# ---------------------------------------------------------------- 1. Свет
n_lights = 0
rooms_light = {}
for a in actors:
    comps = a.get_components_by_class(unreal.LightComponentBase)
    if not comps:
        continue
    for c in comps:
        try:
            c.set_mobility(MOVABLE)
            n_lights += 1
        except Exception:
            pass
    try:
        a.root_component.set_mobility(MOVABLE)
    except Exception:
        pass
    lb = label(a).upper()
    if lb.startswith("LIGHT_"):
        r = room_from(lb, "LIGHT_")
        add_tag(a, "Room_" + r)
        add_tag(a, "JK3D_Light")
        rooms_light[r] = rooms_light.get(r, 0) + 1
L("1. Свет: %d источников -> Movable" % n_lights)
for r in sorted(rooms_light):
    L("     LIGHT_%s : %d" % (r, rooms_light[r]))

try:
    ws = UES.get_editor_world().get_world_settings()
    ws.set_editor_property("force_no_precomputed_lighting", True)
    L("   World Settings: запекание света выключено")
except Exception as e:
    L("   [!] Не удалось выключить запекание: %s" % e)

# ---------------------------------------------------------------- 2-4. Геометрия
meshes = set()
n_mov = 0
n_led = 0
floors = []
for a in actors:
    smcs = a.get_components_by_class(unreal.StaticMeshComponent)
    if not smcs:
        continue
    lb = label(a).upper()
    is_mov = lb.startswith(MOV_PREFIXES)
    for c in smcs:
        sm = c.static_mesh
        if sm:
            meshes.add(sm)
        try:
            if is_mov:
                c.set_mobility(MOVABLE)
                c.set_collision_profile_name("BlockAllDynamic")
                c.set_can_ever_affect_navigation(False)
            else:
                c.set_collision_profile_name("BlockAll")
        except Exception:
            pass
    if is_mov:
        try:
            a.root_component.set_mobility(MOVABLE)
        except Exception:
            pass
        add_tag(a, "JK3D_Movable")
        n_mov += 1
    elif lb.startswith("LED_"):
        add_tag(a, "Room_" + room_from(lb, "LED_"))
        add_tag(a, "JK3D_LED")
        n_led += 1
    elif lb.startswith("ROOM_") and "_FLOOR" in lb:
        add_tag(a, "JK3D_Floor")
        add_tag(a, "Room_" + room_from(lb, "ROOM_"))
        floors.append(a)

n_col = 0
changed = []
for sm in meshes:
    try:
        bs = sm.get_editor_property("body_setup")
        if bs and bs.get_editor_property("collision_trace_flag") != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            changed.append(sm)
        n_col += 1
    except Exception:
        pass
if changed:
    with unreal.ScopedSlowTask(len(changed), "JK3D: сохраняю коллизию мешей…") as task:
        task.make_dialog(True)
        for sm in changed:
            task.enter_progress_frame(1)
            try:
                unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
            except Exception:
                pass
L("2. Коллизия Complex-as-Simple: %d мешей (изменено %d)" % (n_col, len(changed)))
L("3. Подвижных элементов: %d (Movable, не мешают NavMesh)" % n_mov)
L("   Подсветка LED_: %d" % n_led)
L("4. Полов ROOM_*_FLOOR: %d" % len(floors))

# ---------------------------------------------------------------- 5. NavMesh
if floors:
    mn = [1e20, 1e20, 1e20]
    mx = [-1e20, -1e20, -1e20]
    for f in floors:
        o, e = f.get_actor_bounds(False)
        for i, (oc, ec) in enumerate(((o.x, e.x), (o.y, e.y), (o.z, e.z))):
            mn[i] = min(mn[i], oc - ec)
            mx[i] = max(mx[i], oc + ec)
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    zf = mx[2]
    vols = [a for a in actors if isinstance(a, unreal.NavMeshBoundsVolume)]
    if vols:
        v = vols[0]
        v.set_actor_location(unreal.Vector(cx, cy, zf + 100), False, False)
        # кисть объёма по умолчанию 200x200x200 см (половина = 100)
        v.set_actor_scale3d(unreal.Vector((mx[0] - mn[0]) / 200 * 1.05,
                                          (mx[1] - mn[1]) / 200 * 1.05,
                                          3.0))
        L("5. NavMeshBoundsVolume подогнан под квартиру")
    else:
        L("5. [!] NavMeshBoundsVolume не найден — поставьте его (см. инструкцию) и запустите скрипт ещё раз")

    # ------------------------------------------------------------ 6. PlayerStart
    hall = [f for f in floors if "HALL" in label(f).upper()] or floors
    o, e = hall[0].get_actor_bounds(False)
    loc = unreal.Vector(o.x, o.y, o.z + e.z + 100)
    ps = [a for a in actors if isinstance(a, unreal.PlayerStart)]
    if ps:
        ps[0].set_actor_location(loc, False, False)
        L("6. PlayerStart перенесён в %s" % label(hall[0]))
    else:
        EAS.spawn_actor_from_class(unreal.PlayerStart, loc, unreal.Rotator(0, 0, 0))
        L("6. PlayerStart создан в %s" % label(hall[0]))
else:
    L("5-6. [!] Полы ROOM_*_FLOOR не найдены — NavMesh и PlayerStart пропущены")

L("ГОТОВО. Теперь: Файл > Сохранить всё (Ctrl+Shift+S)")
unreal.EditorDialog.show_message("JK3DStudio VR — Подготовить VR",
                                 "\n".join(report),
                                 unreal.AppMsgType.OK)
