# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Исправление света интерьера» (v0.1)
#  1) Светильники LIGHT_… -> яркость в ЛЮМЕНАХ по типу:
#       спот (маленький источник)      SPOT_LM
#       лента (длинный узкий источник) STRIP_LM_PER_M × длина
#       панель / большой источник      PANEL_LM
#     + радиус действия ATT_CM (свет не «пробивает» стены в соседние комнаты)
#     + источник выдвигается из корпуса спота на OFFSET_CM (один раз)
#  2) Подсветка LED_… : «Emissive Light Source» — лента освещает стены
#  3) Небо: свет неба ослаблен до SKY_INTENSITY (не красит квартиру
#     в голубой днём и фиолетовый вечером)
#  4) Экспозиция: ограниченная авто-экспозиция EV_MIN…EV_MAX,
#     плавная (без «прыжков» в VR)
#  Повторный запуск безопасен. Отмена: Ctrl+Z.
# =====================================================================
import unreal

SPOT_LM        = 500.0    # спот / точечный
STRIP_LM_PER_M = 400.0    # световая лента, на 1 метр
PANEL_LM       = 1500.0   # большая панель / люстра
ATT_CM         = 450.0    # радиус действия света, см
OFFSET_CM      = 3.0      # выдвинуть источник из корпуса
SKY_INTENSITY  = 0.5      # свет неба (1 = как было)
EV_MIN, EV_MAX = 5.0, 10.0
TEMP_K         = 4000.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
cnt = {"spot": 0, "strip": 0, "panel": 0}
moved = 0


def sp(o, k, v):
    try:
        o.set_editor_property(k, v)
        return True
    except Exception:
        return False


with unreal.ScopedEditorTransaction("JK3D: исправить свет"):
    # ---------------------------------------------------------- 1. лампы
    for a in A:
        lb = a.get_actor_label().upper()
        if not lb.startswith("LIGHT_"):
            continue
        comps = a.get_components_by_class(unreal.LightComponent)
        if not comps:
            continue
        for c in comps:
            kind, lm = "spot", SPOT_LM
            if isinstance(c, unreal.RectLightComponent):
                w = float(c.get_editor_property("source_width"))
                h = float(c.get_editor_property("source_height"))
                big, small = max(w, h), min(w, h)
                if big > 60 and small < 12:
                    kind, lm = "strip", STRIP_LM_PER_M * big / 100.0
                elif w * h > 900:
                    kind, lm = "panel", PANEL_LM
            cnt[kind] += 1
            sp(c, "intensity_units", unreal.LightUnits.LUMENS)
            try:
                c.set_intensity(lm)
            except Exception:
                sp(c, "intensity", lm)
            sp(c, "attenuation_radius", ATT_CM)
            sp(c, "use_temperature", True)
            try:
                c.set_temperature(TEMP_K)
            except Exception:
                pass
            sp(c, "affects_world", True)
            c.set_visibility(True)
        # выдвинуть из корпуса (один раз)
        tags = [str(t) for t in a.tags]
        if "JK3D_Moved" not in tags:
            f = comps[0].get_forward_vector()
            a.add_actor_world_offset(unreal.Vector(f.x * OFFSET_CM, f.y * OFFSET_CM, f.z * OFFSET_CM),
                                     False, True)
            a.tags = list(a.tags) + [unreal.Name("JK3D_Moved")]
            moved += 1

    # ---------------------------------------------------------- 2. ленты
    n_led = 0
    for a in A:
        if a.get_actor_label().upper().startswith("LED_"):
            for c in a.get_components_by_class(unreal.PrimitiveComponent):
                if sp(c, "emissive_light_source", True):
                    n_led += 1

    # ---------------------------------------------------------- 3. небо
    n_sky = 0
    for a in A:
        for c in a.get_components_by_class(unreal.SkyLightComponent):
            try:
                c.set_intensity(SKY_INTENSITY)
            except Exception:
                sp(c, "intensity", SKY_INTENSITY)
            n_sky += 1

    # ---------------------------------------------------------- 4. экспозиция
    ev_ok = False
    for a in A:
        if a.get_actor_label() == "JK3D_PostProcess":
            s = a.get_editor_property("settings")
            for k, v in (("override_auto_exposure_method", True),
                         ("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM),
                         ("override_auto_exposure_min_brightness", True),
                         ("auto_exposure_min_brightness", EV_MIN),
                         ("override_auto_exposure_max_brightness", True),
                         ("auto_exposure_max_brightness", EV_MAX),
                         ("override_auto_exposure_speed_up", True),
                         ("auto_exposure_speed_up", 1.0),
                         ("override_auto_exposure_speed_down", True),
                         ("auto_exposure_speed_down", 1.0)):
                sp(s, k, v)
            a.set_editor_property("settings", s)
            ev_ok = True

msg = ("1. Лампы (в люменах, %d K, радиус %d см):\n"
       "     споты %d × %d лм\n     ленты %d (%d лм/м)\n     панели %d × %d лм\n"
       "   выдвинуто из корпусов: %d\n"
       "2. Светящиеся ленты LED_: %d\n"
       "3. Свет неба ослаблен до %.1f: %d\n"
       "4. Экспозиция: авто %g…%g %s\n\n"
       "Сохраните: Ctrl+Shift+S" % (
           TEMP_K, ATT_CM, cnt["spot"], SPOT_LM, cnt["strip"], STRIP_LM_PER_M,
           cnt["panel"], PANEL_LM, moved, n_led, SKY_INTENSITY, n_sky,
           EV_MIN, EV_MAX, "OK" if ev_ok else "[!] JK3D_PostProcess не найден"))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Свет интерьера", msg, unreal.AppMsgType.OK)
