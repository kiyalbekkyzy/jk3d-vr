# -*- coding: utf-8 -*-
"""Мост Unreal <-> JK3D Ask Service (работает в редакторе и в VR Preview / PIE).

Кнопка A/X (или Q) в пешке вызывает:
    import jk3d_ask; jk3d_ask.start()   — при нажатии
    import jk3d_ask; jk3d_ask.stop()    — при отпускании
Ответ сервиса показывается субтитрами над гидом (EnqueueIncoming).
"""
import json, os, subprocess, threading, time, urllib.request
import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SERVICE_DIR = os.path.join(PROJECT, "Tools", "jk3d_ask")
URL = "http://127.0.0.1:8765"
GUIDE_CLASS = "/Game/JK3D/Guide/BP_JK3D_Guide.BP_JK3D_Guide_C"
SCENE_CLASS = "/Game/JK3D/Blueprints/BP_JK3D_Scene.BP_JK3D_Scene_C"

LISTENING = {"ru": "Слушаю вас…", "en": "I'm listening…"}
THINKING = {"ru": "Секунду, подумаю…", "en": "One moment…"}

_s = {"last_seq": None, "tick": None, "next_poll": 0.0, "pending": [], "busy": False}


def _http(path, body=None, timeout=1.5):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(URL + path, data=data, method="POST" if body is not None else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def service_alive():
    try:
        _http("/state", timeout=0.5)
        return True
    except Exception:
        return False


def ensure_service():
    """Запускает сервис, если он ещё не запущен (окно не показывается)."""
    if service_alive():
        return True
    py = os.path.join(SERVICE_DIR, "venv", "Scripts", "pythonw.exe")
    if not os.path.exists(py):
        py = os.path.join(SERVICE_DIR, "venv", "Scripts", "python.exe")
    subprocess.Popen([py, os.path.join(SERVICE_DIR, "ask_service.py")], cwd=SERVICE_DIR,
                     creationflags=0x08000000)
    return False


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


def _guide(w):
    return unreal.GameplayStatics.get_actor_of_class(w, unreal.load_class(None, GUIDE_CLASS))


def _room_and_lang(w):
    room = ""
    try:
        sc = unreal.GameplayStatics.get_actor_of_class(w, unreal.load_class(None, SCENE_CLASS))
        cr = sc.get_editor_property("CurrentRoom") if sc else None
        if cr:
            room = str(cr.get_editor_property("RoomId"))
    except Exception:
        pass
    lang = "en"
    try:
        g = _guide(w)
        txt = str(g.get_editor_property("GreetingText"))
        if any("а" <= ch <= "я" or "А" <= ch <= "Я" for ch in txt):
            lang = "ru"
    except Exception:
        pass
    return room, lang


def _say(lines):
    """Показать строки субтитрами над гидом (в игровом потоке)."""
    w = _world()
    if not w:
        return
    g = _guide(w)
    if not g:
        return
    try:
        # ответ на вопрос показываем сразу, не дожидаясь очереди фраз
        g.set_editor_property("LineQueue", "")
        g.set_editor_property("Speaking", False)
        g.set_editor_property("Incoming", "|".join(lines))
        g.call_method("EnqueueIncoming")
    except Exception as e:
        unreal.log_warning("jk3d_ask: cannot show text: %s" % e)


def _bg(fn, *a):
    threading.Thread(target=fn, args=a, daemon=True).start()


def start():
    w = _world()
    if not w:
        return
    if not ensure_service():
        _s["pending"].append(["Гид готовится, попробуйте через несколько секунд."])
        return
    room, lang = _room_and_lang(w)
    _s["lang"] = lang

    def go():
        try:
            r = _http("/start", {"room": room, "lang": lang})
            if r.get("ok"):
                _s["pending"].append([LISTENING[lang]])
        except Exception as e:
            unreal.log_warning("jk3d_ask start: %s" % e)
    _bg(go)
    _install_tick()


def stop():
    def go():
        try:
            _http("/stop", {})
        except Exception as e:
            unreal.log_warning("jk3d_ask stop: %s" % e)
    _bg(go)


def ask_text(text, room="", lang="en"):
    """Для проверки без микрофона: jk3d_ask.ask_text('What light is best here?')"""
    ensure_service()
    _install_tick()
    _bg(lambda: _http("/ask", {"text": text, "room": room, "lang": lang}))


def _poll():
    try:
        st = _http("/state", timeout=0.5)
    except Exception:
        return
    seq = st.get("seq")
    if _s["last_seq"] is None:
        _s["last_seq"] = seq
        return
    if seq != _s["last_seq"]:
        _s["last_seq"] = seq
        lines = st.get("lines") or [st.get("answer", "")]
        _s["pending"].append(lines)


ASK_KEYS = ["PICO_Right_A_Click", "PICO_Left_X_Click", "OculusTouch_Right_A_Click",
            "OculusTouch_Left_X_Click", "Q"]
_keys = []


def _key_objs():
    if not _keys:
        for n in ASK_KEYS:
            k = unreal.Key()
            k.set_editor_property("key_name", n)
            _keys.append(k)
    return _keys


def _check_button():
    w = _world()
    if not w:
        _s["held"] = False
        _s["service_checked"] = False
        return
    if not _s.get("service_checked"):
        _s["service_checked"] = True
        _bg(ensure_service)          # прогреваем сервис в начале показа
        # _bg(audio_to_headset)      # отключено: звук в шлем передаёт PICO Connect (режим «оба»)
    pc = unreal.GameplayStatics.get_player_controller(w, 0)
    if not pc:
        return
    down = False
    try:
        pawn = unreal.GameplayStatics.get_player_pawn(w, 0)
        if pawn and pawn.get_editor_property("AskHeld"):
            down = True
    except Exception:
        pass
    for k in ([] if down else _key_objs()):
        try:
            if pc.is_input_key_down(k):
                down = True
                break
        except Exception:
            pass
    if down and not _s.get("held"):
        _s["held"] = True
        start()
    elif not down and _s.get("held"):
        _s["held"] = False
        stop()


def _tick(dt):
    try:
        _check_button()
    except Exception:
        pass
    now = time.time()
    while _s["pending"]:
        _say(_s["pending"].pop(0))
    if now >= _s["next_poll"] and not _s["busy"]:
        _s["next_poll"] = now + 0.3
        _s["busy"] = True

        def p():
            try:
                _poll()
            finally:
                _s["busy"] = False
        _bg(p)


def _install_tick():
    if _s["tick"] is None:
        _s["tick"] = unreal.register_slate_post_tick_callback(_tick)


def install():
    """Вызывается из init_unreal.py при запуске редактора."""
    _install_tick()


def uninstall():
    if _s["tick"] is not None:
        unreal.unregister_slate_post_tick_callback(_s["tick"])
        _s["tick"] = None


def audio_to_headset():
    """Делает динамики шлема PICO устройством звука Windows по умолчанию (если шлем подключён)."""
    ps = os.path.join(SERVICE_DIR, "set_audio_pico.ps1")
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps],
                       creationflags=0x08000000, timeout=30)
    except Exception as e:
        unreal.log_warning("jk3d_ask audio: %s" % e)
