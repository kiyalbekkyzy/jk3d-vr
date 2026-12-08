# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Зеркала v2: свой снимок у каждого зеркала»
#  • удаляет Planar Reflection JK3D_Mirror_… (тяжёлые для VR)
#  • для каждого объекта с MI_JK3D_Mirror ищет лицевую сторону:
#    луч из 1,5 м с каждой стороны В зеркало — где первым попали
#    в само зеркало, та сторона лицевая (с тыла луч упрётся в стену)
#  • ставит Sphere Reflection Capture в 80 см перед лицом зеркала
#    с маленьким радиусом -> он главнее комнатных снимков
#  Затем: Сборка > Создать захваты отражения.
# =====================================================================
import unreal, math

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = EAS.get_all_level_actors()
rep = []

for a in A:
    l = a.get_actor_label()
    if l.startswith("JK3D_Mirror_") or l.startswith("JK3D_MirrorCap_"):
        EAS.destroy_actor(a)

try:
    TT = unreal.TraceTypeQuery.ECC_VISIBILITY
except Exception:
    TT = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1


def first_actor(start, end):
    try:
        r = unreal.SystemLibrary.line_trace_single(world, start, end, TT, True, [],
                                                    unreal.DrawDebugTrace.NONE, True)
        hr = r[1] if isinstance(r, tuple) else r
        if hr is None:
            return None
        for v in hr.to_tuple():
            if isinstance(v, unreal.Actor):
                return v
    except Exception:
        pass
    return None


floors = [a.get_actor_bounds(False)[0] for a in EAS.get_all_level_actors()
          if a.get_actor_label().upper().startswith("ROOM_") and "_FLOOR" in a.get_actor_label().upper()]

mirrors = []
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if any(c.get_material(i) and c.get_material(i).get_name() == "MI_JK3D_Mirror"
               for i in range(c.get_num_materials())):
            mirrors.append(a)
            break

for mr in mirrors:
    o, e = mr.get_actor_bounds(False)
    n = unreal.Vector(1, 0, 0) if e.x <= e.y else unreal.Vector(0, 1, 0)
    sides = []
    for s in (1.0, -1.0):
        st = unreal.Vector(o.x + n.x * s * 150, o.y + n.y * s * 150, o.z)
        hit = first_actor(st, o)
        sides.append((s, hit is not None and hit == mr))
    good = [s for s, ok in sides if ok]
    if len(good) == 1:
        s, how = good[0], "луч"
    else:
        fc = min(floors, key=lambda f: (f.x - o.x) ** 2 + (f.y - o.y) ** 2) if floors else o
        s = 1.0 if (fc.x - o.x) * n.x + (fc.y - o.y) * n.y > 0 else -1.0
        how = "центр комнаты"
    face = unreal.Vector(n.x * s, n.y * s, 0)
    loc = unreal.Vector(o.x + face.x * 80, o.y + face.y * 80, o.z)
    cap = EAS.spawn_actor_from_class(unreal.SphereReflectionCapture, loc, unreal.Rotator(0, 0, 0))
    cap.set_actor_label("JK3D_MirrorCap_" + mr.get_actor_label())
    radius = 80 + math.hypot(max(e.x, e.y), e.z) + 15
    try:
        cap.capture_component.set_editor_property("influence_radius", radius)
    except Exception:
        try:
            cap.get_component_by_class(unreal.SphereReflectionCaptureComponent).set_editor_property(
                "influence_radius", radius)
        except Exception:
            pass
    side = ("+X" if face.x > 0.5 else "-X" if face.x < -0.5 else "+Y" if face.y > 0.5 else "-Y")
    rep.append("   %s → лицо %s (%s)" % (mr.get_actor_label(), side, how))

msg = ("Planar Reflection убраны.\nЗеркал: %d\n%s\n\n"
       "Теперь: Сборка → Создать захваты отражения\nСохраните: Ctrl+Shift+S"
       % (len(mirrors), "\n".join(rep)))
unreal.EditorDialog.show_message("JK3DStudio VR — Зеркала v2", msg, unreal.AppMsgType.OK)
