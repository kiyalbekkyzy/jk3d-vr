# -*- coding: utf-8 -*-
"""Экспорт из 3ds Max в VR: сцена Datasmith + jk3d_project.json, затем сборка в фоне.

Вариант А (exe):    Unreal без окна импортирует сцену, применяет настройки (JK3D Prepare VR),
                    сохраняет уровень и упаковывает отдельную программу .exe для очков.
Вариант Б (player): экспорт копируется в папку JK3D VR Player, программа-плеер открывает его сразу.
"""
import json
import os
import re
import shutil
import subprocess
import time

from pymxs import runtime as rt

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "jk3d_vr_config.json")
DEFAULTS = {
    "engine_root": r"C:\Program Files\Epic Games\UE_5.8",
    "builder_uproject": r"C:\UnrealProjects\JK3D_VR_Builder\VR_Apartment_Test.uproject",
    "player_dir": r"C:\JK3D\VR_Player",
    "player_exe": "JK3D_VR_Player.exe",
}


def config():
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


def safe_name(s):
    s = re.sub(r"[^A-Za-z0-9_]+", "_", s.strip()) or "JK3D_Project"
    return s[:40]


def default_output(d):
    base = rt.maxFilePath or os.path.expanduser("~/Documents")
    return os.path.join(base, "JK3D_VR_Export", safe_name(d.get("project_name", "JK3D_Project")))


def check(d):
    """Ошибки, без исправления которых экспорт не имеет смысла."""
    err = []
    cfg = config()
    if not d.get("rooms"):
        err.append("Нет ни одной комнаты (вкладка «Комнаты»).")
    from . import model
    err += model.passport_problems(d)
    if not any(r.get("walkable", True) for r in d.get("rooms", [])):
        err.append("Ни в одной комнате не стоит галочка «Ходить».")
    if mode in ("exe", "both") and has_cpp_toolchain():
        try:
            tl = subprocess.run(["tasklist"], capture_output=True, timeout=20).stdout.decode("cp866", "ignore")
            if "UnrealEditor.exe" in tl:
                err.append("Закройте окно Unreal Engine (сохранив работу): пока оно открыто, отдельный .exe не "
                           "собирается (Live Coding).")
        except Exception:
            pass
    wv = d.get("window_view", {})
    if wv.get("mode") == "panorama" and not os.path.exists(wv.get("image", "")):
        err.append("Не найден файл панорамы вида из окна: %s" % wv.get("image", ""))
    if not os.path.exists(os.path.join(cfg["engine_root"], "Engine", "Binaries", "Win64", "UnrealEditor-Cmd.exe")):
        err.append("Не найден Unreal Engine: %s (путь меняется в jk3d_vr_config.json)." % cfg["engine_root"])
    mode = d.get("build", {}).get("mode", "both")
    if mode in ("exe", "both") and not os.path.exists(cfg["builder_uproject"]):
        err.append("Не найден проект-сборщик: %s" % cfg["builder_uproject"])
    if mode in ("player", "both") and not os.path.exists(os.path.join(cfg["player_dir"], cfg["player_exe"])):
        if mode == "player":
            err.append("Не установлен JK3D VR Player: %s" % cfg["player_dir"])
    return err


def export_datasmith(folder, name):
    """3ds Max 2025+: функция Datasmith_Export из плагина Epic; 2024: обычный экспортёр."""
    if hasattr(rt, "Datasmith_Export"):
        rt.Datasmith_Export(name, folder.replace("\\", "/") + "/", selected=False)
        return
    rt.exportFile(os.path.join(folder, name + ".udatasmith"), rt.Name("noPrompt"), using=_datasmith_exporter())


def _bitmap_files():
    files = set()
    for cls in ("Bitmaptexture", "CoronaBitmap", "VRayBitmap"):
        c = getattr(rt, cls, None)
        if c is None:
            continue
        for t in rt.getClassInstances(c):
            for prop in ("filename", "fileName", "HDRIMapName"):
                try:
                    f = str(getattr(t, prop))
                    if f and f not in ("undefined", "None"):
                        files.add(f)
                        break
                except Exception:
                    pass
    return files


def missing_textures():
    out = []
    for f in sorted(_bitmap_files()):
        if not os.path.exists(f):
            found = rt.mapPaths.getFullFilePath(os.path.basename(f))
            if not found:
                out.append(f)
    return out


def export_materials(d, out, log):
    """Материалы и текстуры отдельной папкой: Materials/Textures/* + materials.json (что где используется).
    В Unreal их можно перезагрузить разом и быстро поправить материалы, которые Datasmith перенёс неточно."""
    tex_dir = os.path.join(out, "Materials", "Textures")
    os.makedirs(tex_dir, exist_ok=True)
    copied = 0
    for f in sorted(_bitmap_files()):
        src = f if os.path.exists(f) else str(rt.mapPaths.getFullFilePath(os.path.basename(f)) or "")
        if src and os.path.exists(src):
            try:
                shutil.copy2(src, os.path.join(tex_dir, os.path.basename(src)))
                copied += 1
            except Exception as e:
                log("    [!] не скопирована текстура %s: %s" % (src, e))
    mats = []
    for n in rt.objects:
        m = getattr(n, "material", None)
        if m is None:
            continue
        subs = list(m.materialList) if str(rt.classOf(m)) == "Multimaterial" else [m]
        for sm in subs:
            if sm is not None:
                mats.append({"object": n.name, "material": str(sm.name), "class": str(rt.classOf(sm))})
    with open(os.path.join(out, "Materials", "materials.json"), "w", encoding="utf-8") as f:
        json.dump(mats, f, ensure_ascii=False, indent=1)
    return copied


def _datasmith_exporter():
    for c in rt.exporterPlugin.classes:
        if "datasmith" in str(c).lower():
            return c
    raise RuntimeError("В 3ds Max не установлен экспортёр Unreal Datasmith (Datasmith Exporter for 3ds Max).")


def start(d, settings_path, log):
    cfg = config()
    name = safe_name(d.get("project_name", "JK3D_Project"))
    out = d.get("build", {}).get("output_dir") or default_output(d)
    mode = d.get("build", {}).get("mode", "both")
    scene_dir = os.path.join(out, "scene")
    os.makedirs(scene_dir, exist_ok=True)

    log("1/4 Экспорт сцены в Datasmith…")
    t0 = time.time()
    ds = os.path.join(scene_dir, name + ".udatasmith")
    export_datasmith(scene_dir, name)
    if not os.path.exists(ds):
        raise RuntimeError("Экспорт Datasmith не удался: " + ds)
    log("    готово за %.0f с: %s" % (time.time() - t0, ds))
    if d.get("build", {}).get("materials_folder", True):
        n = export_materials(d, out, log)
        log("    материалы и текстуры: %d файлов → %s" % (n, os.path.join(out, "Materials")))

    log("2/4 Настройки проекта…")
    shutil.copyfile(settings_path, os.path.join(out, "jk3d_project.json"))
    wv = d.get("window_view", {})
    if wv.get("mode") == "panorama" and os.path.exists(wv.get("image", "")):
        shutil.copy2(wv["image"], os.path.join(out, "window_view" + os.path.splitext(wv["image"])[1].lower()))
    request = {"name": name, "export_dir": out, "datasmith": ds, "settings": os.path.join(out, "jk3d_project.json"),
               "mode": mode, "player_dir": cfg["player_dir"], "created": time.strftime("%Y-%m-%d %H:%M")}
    req_path = os.path.join(out, "build_request.json")
    with open(req_path, "w", encoding="utf-8") as f:
        json.dump(request, f, ensure_ascii=False, indent=2)

    log("3/4 Запуск сборки в фоне (Unreal без окна)…")
    bat = _write_bat(cfg, request, req_path)
    logf = os.path.join(out, "build_log.txt")
    open(logf, "w", encoding="utf-8").close()
    proc = subprocess.Popen(["cmd", "/c", bat], cwd=out, creationflags=0x08000000)
    return {"proc": proc, "log": logf, "pos": 0, "out": out, "mode": mode, "name": name}


def has_cpp_toolchain():
    """Отдельный .exe с OpenXR требует компилятор C++ (Visual Studio Build Tools, компонент MSVC)."""
    vw = r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
    if not os.path.exists(vw):
        return False
    try:
        out = subprocess.run([vw, "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                              "-property", "installationPath"], capture_output=True, timeout=20).stdout
        return bool(out.strip())
    except Exception:
        return False


def _write_bat(cfg, req, req_path):
    eng = cfg["engine_root"]
    ue = os.path.join(eng, "Engine", "Binaries", "Win64", "UnrealEditor-Cmd.exe")
    uat = os.path.join(eng, "Engine", "Build", "BatchFiles", "RunUAT.bat")
    upj = cfg["builder_uproject"]
    out = req["export_dir"]
    log = os.path.join(out, "build_log.txt")
    pyscript = os.path.join(os.path.dirname(upj), "Plugins", "JK3DPrepareVR", "Content", "Python", "jk3d_build.py")
    app = os.path.join(out, "VR_App")
    lines = [
        "@echo off",
        "chcp 65001 >nul",
        'set "JK3D_BUILD_REQUEST=%s"' % req_path,
        'echo [Unreal] Импорт сцены и подготовка к VR (JK3D Prepare VR)… >> "%s"' % log,
        '"%s" "%s" -ExecutePythonScript="%s" -unattended -nosplash -nopause -stdout >> "%s\\unreal_import_log.txt" 2>&1'
        % (ue, upj, pyscript, out),
        'if not exist "%s\\prepare_result.json" (echo JK3D_BUILD_DONE ERROR import >> "%s" & exit /b 1)' % (out, log),
        'echo [Unreal] Сцена готова, отчёт: %s\\PrepareVR_report.md >> "%s"' % (out, log),
    ]
    ue_game = os.path.join(eng, "Engine", "Binaries", "Win64", "UnrealEditor.exe")
    lines += [
        # запуск без упаковки: работает сразу на этом компьютере (Unreal установлен)
        'for /f "usebackq delims=" %%%%m in (`type "%s\\prepare_map.txt"`) do set "JK3D_MAP=%%%%m"' % out,
        '(echo @echo off& echo start "" "%s" "%s" %%JK3D_MAP%% -game -vr -nosplash) > "%s\\Запустить VR (на этом компьютере).bat"'
        % (ue_game, upj, out),
        'echo [Unreal] Готов запуск: «Запустить VR (на этом компьютере).bat» >> "%s"' % log,
    ]
    if req["mode"] in ("exe", "both") and not has_cpp_toolchain():
        lines.append('echo [Сборка .exe] Пропущено: нет компилятора C++ (Visual Studio Build Tools). Для отдельной '
                     'программы установите Build Tools с «Desktop development with C++». >> "%s"' % log)
    if req["mode"] in ("exe", "both") and has_cpp_toolchain():
        lines += [
            'echo [Сборка .exe] Упаковка программы для очков (10–30 минут)… >> "%s"' % log,
            'for /f "usebackq delims=" %%%%m in (`type "%s\\prepare_map.txt"`) do set "JK3D_MAP=%%%%m"' % out,
            'call "%s" BuildCookRun -project="%s" -noP4 -platform=Win64 -clientconfig=Development -cook -map=%%JK3D_MAP%% '
            '-build -stage -pak -archive -archivedirectory="%s" -nocompileeditor -utf8output >> "%s\\package_log.txt" 2>&1'
            % (uat, upj, app, out),
            'if exist "%s\\Windows\\*.exe" (echo [Сборка .exe] Готово: %s\\Windows >> "%s") else (echo [Сборка .exe] ОШИБКА, см. package_log.txt >> "%s")'
            % (app, app, log, log),
            '(echo @echo off& echo start "" "%%%%~dp0VR_App\\Windows\\VR_Apartment_Test.exe" -vr) > "%s\\Запустить VR.bat"' % out,
        ]
    if req["mode"] in ("player", "both"):
        lines += [
            'echo [VR Player] Копирование проекта в плеер… >> "%s"' % log,
            'robocopy "%s" "%s\\Projects\\%s" /E /XD VR_App /XF *_log.txt >nul' % (out, cfg["player_dir"], req["name"]),
            '(echo @echo off& echo start "" "%s\\%s" -jk3dproject="%s" -vr) > "%s\\Открыть в JK3D VR Player.bat"'
            % (cfg["player_dir"], cfg["player_exe"], req["name"], out),
            'echo [VR Player] Готово >> "%s"' % log,
        ]
    lines.append('echo JK3D_BUILD_DONE OK >> "%s"' % log)
    bat = os.path.join(out, "jk3d_build.bat")
    with open(bat, "w", encoding="utf-8") as f:
        f.write("\r\n".join(lines) + "\r\n")
    return bat


def read_new(job):
    try:
        with open(job["log"], encoding="utf-8", errors="ignore") as f:
            f.seek(job["pos"])
            txt = f.read()
            job["pos"] = f.tell()
        return [l for l in txt.splitlines() if l.strip()]
    except Exception:
        return []


def finished(job):
    return job["proc"].poll() is not None


def result(job):
    out = job["out"]
    with open(job["log"], encoding="utf-8", errors="ignore") as f:
        txt = f.read()
    if "JK3D_BUILD_DONE OK" not in txt:
        return "Сборка завершилась с ошибкой. Подробности: %s" % job["log"]
    msg = ["Готово! Папка: " + out, "", "• «Запустить VR (на этом компьютере).bat» — показ сразу, без упаковки"]
    if job["mode"] in ("exe", "both") and os.path.exists(os.path.join(out, "Запустить VR.bat")):
        msg.append("• «Запустить VR.bat» — отдельная программа для очков (можно переносить на другой ПК)")
    elif job["mode"] in ("exe", "both"):
        msg.append("• Отдельный .exe не собран: на компьютере нет Visual Studio Build Tools (C++)")
    if job["mode"] in ("player", "both"):
        msg.append("• «Открыть в JK3D VR Player.bat» — быстрый плеер")
    msg += ["", "Перед запуском подключите шлем (PICO Connect / SteamVR)."]
    return "\n".join(msg)
