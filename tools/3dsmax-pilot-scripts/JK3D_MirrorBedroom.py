# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — зеркало спальни (Stil_1800x600_frame001) на коробку
#  Лицо зеркала: -Y (в спальню). Сфера JK3D_MirrorCap_… удаляется,
#  ставится Box Reflection Capture от поверхности на 80 см вперёд.
#  Размер считается от базового размера коробки Unreal.
#  В конце печатает реальные размеры ВСЕХ коробок зеркал (строки BOX).
#  Затем: Сборка > Создать захваты отражения.
# =====================================================================
import unreal

NAME, AXIS, S, DEPTH = "Stil_1800x600_frame001", "y", -1.0, 80.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
D = {a.get_actor_label(): a for a in A}


def base_extent(b):
    bc = b.get_components_by_class(unreal.BoxComponent)
    return bc[0].get_editor_property("box_extent") if bc else unreal.Vector(1, 1, 1)


for pre in ("JK3D_MirrorCap_", "JK3D_MirrorBox_"):
    if D.get(pre + NAME):
        EAS.destroy_actor(D[pre + NAME])

mr = D[NAME]
o, e = mr.get_actor_bounds(False)
surf = o.y + S * e.y
cy = surf + S * DEPTH / 2.0
box = EAS.spawn_actor_from_class(unreal.BoxReflectionCapture,
                                 unreal.Vector(o.x, cy, o.z), unreal.Rotator(0, 0, 0))
box.set_actor_label("JK3D_MirrorBox_" + NAME)
bx = base_extent(box)
box.set_actor_scale3d(unreal.Vector((e.x + 20) / bx.x, (DEPTH / 2.0) / bx.y, (e.z + 20) / bx.z))
try:
    box.get_component_by_class(unreal.BoxReflectionCaptureComponent).set_editor_property(
        "box_transition_distance", 2.0)
except Exception:
    pass

lines = []
for b in EAS.get_all_level_actors():
    if b.get_actor_label().startswith("JK3D_MirrorBox_"):
        bxe, sc, l = base_extent(b), b.get_actor_scale3d(), b.get_actor_location()
        lines.append("BOX %s центр [%d %d %d] полуразмер [%d %d %d] см" % (
            b.get_actor_label()[15:], l.x, l.y, l.z, bxe.x * sc.x, bxe.y * sc.y, bxe.z * sc.z))
for s in lines:
    print(s)
unreal.EditorDialog.show_message(
    "JK3DStudio VR — Зеркало спальни",
    "\n".join(lines) + "\n\nТеперь: Сборка → Создать захваты отражения\nСохраните: Ctrl+Shift+S",
    unreal.AppMsgType.OK)
