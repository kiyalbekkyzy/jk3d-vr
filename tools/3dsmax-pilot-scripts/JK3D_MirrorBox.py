# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Зеркала v3: коробка вместо сферы»
#  Берёт сторону лица каждого зеркала из существующих JK3D_MirrorCap_…
#  (они уже стоят с правильной стороны) и заменяет их на
#  Box Reflection Capture:
#    • точка съёмки — DIST см перед зеркалом (меньше «зума»)
#    • зона действия — от поверхности зеркала только ВПЕРЁД,
#      за стену не заходит -> зеркала не мешают друг другу
#  Затем: Сборка > Создать захваты отражения.
# =====================================================================
import unreal, math

DIST = 150.0          # расстояние точки съёмки от зеркала, см

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
D = {a.get_actor_label(): a for a in A}
rep = []

for a in A:
    if a.get_actor_label().startswith("JK3D_MirrorBox_"):
        EAS.destroy_actor(a)

for cap in [a for a in A if a.get_actor_label().startswith("JK3D_MirrorCap_")]:
    name = cap.get_actor_label()[len("JK3D_MirrorCap_"):]
    mr = D.get(name)
    if not mr:
        continue
    o, e = mr.get_actor_bounds(False)
    cl = cap.get_actor_location()
    on_x = abs(cl.x - o.x) >= abs(cl.y - o.y)       # нормаль вдоль X или Y
    s = 1.0 if ((cl.x - o.x) if on_x else (cl.y - o.y)) > 0 else -1.0
    thin = e.x if on_x else e.y
    wide = e.y if on_x else e.x
    surf = (o.x + s * thin) if on_x else (o.y + s * thin)  # лицевая поверхность
    half_n = DIST / 2.0 + 1.0                              # половина глубины коробки
    cn = surf + s * (half_n - 1.0)                         # центр коробки по нормали
    loc = unreal.Vector(cn, o.y, o.z) if on_x else unreal.Vector(o.x, cn, o.z)
    box = EAS.spawn_actor_from_class(unreal.BoxReflectionCapture, loc, unreal.Rotator(0, 0, 0))
    box.set_actor_label("JK3D_MirrorBox_" + name)
    hw, hh = wide + 25.0, e.z + 25.0
    box.set_actor_scale3d(unreal.Vector(half_n, hw, hh) if on_x else unreal.Vector(hw, half_n, hh))
    comp = box.get_component_by_class(unreal.BoxReflectionCaptureComponent)
    try:
        comp.set_editor_property("box_transition_distance", 2.0)
    except Exception:
        pass
    # точка съёмки: DIST перед зеркалом (offset относительно центра коробки)
    off = s * (DIST - (half_n - 1.0))
    try:
        comp.set_editor_property("capture_offset",
                                 unreal.Vector(off, 0, 0) if on_x else unreal.Vector(0, off, 0))
    except Exception:
        pass
    EAS.destroy_actor(cap)
    rep.append("   %s: коробка %d см вперёд от зеркала" % (name, round(DIST)))

msg = ("Зеркал переделано: %d\n%s\n\n"
       "Теперь: Сборка → Создать захваты отражения\nСохраните: Ctrl+Shift+S"
       % (len(rep), "\n".join(rep)))
unreal.EditorDialog.show_message("JK3DStudio VR — Зеркала v3", msg, unreal.AppMsgType.OK)
