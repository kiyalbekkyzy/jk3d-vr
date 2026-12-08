# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Рассеянный свет спотов» (v0.1)
#  Под каждым Spot Light LIGHT_… ставит слабый круговой свет FILL_…
#  (как реальный светильник, который светит немного и вбок):
#  верх стен и потолок вокруг спота освещаются ровно, без тёмной полосы.
#  FILL_ получают метку JK3D_Light -> пульт L и F5–F7 управляет и ими.
#  Повторный запуск безопасен (FILL_ пересоздаются). Отмена: Ctrl+Z.
# =====================================================================
import unreal

FILL_LM  = 150.0     # яркость рассеянного света (спот ~900 лм)
DROP_CM  = 8.0       # на сколько ниже спота
ATT_CM   = 350.0
TEMP_K   = 4000.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
n = 0
with unreal.ScopedEditorTransaction("JK3D: рассеянный свет"):
    for a in list(EAS.get_all_level_actors()):
        if a.get_actor_label().startswith("FILL_"):
            EAS.destroy_actor(a)
    for s in list(EAS.get_all_level_actors()):
        if not isinstance(s, unreal.SpotLight) or not s.get_actor_label().upper().startswith("LIGHT_"):
            continue
        p = s.get_actor_location()
        f = EAS.spawn_actor_from_class(unreal.PointLight, unreal.Vector(p.x, p.y, p.z - DROP_CM),
                                       unreal.Rotator(0, 0, 0))
        c = f.point_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        c.set_intensity(FILL_LM)
        c.set_editor_property("use_temperature", True)
        c.set_temperature(TEMP_K)
        c.set_editor_property("attenuation_radius", ATT_CM)
        c.set_editor_property("source_radius", 5.0)
        c.set_cast_shadows(False)
        f.set_actor_label("FILL_" + s.get_actor_label())
        f.tags = [t for t in s.tags if str(t) != "JK3D_Glow"]
        f.attach_to_actor(s, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, False)
        n += 1

msg = ("Рассеянный свет добавлен: %d\n%d лм на каждый спот, %d K\n\n"
       "Ярче/слабее: поменяйте FILL_LM в начале файла и запустите снова\n"
       "(скрипт сам пересоздаёт FILL_)\nСохраните: Ctrl+Shift+S" % (n, FILL_LM, TEMP_K))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Рассеянный свет", msg, unreal.AppMsgType.OK)
