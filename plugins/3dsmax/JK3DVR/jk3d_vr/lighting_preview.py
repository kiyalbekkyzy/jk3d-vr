# -*- coding: utf-8 -*-
"""Предпросмотр освещения прямо в 3ds Max: без нового файла и без экспорта.

«Предпросмотр» временно ставит светильникам комнаты цветовую температуру (К) и яркость (%),
а солнцу — выбранный час. «Вернуть как было» восстанавливает исходные значения.
Corona: CoronaLight (colorMode / blackbodyTemp / intensity), CoronaSun и Sun Positioner."""
from pymxs import runtime as rt

_saved = {}      # ключ (объект или его база) -> {свойство: значение}
_nodes = {}      # ключ -> объект сцены


def _key(n):
    """Копии-инстансы делят один базовый объект: сохраняем и меняем его один раз."""
    try:
        return "b%d" % int(rt.getHandleByAnim(n.baseObject))
    except Exception:
        try:
            return "n%d" % int(rt.getHandleByAnim(n))
        except Exception:
            return str(id(n))


def _get(n, prop):
    try:
        return getattr(n, prop)
    except Exception:
        return None


def _set(n, prop, val):
    try:
        k = _key(n)
        _nodes.setdefault(k, n)
        _saved.setdefault(k, {})
        if prop not in _saved[k]:
            _saved[k][prop] = _get(n, prop)
        setattr(n, prop, val)
        return True
    except Exception:
        return False


def apply_room(lights, kelvin, brightness_pct):
    """lights — имена светильников комнаты. Возвращает, скольким удалось поменять параметры."""
    done = 0
    seen = set()
    for name in lights:
        n = rt.getNodeByName(name)
        if n is None:
            continue
        if _key(n) in seen:            # инстанс уже настроен через другой объект
            done += 1
            continue
        seen.add(_key(n))
        ok = False
        if "Corona" in str(rt.classOf(n)):
            _set(n, "colorMode", 1)                     # 1 = цвет по температуре (Кельвины)
            ok = _set(n, "blackbodyTemp", float(kelvin))
            base = _saved.get(_key(n), {}).get("intensity", _get(n, "intensity"))
            if base is not None:
                _set(n, "intensity", float(base) * brightness_pct / 100.0)
        else:
            base = _saved.get(_key(n), {}).get("multiplier", _get(n, "multiplier"))
            if base is not None:
                ok = _set(n, "multiplier", float(base) * brightness_pct / 100.0)
            try:
                _set(n, "useKelvin", True)
                _set(n, "kelvin", float(kelvin))
            except Exception:
                pass
        done += 1 if ok else 0
    return done


def apply_hour(hour):
    """Солнце на заданный час (Sun Positioner / Daylight). Возвращает True, если солнце найдено."""
    h = int(hour)
    m = int(round((float(hour) - h) * 60))
    for n in rt.objects:
        c = str(rt.classOf(n))
        if c in ("Sun_Positioner", "SunPositioner", "Daylight", "CoronaSun"):
            if _set(n, "hours", h) or _set(n, "hour", h):
                _set(n, "minutes", m)
                return True
            ctrl = _get(n, "controller")
            if ctrl is not None and (_set(ctrl, "hours", h) or _set(ctrl, "hour", h)):
                _set(ctrl, "minutes", m)
                return True
    return False


def restore():
    n_ok = 0
    for k, props in list(_saved.items()):
        n = _nodes.get(k)
        if n is None or rt.isDeleted(n):
            continue
        for prop, val in props.items():
            try:
                setattr(n, prop, val)
                n_ok += 1
            except Exception:
                pass
    _saved.clear()
    _nodes.clear()
    rt.redrawViews()
    return n_ok


def start_interactive():
    """Запустить интерактивный рендер Corona, если он есть (иначе обычный ActiveShade)."""
    try:
        rt.CoronaRenderer.CoronaFp.startInteractive()
        return "Corona Interactive"
    except Exception:
        try:
            rt.actionMan.executeAction(0, "40809")     # ActiveShade
            return "ActiveShade"
        except Exception:
            return ""
