# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Вернуть зеркала (рабочий вариант, 80 см)»
#  Берёт сторону лица каждого зеркала из того, что сейчас стоит в уровне
#  (сферы JK3D_MirrorCap_… или коробки JK3D_MirrorBox_…),
#  удаляет их и ставит заново сферу в 80 см с прежним радиусом.
#  Затем: Сборка > Создать захваты отражения.
# =====================================================================
import unreal, math

DIST = 80.0
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
D = {a.get_actor_label(): a for a in A}
rep, side = [], {}

for a in A:
    l = a.get_actor_label()
    for pre in ("JK3D_MirrorCap_", "JK3D_MirrorBox_"):
        if l.startswith(pre):
            name = l[len(pre):]
            mr = D.get(name)
            if mr:
                o = mr.get_actor_bounds(False)[0]
                p = a.get_actor_location()
                if abs(p.x - o.x) >= abs(p.y - o.y):
                    side[name] = unreal.Vector(1 if p.x > o.x else -1, 0, 0)
                else:
                    side[name] = unreal.Vector(0, 1 if p.y > o.y else -1, 0)
            EAS.destroy_actor(a)

for name, f in side.items():
    o, e = D[name].get_actor_bounds(False)
    loc = unreal.Vector(o.x + f.x * DIST, o.y + f.y * DIST, o.z)
    cap = EAS.spawn_actor_from_class(unreal.SphereReflectionCapture, loc, unreal.Rotator(0, 0, 0))
    cap.set_actor_label("JK3D_MirrorCap_" + name)
    cap.capture_component.set_editor_property("influence_radius",
                                              DIST + math.hypot(max(e.x, e.y), e.z) + 15)
    rep.append("   " + name)

unreal.EditorDialog.show_message(
    "JK3DStudio VR — Зеркала возвращены",
    "Восстановлено зеркал: %d\n%s\n\nТеперь: Сборка → Создать захваты отражения\nСохраните: Ctrl+Shift+S"
    % (len(rep), "\n".join(rep)), unreal.AppMsgType.OK)
