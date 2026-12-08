# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Подготовка света к пульту дизайнера» (v0.1)
#  Всем светильникам LIGHT_… :
#    • включает «Use Temperature» (цветовая температура в Кельвинах)
#    • ставит 4000 K (нейтральный) по умолчанию
#    • ставит метку JK3D_Light (для пульта)
#  Повторный запуск безопасен.
# =====================================================================
import unreal

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
n_act, n_comp = 0, 0
for a in EAS.get_all_level_actors():
    if not a.get_actor_label().upper().startswith("LIGHT_"):
        continue
    comps = a.get_components_by_class(unreal.LightComponent)
    if not comps:
        continue
    n_act += 1
    tags = list(a.tags)
    if unreal.Name("JK3D_Light") not in tags:
        tags.append(unreal.Name("JK3D_Light"))
        a.tags = tags
    for c in comps:
        try:
            c.set_editor_property("use_temperature", True)
        except Exception:
            pass
        try:
            c.set_temperature(4000.0)
        except Exception:
            try:
                c.set_editor_property("temperature", 4000.0)
            except Exception:
                pass
        n_comp += 1

msg = ("Светильников подготовлено: %d (источников: %d)\n"
       "Use Temperature = вкл, 4000 K, метка JK3D_Light\n\n"
       "Сохраните: Ctrl+Shift+S" % (n_act, n_comp))
unreal.EditorDialog.show_message("JK3DStudio VR — Свет для пульта", msg, unreal.AppMsgType.OK)
