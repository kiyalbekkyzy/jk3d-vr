# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Отражённый свет на потолок» (v0.1)
#  В VR-режиме отражённый свет почти не считается -> вечером потолок
#  чёрный. В каждую комнату (по полу ROOM_<КОМНАТА>_FLOOR) ставится
#  мягкий широкий свет СНИЗУ ВВЕРХ: ровно подсвечивает потолок,
#  как свет, отражённый от пола и стен.
#  BOUNCE_<КОМНАТА>, метки JK3D_Light + Room_  -> пульт L и 4/5/6.
#  Повторный запуск безопасен. Отмена: Ctrl+Z.
# =====================================================================
import unreal

LM_PER_M2 = 70.0     # яркость на 1 м² площади комнаты
HEIGHT_CM = 90.0     # высота источника над полом
TEMP_K    = 3500.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
rows = []
with unreal.ScopedEditorTransaction("JK3D: отражённый свет"):
    for a in list(EAS.get_all_level_actors()):
        if a.get_actor_label().startswith("BOUNCE_"):
            EAS.destroy_actor(a)
    for f in list(EAS.get_all_level_actors()):
        u = f.get_actor_label().upper()
        if not (u.startswith("ROOM_") and "_FLOOR" in u):
            continue
        room = u[5:u.find("_FLOOR")]
        o, e = f.get_actor_bounds(False)
        area = (2 * e.x / 100.0) * (2 * e.y / 100.0)
        s = EAS.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(o.x, o.y, o.z + e.z + HEIGHT_CM),
                                       unreal.Rotator(0, 90, 0))
        c = s.spot_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        c.set_intensity(LM_PER_M2 * area)
        c.set_outer_cone_angle(88.0)
        c.set_inner_cone_angle(0.0)
        c.set_editor_property("source_radius", 40.0)
        c.set_editor_property("use_temperature", True)
        c.set_temperature(TEMP_K)
        c.set_editor_property("attenuation_radius", max(e.x, e.y) * 1.6 + 300)
        c.set_editor_property("specular_scale", 0.0)     # без бликов на глянце
        c.set_cast_shadows(False)
        s.set_actor_label("BOUNCE_" + room)
        s.tags = [unreal.Name("JK3D_Light"), unreal.Name("Room_" + room)]
        rows.append("   %s: %.0f м², %.0f лм" % (room, area, LM_PER_M2 * area))

msg = ("Отражённый свет добавлен: %d комнат\n%s\n\n"
       "Потолок светлее/темнее: LM_PER_M2 в начале файла (70 -> 100 / 40)\n"
       "Сохраните: Ctrl+Shift+S" % (len(rows), "\n".join(rows)))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Отражённый свет", msg, unreal.AppMsgType.OK)
