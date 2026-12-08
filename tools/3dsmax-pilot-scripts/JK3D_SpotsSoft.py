# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Мягкие споты» (v0.1)
#  Каждый Spot Light LIGHT_… заменяется на Rect Light того же места:
#   • светит вниз на всю полусферу, без жёсткого края конуса
#     (нет тёмной полосы под потолком, потолок не засвечивается)
#   • больше отражённого света (INDIRECT) — мягче тени в углах
#   • имя, метки и светящаяся линза переходят к новому источнику
#  Отмена: Ctrl+Z.
# =====================================================================
import unreal

LUMENS   = 900.0
SIZE_CM  = 8.0      # размер светящейся панели спота
BARN_DEG = 88.0     # 90 = вся полусфера
INDIRECT = 1.6      # 1 = обычный отражённый свет
TEMP_K   = 4000.0
ATT_CM   = 450.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def sp(o, k, v):
    try:
        o.set_editor_property(k, v)
        return True
    except Exception:
        return False


n = 0
with unreal.ScopedEditorTransaction("JK3D: мягкие споты"):
    for s in list(EAS.get_all_level_actors()):
        if not isinstance(s, unreal.SpotLight):
            continue
        lb = s.get_actor_label()
        if not lb.upper().startswith("LIGHT_"):
            continue
        loc = s.get_actor_location()
        r = EAS.spawn_actor_from_class(unreal.RectLight, loc, unreal.Rotator(0, -90, 0))
        c = r.rect_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        sp(c, "intensity_units", unreal.LightUnits.LUMENS)
        c.set_intensity(LUMENS)
        sp(c, "source_width", SIZE_CM)
        sp(c, "source_height", SIZE_CM)
        sp(c, "barn_door_angle", BARN_DEG)
        sp(c, "barn_door_length", 0.0)
        sp(c, "use_temperature", True)
        c.set_temperature(TEMP_K)
        sp(c, "attenuation_radius", ATT_CM)
        sp(c, "indirect_lighting_intensity", INDIRECT)
        c.set_cast_shadows(False)
        # линза переходит к новому источнику
        for ch in s.get_attached_actors():
            ch.attach_to_actor(r, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                               unreal.AttachmentRule.KEEP_WORLD, False)
        tags = list(s.tags)
        EAS.destroy_actor(s)
        r.set_actor_label(lb)
        r.tags = tags
        n += 1

msg = ("Споты заменены на мягкие (Rect Light): %d\n"
       "%d лм, панель %d см, полусфера %d°, отражённый свет ×%.1f\n\n"
       "Сохраните: Ctrl+Shift+S" % (n, LUMENS, SIZE_CM, BARN_DEG, INDIRECT))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Мягкие споты", msg, unreal.AppMsgType.OK)
