# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Свет: солнце и экспозиция» (v0.1)
#  Требуется плагин Sun Position Calculator (Правка > Плагины).
#  1) Ставит SunSky с координатами Бишкека (42.87 N, 74.59 E, UTC+6),
#     дата и время по умолчанию: 15 июня, 12:00 — меняются в «Сведениях» SunSky
#  2) Убирает старые DirectionalLight / SkyAtmosphere / SkyLight
#     (они уже есть внутри SunSky)
#  3) PostProcessVolume на весь уровень: экспозиция ЗАФИКСИРОВАНА (EV100 = 8),
#     чтобы не было пересвета и «прыгания» яркости в VR.
#     Ярче/темнее: выделите JK3D_PostProcess > Exposure > Min/Max EV100
#     (меньше число = ярче, больше = темнее; ставьте Min = Max).
#  Повторный запуск безопасен.
# =====================================================================
import unreal

EV100 = 8.0
LAT, LON, TZ = 42.87, 74.59, 6.0
MONTH, DAY, HOUR = 6, 15, 12.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
A = EAS.get_all_level_actors()
rep = []

def setp(o, names, v):
    for n in names:
        try:
            o.set_editor_property(n, v)
            return True
        except Exception:
            pass
    return False

# ---------------------------------------------------------------- 1. SunSky
sun_cls = None
for p in ("/SunPosition/SunSky", "/SunPosition/SunSky.SunSky"):
    try:
        sun_cls = unreal.EditorAssetLibrary.load_blueprint_class(p)
    except Exception:
        sun_cls = None
    if sun_cls:
        break

if not sun_cls:
    rep.append("[!] SunSky не найден. Включите плагин Sun Position Calculator и перезапустите Unreal.")
else:
    sky = next((a for a in A if a.get_class() == sun_cls), None)
    if not sky:
        sky = EAS.spawn_actor_from_class(sun_cls, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
        sky.set_actor_label("JK3D_SunSky")
    ok = all([
        setp(sky, ("Latitude", "latitude"), LAT),
        setp(sky, ("Longitude", "longitude"), LON),
        setp(sky, ("TimeZone", "time_zone"), TZ),
        setp(sky, ("Month", "month"), MONTH),
        setp(sky, ("Day", "day"), DAY),
        setp(sky, ("SolarTime", "solar_time"), HOUR),
    ])
    rep.append("1. SunSky: Бишкек 42.87N 74.59E, UTC+6, %02d.%02d %02d:00%s"
               % (DAY, MONTH, int(HOUR), "" if ok else "  [!] часть параметров задайте в «Сведениях»"))

    # 2. старые солнце/небо — убрать (у SunSky свои)
    removed = 0
    for a in A:
        if a == sky:
            continue
        if isinstance(a, (unreal.DirectionalLight, unreal.SkyAtmosphere, unreal.SkyLight)):
            if a.get_attach_parent_actor() is None:
                EAS.destroy_actor(a)
                removed += 1
    rep.append("2. Старые солнце/небо удалены: %d" % removed)

# ---------------------------------------------------------------- 3. экспозиция
ppv = next((a for a in A if isinstance(a, unreal.PostProcessVolume)
            and a.get_actor_label() == "JK3D_PostProcess"), None)
if not ppv:
    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 150), unreal.Rotator(0, 0, 0))
    ppv.set_actor_label("JK3D_PostProcess")
ppv.set_editor_property("unbound", True)
s = ppv.get_editor_property("settings")
for k, v in (("override_auto_exposure_min_brightness", True),
             ("auto_exposure_min_brightness", EV100),
             ("override_auto_exposure_max_brightness", True),
             ("auto_exposure_max_brightness", EV100),
             ("override_auto_exposure_bias", True),
             ("auto_exposure_bias", 0.0)):
    try:
        s.set_editor_property(k, v)
    except Exception:
        pass
ppv.set_editor_property("settings", s)
rep.append("3. Экспозиция зафиксирована: EV100 = %.0f (JK3D_PostProcess)" % EV100)

rep += ["",
        "Ярче / темнее: JK3D_PostProcess → поиск «EV100» → Min и Max",
        "  меньше число = ярче, больше = темнее (Min = Max)",
        "Время суток / сезон: JK3D_SunSky → Solar Time / Month / Day",
        "Сохраните: Ctrl+Shift+S"]
unreal.EditorDialog.show_message("JK3DStudio VR — Свет", "\n".join(rep), unreal.AppMsgType.OK)
