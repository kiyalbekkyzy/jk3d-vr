# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Отражения по комнатам» (v0.1)
#  В каждую комнату (по полу ROOM_<КОМНАТА>_FLOOR) ставит Sphere Reflection
#  Capture на высоте 1,4 м с радиусом по размеру комнаты.
#  Зеркала, хром, стекло начинают отражать интерьер, а не небо.
#  После запуска: Сборка > Создать захваты отражения.
#  Повторный запуск безопасен (старые JK3D_Refl_… пересоздаются).
# =====================================================================
import unreal, math

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()

for a in A:
    if a.get_actor_label().startswith("JK3D_Refl_"):
        EAS.destroy_actor(a)

rows = []
for a in A:
    lb = a.get_actor_label().upper()
    if not (lb.startswith("ROOM_") and "_FLOOR" in lb):
        continue
    room = lb[5:lb.find("_FLOOR")]
    o, e = a.get_actor_bounds(False)
    loc = unreal.Vector(o.x, o.y, o.z + e.z + 140)
    cap = EAS.spawn_actor_from_class(unreal.SphereReflectionCapture, loc, unreal.Rotator(0, 0, 0))
    cap.set_actor_label("JK3D_Refl_" + room)
    radius = math.hypot(e.x, e.y) * 1.15 + 50
    try:
        cap.capture_component.set_editor_property("influence_radius", radius)
    except Exception:
        try:
            comp = cap.get_components_by_class(unreal.SphereReflectionCaptureComponent)[0]
            comp.set_editor_property("influence_radius", radius)
        except Exception:
            pass
    rows.append("   %s : радиус %.1f м" % (room, radius / 100))

msg = ("Захваты отражения поставлены: %d\n%s\n\n"
       "Теперь: Сборка → Создать захваты отражения\n"
       "Сохраните: Ctrl+Shift+S" % (len(rows), "\n".join(rows)))
unreal.EditorDialog.show_message("JK3DStudio VR — Отражения", msg, unreal.AppMsgType.OK)
