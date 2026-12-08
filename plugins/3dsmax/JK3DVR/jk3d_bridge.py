# -*- coding: utf-8 -*-
"""JK3D bridge: локальный мост для автоматизации 3ds Max (только этот компьютер).

Каждые 0,5 с проверяет папку C:\\UnrealProjects\\MAX\\_bridge\\in. Каждый файл *.py выполняется
в главном потоке 3ds Max (доступны pymxs.runtime как rt); результат (переменная result или ошибка)
пишется в ..\\out\\<имя>.json. Работает, только пока запущен 3ds Max."""
import json
import os
import traceback

try:
    from PySide6 import QtCore
except ImportError:
    from PySide2 import QtCore
from pymxs import runtime as rt

BRIDGE = r"C:\UnrealProjects\MAX\_bridge"
IN, OUT = os.path.join(BRIDGE, "in"), os.path.join(BRIDGE, "out")
os.makedirs(IN, exist_ok=True)
os.makedirs(OUT, exist_ok=True)


def _tick():
    try:
        files = sorted(f for f in os.listdir(IN) if f.endswith(".py"))
    except Exception:
        return
    for f in files:
        src = os.path.join(IN, f)
        try:
            with open(src, encoding="utf-8") as fh:
                code = fh.read()
            os.remove(src)
        except Exception:
            continue
        env = {"rt": rt, "result": None, "__name__": "jk3d_bridge_job"}
        out = {"ok": True}
        try:
            exec(compile(code, f, "exec"), env)
            out["result"] = env.get("result")
        except Exception:
            out = {"ok": False, "error": traceback.format_exc()}
        try:
            with open(os.path.join(OUT, f[:-3] + ".json"), "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, default=str)
        except Exception:
            pass


if not getattr(rt, "_jk3d_bridge_on", False):
    _timer = QtCore.QTimer()
    _timer.timeout.connect(_tick)
    _timer.start(500)
    import builtins
    builtins._jk3d_bridge_timer = _timer      # держим ссылку, чтобы таймер не удалился
    with open(os.path.join(BRIDGE, "alive.txt"), "w") as fh:
        fh.write("3ds Max bridge on")
