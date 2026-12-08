# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Крыша от засветов» (v0.1)
#  1) Невидимая плита 30 см над квартирой: в игре не видна, но отбрасывает
#     тень и блокирует свет неба (Lumen) — свет заходит только через окна.
#  2) Двусторонние тени у всей геометрии (тонкие стены/потолок держат солнце).
#  Повторный запуск безопасен (плита пересоздаётся по габаритам квартиры).
# =====================================================================
import unreal

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
lab = lambda a: a.get_actor_label().upper()

# габарит квартиры по геометрии Datasmith (без неба/объёмов)
mn = [1e20] * 3
mx = [-1e20] * 3
n2 = 0
for a in A:
    smcs = a.get_components_by_class(unreal.StaticMeshComponent)
    if not smcs or "SKYSPHERE" in lab(a) or lab(a).startswith("JK3D_"):
        continue
    o, e = a.get_actor_bounds(False)
    if e.x > 5000 or e.y > 5000:        # гигантские объекты (небо, земля) пропускаем
        continue
    for i, (oc, ec) in enumerate(((o.x, e.x), (o.y, e.y), (o.z, e.z))):
        mn[i] = min(mn[i], oc - ec)
        mx[i] = max(mx[i], oc + ec)
    for c in smcs:
        try:
            if not c.get_editor_property("cast_shadow_as_two_sided"):
                c.set_editor_property("cast_shadow_as_two_sided", True)
                n2 += 1
        except Exception:
            pass

for a in A:
    if lab(a) == "JK3D_ROOF":
        EAS.destroy_actor(a)

cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
pad, thick = 50.0, 30.0
sx, sy = (mx[0] - mn[0]) + 2 * pad, (mx[1] - mn[1]) + 2 * pad
cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
cz = mx[2] + thick / 2 + 1.0
roof = EAS.spawn_actor_from_object(cube, unreal.Vector(cx, cy, cz), unreal.Rotator(0, 0, 0))
roof.set_actor_label("JK3D_Roof")
roof.set_actor_scale3d(unreal.Vector(sx / 100.0, sy / 100.0, thick / 100.0))
c = roof.static_mesh_component
for k, v in (("cast_shadow", True),
             ("cast_hidden_shadow", True),
             ("affect_indirect_lighting_while_hidden", True),
             ("cast_shadow_as_two_sided", True),
             ("can_ever_affect_navigation", False)):
    try:
        c.set_editor_property(k, v)
    except Exception:
        pass
try:
    c.set_collision_profile_name("NoCollision")
except Exception:
    pass
roof.set_actor_hidden_in_game(True)

msg = ("1. Невидимая крыша JK3D_Roof: %.1f x %.1f м, на высоте %.2f м\n"
       "2. Двусторонние тени включены: %d объект(ов)\n\n"
       "Крыша не видна в игре и VR, но не пропускает солнце.\n"
       "Если мешает в редакторе: выделите JK3D_Roof → H (скрыть только в редакторе).\n"
       "Сохраните: Ctrl+Shift+S" % (sx / 100, sy / 100, (mx[2] + 1) / 100, n2))
unreal.EditorDialog.show_message("JK3DStudio VR — Крыша", msg, unreal.AppMsgType.OK)
