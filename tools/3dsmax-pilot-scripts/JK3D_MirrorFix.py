# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — точечное исправление двух зеркал «спина к спине»
#   Stil_1800x600_frame    (вход,    x=350) -> смотрит в +X (прихожая)
#   Stil_1800x600_frame002 (санузел, x=332) -> смотрит в -X (санузел)
#  Для каждого: сфера JK3D_MirrorCap_… удаляется, ставится коробка
#  Box Reflection Capture от поверхности зеркала на 80 см вперёд.
#  Коробка не заходит за стену -> зеркала не перебивают друг друга.
#  Зеркало спальни (frame001) НЕ трогается.
#  Затем: Сборка > Создать захваты отражения.
# =====================================================================
import unreal

DEPTH = 80.0
TARGETS = {"Stil_1800x600_frame": 1.0, "Stil_1800x600_frame002": -1.0}

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
D = {a.get_actor_label(): a for a in A}
rep = []

for name, s in TARGETS.items():
    for pre in ("JK3D_MirrorCap_", "JK3D_MirrorBox_"):
        old = D.get(pre + name)
        if old:
            EAS.destroy_actor(old)
    mr = D.get(name)
    if not mr:
        rep.append("[!] нет объекта " + name)
        continue
    o, e = mr.get_actor_bounds(False)
    surf = o.x + s * e.x                       # лицевая поверхность зеркала
    cx = surf + s * (DEPTH / 2.0)              # центр коробки — перед зеркалом
    box = EAS.spawn_actor_from_class(unreal.BoxReflectionCapture,
                                     unreal.Vector(cx, o.y, o.z), unreal.Rotator(0, 0, 0))
    box.set_actor_label("JK3D_MirrorBox_" + name)
    box.set_actor_scale3d(unreal.Vector(DEPTH / 2.0, e.y + 20.0, e.z + 20.0))
    try:
        box.get_component_by_class(unreal.BoxReflectionCaptureComponent).set_editor_property(
            "box_transition_distance", 2.0)
    except Exception:
        pass
    rep.append("   %s: коробка %s, от x=%d до x=%d" %
               (name, "+X" if s > 0 else "-X", round(surf), round(surf + s * DEPTH)))

unreal.EditorDialog.show_message(
    "JK3DStudio VR — Два зеркала",
    "\n".join(rep) + "\n\nТеперь: Сборка → Создать захваты отражения\nСохраните: Ctrl+Shift+S",
    unreal.AppMsgType.OK)
