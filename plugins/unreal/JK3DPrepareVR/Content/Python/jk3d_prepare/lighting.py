# -*- coding: utf-8 -*-
"""Шаг 2. Свет: раскладка светильников по комнатам и сценариям, система комнат и выключателей.
Использует готовый скрипт проекта jk3d_lighting.py (правила имён, сценарии _S1/_S12/_S123)."""
import importlib

import unreal

from . import common as C

# имена функций, под которыми основной проход может быть в jk3d_lighting
ENTRY_POINTS = ("scan", "prepare_all", "setup_all", "run_all", "auto_setup", "analyze_and_setup", "run")


def _protect_appliances(st):
    """Техника APPL_ никогда не должна скрываться вместе со светом."""
    n = 0
    for a in C.actors():
        if C.RX_APPL.match(C.label(a)):
            keep = [t for t in C.tags(a) if not t.startswith("JK3D_")] + ["JK3D_Appliance"]
            a.tags = [unreal.Name(t) for t in keep]
            a.set_actor_hidden_in_game(False)
            n += 1
    if n:
        C.Report.ok(st, "Техника APPL_ защищена от скрытия вместе со светом: %d" % n)


def run(rep):
    st = rep.step("Свет и сценарии")
    try:
        lt = importlib.import_module("jk3d_lighting")
        importlib.reload(lt)
    except Exception as e:
        C.Report.fail(st, "Не найден скрипт jk3d_lighting.py (%s). Свет не настроен." % e)
        return st
    fn = None
    for name in ENTRY_POINTS:
        if callable(getattr(lt, name, None)):
            fn = getattr(lt, name)
            break
    if fn is None:
        C.Report.fail(st, "В jk3d_lighting.py нет функции полного прохода (%s)." % ", ".join(ENTRY_POINTS))
        return st
    try:
        try:
            res = fn(quiet=True)          # jk3d_lighting.scan(quiet=True) — без окон
        except TypeError:
            res = fn()
        C.Report.ok(st, "Скрипт освещения выполнен: %s" % (res if res is not None else fn.__name__))
    except Exception as e:
        C.Report.fail(st, "Ошибка скрипта освещения: %s" % e)
        return st
    _protect_appliances(st)
    if rep.data.get("settings"):
        from . import settings as S
        S.apply_lights(rep, st)

    rooms_cls = C.find_by_class("BP_JK3D_LightRoom_C")
    have = {str(r.get_editor_property("RoomId")) for r in rooms_cls}
    want = set((rep.data.get("rooms") or {}).keys())
    C.Report.ok(st, "Систем света по комнатам: %d (%s)" % (len(rooms_cls), ", ".join(sorted(have))))
    for rid in sorted(want - have):
        C.Report.warn(st, "Для комнаты %s не создана система света." % rid)
    # при запуске показа свет в комнатах выключен — клиент включает его сам в меню
    for r in rooms_cls:
        try:
            r.set_editor_property("Mask", 0)
        except Exception:
            pass
    C.Report.ok(st, "При старте показа свет выключен; включение по комнатам и «Всё вкл/выкл» — в VR-меню")
    return st
