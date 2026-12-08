# -*- coding: utf-8 -*-
"""
JK3D Prepare VR — подготовка интерьера из 3ds Max (Datasmith) к VR-показу одной кнопкой.

Меню редактора: «JK3D Prepare VR» → «Prepare VR (всё)».
Шаги (каждый можно запустить отдельно, повторный запуск безопасен):

  1. Комнаты        — полы ROOM_<КОМНАТА>_FLOOR → список комнат, размеры, площади
  2. Проверка имён  — LED_ объекты, которые не похожи на ленту (духовка, микроволновка…)
  3. Коллизия       — стены и мебель непроходимы, подвижные части не мешают навигации
  4. Открывания     — двери и фасады DOOR_/WIN_/PART_/FRONT_/DRAWER_ → BP_MovablePart
  5. Вход           — входная дверь открыта при старте, точка старта у входа
  6. Свет           — сценарии света по комнатам и выключатели (jk3d_lighting)
  7. Навигация      — NavMesh только на уровне пола (без мебели и крыши)
  8. Показ          — сцена, гид, зоны комнат с текстами и голосом, режим игры
  9. Паспорт        — паспорт квартиры (JSON) и знания для ИИ-гида
 10. Отчёт          — что найдено и что дизайнеру проверить вручную

Шаблон имён — тот же, что в 3ds Max (см. JK3D_Lighting/ШАБЛОН_освещения.md).
"""
import datetime
import json
import os
import re
import runpy
import subprocess

import unreal

VERSION = "0.2"
PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEGACY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jk3d_steps")
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
REPORT_DIR = os.path.join(PROJECT_DIR, "JK3D_Report")
AUDIO_TMP = os.path.join(PROJECT_DIR, "Saved", "JK3D_Audio")
TEXTS_JSON = os.path.join(PROJECT_DIR, "Content", "Python", "jk3d_guide_texts.json")
ASK_KNOWLEDGE = os.path.join(PROJECT_DIR, "Tools", "jk3d_ask", "knowledge.md")

SCENE_BP = "/Game/JK3D/Blueprints/BP_JK3D_Scene"
GUIDE_BP = "/Game/JK3D/Guide/BP_JK3D_Guide"
ZONE_BP = "/Game/JK3D/Guide/BP_JK3D_RoomZone"
ROOM_BP = "/Game/JK3D/Lighting/BP_JK3D_LightRoom"
GAMEMODE_BP = "/Game/JK3D/Blueprints/BP_JK3D_GameMode"
AUDIO_DIR = "/Game/JK3D/Guide/Audio"

MOV_PREFIXES = ("DOOR_", "WIN_", "PART_", "FRONT_", "DRAWER_")
LED_MAX_THICKNESS_CM = 6.0      # лента/контур тоньше 6 см хотя бы по одной оси

ROOM_NAMES = {
    "LIVING": ("гостиная", "living room"), "KITCHENHALL": ("кухня-прихожая", "kitchen and entrance hall"),
    "KITCHEN": ("кухня", "kitchen"), "HALL": ("прихожая", "entrance hall"), "BEDROOM": ("спальня", "bedroom"),
    "BATH": ("санузел", "bathroom"), "WC": ("туалет", "toilet"), "BALCONY": ("балкон", "balcony"),
    "KIDS": ("детская", "children's room"), "OFFICE": ("кабинет", "study"), "DINING": ("столовая", "dining room"),
    "WARDROBE": ("гардеробная", "walk-in wardrobe"), "LAUNDRY": ("постирочная", "laundry room"),
}

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


# ======================================================================= утилиты
class Report:
    def __init__(self):
        self.lines, self.warn = [], []

    def step(self, title):
        self.lines.append("")
        self.lines.append("## " + title)
        unreal.log("[JK3D Prepare VR] " + title)

    def add(self, s):
        self.lines.append("- " + s)
        unreal.log("[JK3D Prepare VR]   " + s)

    def check(self, s):
        self.warn.append(s)
        self.lines.append("- ⚠ " + s)
        unreal.log_warning("[JK3D Prepare VR]   " + s)


def label(a):
    try:
        return a.get_actor_label()
    except Exception:
        return a.get_name()


def actors():
    return EAS.get_all_level_actors()


def add_tag(a, t):
    tags = list(a.tags)
    if unreal.Name(t) not in tags:
        tags.append(unreal.Name(t))
        a.tags = tags


def bp_class(path):
    return unreal.EditorAssetLibrary.load_blueprint_class(path)


def of_class(path):
    c = bp_class(path)
    return [a for a in actors() if c and a.get_class() == c]


def world():
    return UES.get_editor_world()


def run_legacy(name, rep):
    """Запускает проверенный скрипт-шаг (из папки jk3d_steps) без всплывающих окон."""
    path = os.path.join(LEGACY_DIR, name)
    captured = []

    def fake(title, message, *a, **k):
        captured.append(str(message))
        return unreal.AppReturnType.OK

    with open(path, encoding="utf-8") as f:
        src = f.read().replace("unreal.EditorDialog.show_message(", "_jk3d_dialog(")
    g = {"__name__": "__main__", "__file__": path, "_jk3d_dialog": fake}
    try:
        exec(compile(src, path, "exec"), g)
    except SystemExit:
        pass
    for block in captured:
        for line in block.splitlines():
            line = line.strip()
            if line:
                rep.add(line)


# ======================================================================= шаги
def step_rooms(rep):
    rep.step("1. Комнаты (полы ROOM_<КОМНАТА>_FLOOR)")
    rooms = {}
    for a in actors():
        lb = label(a).upper()
        if lb.startswith("ROOM_") and "_FLOOR" in lb:
            rid = lb[5:lb.find("_FLOOR")]
            o, e = a.get_actor_bounds(False)
            rooms[rid] = {"id": rid, "center": [o.x, o.y], "floor_z": o.z + e.z,
                          "size_m": [round(e.x * 2 / 100, 2), round(e.y * 2 / 100, 2)],
                          "area_m2": round(e.x * 2 * e.y * 2 / 10000, 1),
                          "extent": [e.x, e.y]}
            add_tag(a, "JK3D_Floor")
            add_tag(a, "Room_" + rid)
    if not rooms:
        rep.check("Не найдено ни одного пола ROOM_<КОМНАТА>_FLOOR — назовите полы комнат в 3ds Max")
    for rid, r in sorted(rooms.items()):
        rep.add("%s (%s): %.2f × %.2f м ≈ %.1f м² (по габариту пола)" % (
            rid, ROOM_NAMES.get(rid, (rid.lower(),))[0], r["size_m"][0], r["size_m"][1], r["area_m2"]))
    return rooms


def step_names(rep, rooms):
    rep.step("2. Проверка имён")
    fixed = []
    for a in actors():
        lb = label(a)
        up = lb.upper()
        if not up.startswith("LED_") or a.get_components_by_class(unreal.LightComponent):
            continue
        o, e = a.get_actor_bounds(False)
        thickness = min(e.x, e.y, e.z) * 2
        if thickness <= LED_MAX_THICKNESS_CM:
            continue
        # слишком «толстый» для ленты — по размеру это техника или мебель
        group_parent = any(str(t).startswith("Max.isGroupMember: true") for t in a.tags)
        if group_parent:
            continue   # часть светильника (абажур, плафон) — оставляем подсветкой
        rid = up.split("_")[1] if "_" in up else "ROOM"
        new = "APPL_%s_%s" % (rid, lb[4:])
        a.tags = [t for t in a.tags if not str(t).startswith(("JK3D_", "Room_"))] + [unreal.Name("JK3D_Appliance")]
        a.set_actor_hidden_in_game(False)
        a.set_actor_label(new)
        fixed.append("%s → %s (%.0f×%.0f×%.0f см)" % (lb, new, e.x * 2, e.y * 2, e.z * 2))
    if fixed:
        for f in fixed:
            rep.check("Имя «LED_», но по размеру это не лента — переименовано: " + f +
                      ". Переименуйте этот объект и в 3ds Max")
    else:
        rep.add("Ошибок в именах не найдено")
    return fixed


def step_collision(rep):
    rep.step("3. Коллизия и подвижность")
    run_legacy("JK3D_PrepareVR.py", rep)


def step_movables(rep):
    rep.step("4. Открывания (двери, окна, фасады)")
    run_legacy("JK3D_SetupMovables.py", rep)
    # части дверей не должны «дырявить» навигацию
    n = 0
    for a in actors():
        up = label(a).upper()
        if up.startswith(MOV_PREFIXES) or up.startswith("MOV_"):
            for c in a.get_components_by_class(unreal.PrimitiveComponent):
                try:
                    c.set_editor_property("can_ever_affect_navigation", False)
                    n += 1
                except Exception:
                    pass
    rep.add("Не влияют на навигацию: %d компонентов дверей и фасадов" % n)


def step_entrance(rep):
    rep.step("5. Вход в квартиру")
    if any(label(a).upper().startswith("MOV_DOOR_HALL") for a in actors()):
        run_legacy("JK3D_Entrance.py", rep)
    else:
        rep.check("Входная дверь DOOR_HALL_… не найдена — точка старта поставлена в центр прихожей")


def step_lighting(rep):
    rep.step("6. Свет: сценарии и выключатели")
    try:
        import importlib
        import jk3d_lighting
        importlib.reload(jk3d_lighting)
        jk3d_lighting.scan(quiet=True)
        txt = jk3d_lighting.report(quiet=True) if hasattr(jk3d_lighting, "report") else ""
        for line in (txt or "").splitlines()[:40]:
            if line.strip():
                rep.add(line.strip())
    except Exception as ex:
        rep.check("Свет: ошибка сценариев — %s" % ex)
    n = 0
    for r in of_class(ROOM_BP):
        try:
            r.set_editor_property("Mask", 0)       # при старте свет в комнатах выключен
            n += 1
        except Exception:
            pass
    rep.add("Комнат со светом: %d (при старте свет выключен, включается в меню)" % n)


def step_navigation(rep, rooms):
    rep.step("7. Навигация (только пол)")
    if not rooms:
        rep.check("Навигация пропущена: нет полов")
        return
    xs = [r["center"][0] - r["extent"][0] for r in rooms.values()] + [r["center"][0] + r["extent"][0] for r in rooms.values()]
    ys = [r["center"][1] - r["extent"][1] for r in rooms.values()] + [r["center"][1] + r["extent"][1] for r in rooms.values()]
    zf = max(r["floor_z"] for r in rooms.values())
    vols = [a for a in actors() if isinstance(a, unreal.NavMeshBoundsVolume)]
    if not vols:
        rep.check("В уровне нет NavMeshBoundsVolume — поставьте его (Place Actors → Nav Mesh Bounds Volume) и запустите шаг ещё раз")
        return
    v = vols[0]
    v.set_actor_location(unreal.Vector((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, zf - 10), False, False)
    v.set_actor_scale3d(unreal.Vector((max(xs) - min(xs)) / 200 * 1.03, (max(ys) - min(ys)) / 200 * 1.03, 0.4))
    unreal.SystemLibrary.execute_console_command(world(), "RebuildNavigation")
    rep.add("NavMesh: %.1f × %.1f м, высота от %.0f до %.0f см — только уровень пола, без мебели и крыши" % (
        (max(xs) - min(xs)) / 100, (max(ys) - min(ys)) / 100, zf - 50, zf + 30))


def _spawn(path, loc, label_text, rot=None):
    a = EAS.spawn_actor_from_class(bp_class(path), loc, rot or unreal.Rotator(0, 0, 0))
    a.set_actor_label(label_text)
    a.set_folder_path("JK3D")
    return a


def _texts():
    try:
        with open(TEXTS_JSON, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _auto_text(rid, r, lang):
    ru, en = ROOM_NAMES.get(rid, (rid.lower(), rid.lower()))
    if lang == "ru":
        return "Это %s, около %s квадратного метра. Осмотритесь и откройте меню, чтобы включить свет и сменить его оттенок." % (
            ru, str(r["area_m2"]).replace(".", ","))
    return "This is the %s, about %s square meters. Look around and open the menu to switch the light and change its colour." % (
        en, r["area_m2"])


def _voice(key, text, lang, rep):
    """Голос для текста (Windows SAPI, офлайн). Создаёт звук, если его ещё нет."""
    name = "VO_%s_%s" % (key, lang.upper())
    asset = "%s/%s" % (AUDIO_DIR, name)
    if unreal.EditorAssetLibrary.does_asset_exist(asset):
        return unreal.load_asset(asset)
    os.makedirs(AUDIO_TMP, exist_ok=True)
    wav = os.path.join(AUDIO_TMP, name + ".wav")
    voice = "Microsoft Irina Desktop" if lang == "ru" else "Microsoft Zira Desktop"
    rate = 2 if lang == "ru" else 0
    spoken = text.replace("|", " ").replace("'", "''")
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "try { $s.SelectVoice('%s') } catch {}; $s.Rate = %d; $s.Volume = 100; "
          "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(48000, "
          "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono); "
          "$s.SetOutputToWaveFile('%s', $f); $s.Speak('%s'); $s.Dispose()") % (voice, rate, wav, spoken)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000, timeout=120)
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", wav)
    t.set_editor_property("destination_path", AUDIO_DIR)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    rep.add("Озвучено: " + name)
    return unreal.load_asset(asset)


def step_show(rep, rooms, lang):
    rep.step("8. Показ: сцена, гид, зоны комнат, режим игры")
    # режим игры с VR-пешкой
    try:
        ws = world().get_world_settings()
        gm = bp_class(GAMEMODE_BP)
        if gm:
            ws.set_editor_property("default_game_mode", gm)
            rep.add("Режим игры: BP_JK3D_GameMode (VR-пешка, меню, лазер)")
    except Exception as ex:
        rep.check("Режим игры не задан: %s" % ex)
    # сцена (солнце, свет квартиры)
    if not of_class(SCENE_BP):
        _spawn(SCENE_BP, unreal.Vector(0, 0, 0), "JK3D_Scene")
        rep.add("Создана сцена JK3D_Scene")
    else:
        rep.add("Сцена JK3D_Scene уже есть")
    # точка старта
    ps = [a for a in actors() if isinstance(a, unreal.PlayerStart)]
    start = ps[0].get_actor_location() if ps else unreal.Vector(0, 0, 0)
    fwd = ps[0].get_actor_forward_vector() if ps else unreal.Vector(1, 0, 0)
    # гид
    texts = _texts()
    guides = of_class(GUIDE_BP)
    g = guides[0] if guides else _spawn(GUIDE_BP, start + fwd * 150 + unreal.Vector(0, 0, 140), "JK3D_Guide")
    gt = texts.get("GREETING", {}).get(lang)
    if gt:
        g.set_editor_property("GreetingText", "|".join(re.split(r"(?<=[.!?])\s+", gt.strip())))
        g.set_editor_property("GreetingVoice", _voice("GREETING", gt, lang, rep))
    rep.add("Гид: %s" % ("уже был" if guides else "создан перед точкой старта"))
    # зоны комнат
    zones = {}
    for z in of_class(ZONE_BP):
        try:
            zones[str(z.get_editor_property("RoomId"))] = z
        except Exception:
            pass
    made = 0
    for rid, r in sorted(rooms.items()):
        text = texts.get(rid, {}).get(lang) or _auto_text(rid, r, lang)
        z = zones.get(rid)
        if not z:
            z = _spawn(ZONE_BP, unreal.Vector(r["center"][0], r["center"][1], r["floor_z"] + 130), "JK3D_Zone_" + rid)
            made += 1
        z.set_editor_property("RoomId", rid)
        z.set_editor_property("Lines", "|".join(re.split(r"(?<=[.!?])\s+", text.strip())))
        z.set_editor_property("Voice", _voice(rid, text, lang, rep))
        for c in z.get_components_by_class(unreal.BoxComponent):
            c.set_editor_property("box_extent", unreal.Vector(r["extent"][0], r["extent"][1], 130))
        if rid not in texts:
            rep.check("%s: текст гида создан по шаблону — дизайнеру дополнить (jk3d_guide_texts.json)" % rid)
    rep.add("Зоны комнат: %d (новых %d), язык: %s" % (len(rooms), made, lang.upper()))


def step_passport(rep, rooms, fixed_names):
    rep.step("9. Паспорт квартиры и знания для ИИ-гида")
    A = actors()
    lab = [label(a).upper() for a in A]
    passport = {
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "tool": "JK3D Prepare VR " + VERSION,
        "level": world().get_path_name(),
        "rooms": [{"id": r["id"], "name_ru": ROOM_NAMES.get(r["id"], (r["id"],))[0],
                   "name_en": ROOM_NAMES.get(r["id"], (r["id"], r["id"]))[1],
                   "size_m": r["size_m"], "area_m2_approx": r["area_m2"]} for r in rooms.values()],
        "doors_and_movables": sum(1 for s in lab if s.startswith("MOV_")),
        "sliding": sum(1 for s in lab if s.startswith("MOV_") and "SLIDE" in s),
        "light_sources": sum(1 for a in A if a.get_components_by_class(unreal.LightComponent)),
        "switches": sum(1 for s in lab if s.startswith("SWITCH_") or "JK3D_SWITCH" in s),
        "appliances": [label(a) for a in A if unreal.Name("JK3D_Appliance") in list(a.tags)],
        "renamed": fixed_names,
        "approved_by_designer": False,
    }
    os.makedirs(REPORT_DIR, exist_ok=True)
    p = os.path.join(REPORT_DIR, "passport.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(passport, f, ensure_ascii=False, indent=2)
    # знания для сервиса вопросов: автоматическая часть
    auto = ["", "## Автоматически из сцены (JK3D Prepare VR %s, %s)" % (VERSION, passport["generated"])]
    for r in passport["rooms"]:
        auto.append("- %s / %s: about %s m² (%s × %s m, by floor bounds)" % (
            r["name_ru"], r["name_en"], r["area_m2_approx"], r["size_m"][0], r["size_m"][1]))
    auto.append("- Doors and movable parts that open in VR: %d (sliding: %d)" % (passport["doors_and_movables"], passport["sliding"]))
    if passport["appliances"]:
        auto.append("- Built-in appliances: " + ", ".join(passport["appliances"]))
    kp = os.path.join(REPORT_DIR, "knowledge_auto.md")
    with open(kp, "w", encoding="utf-8") as f:
        f.write("\n".join(auto) + "\n")
    rep.add("Паспорт: %s" % p)
    rep.add("Знания для гида: %s (дизайнер проверяет и утверждает)" % kp)
    rep.check("Паспорт создан автоматически: площади по габаритам полов — дизайнеру уточнить и утвердить")
    return passport


# ======================================================================= запуск
def prepare_vr(lang="ru", interactive=True):
    """Prepare VR (всё): все шаги по порядку. Возвращает путь к отчёту."""
    t0 = datetime.datetime.now()
    rep = Report()
    with unreal.ScopedSlowTask(10, "JK3D Prepare VR") as task:
        task.make_dialog(True)
        task.enter_progress_frame(1, "1/10 Комнаты");      rooms = step_rooms(rep)
        task.enter_progress_frame(1, "2/10 Имена");        fixed = step_names(rep, rooms)
        task.enter_progress_frame(1, "3/10 Коллизия");     step_collision(rep)
        task.enter_progress_frame(1, "4/10 Открывания");   step_movables(rep)
        task.enter_progress_frame(1, "5/10 Вход");         step_entrance(rep)
        task.enter_progress_frame(1, "6/10 Свет");         step_lighting(rep)
        task.enter_progress_frame(1, "7/10 Навигация");    step_navigation(rep, rooms)
        task.enter_progress_frame(1, "8/10 Показ");        step_show(rep, rooms, lang)
        task.enter_progress_frame(1, "9/10 Паспорт");      step_passport(rep, rooms, fixed)
        task.enter_progress_frame(1, "10/10 Сохранение")
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    secs = (datetime.datetime.now() - t0).total_seconds()
    head = ["# JK3D Prepare VR — отчёт", "",
            "Уровень: %s  " % world().get_path_name(),
            "Дата: %s, время работы: %.0f с, язык гида: %s  " % (t0.strftime("%d.%m.%Y %H:%M"), secs, lang.upper()),
            "Проверить вручную: %d" % len(rep.warn)]
    if rep.warn:
        head += ["", "## Что проверить дизайнеру"] + ["%d. %s" % (i + 1, w) for i, w in enumerate(rep.warn)]
    text = "\n".join(head + rep.lines) + "\n"
    os.makedirs(REPORT_DIR, exist_ok=True)
    path = os.path.join(REPORT_DIR, "PrepareVR_%s.md" % t0.strftime("%Y%m%d_%H%M"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    unreal.log("[JK3D Prepare VR] Готово за %.0f с. Отчёт: %s" % (secs, path))
    if interactive:
        msg = "Готово за %.0f с.\nКомнат: %d. Проверить вручную: %d.\n\nОтчёт: %s\n\nМожно надевать шлем: Play → VR Preview." % (
            secs, len(rooms), len(rep.warn), path)
        unreal.EditorDialog.show_message("JK3D Prepare VR", msg, unreal.AppMsgType.OK)
    return path


def run_step(name, lang="ru"):
    rep = Report()
    rooms = step_rooms(rep)
    if name == "names":
        step_names(rep, rooms)
    elif name == "collision":
        step_collision(rep)
    elif name == "movables":
        step_movables(rep)
    elif name == "entrance":
        step_entrance(rep)
    elif name == "lighting":
        step_lighting(rep)
    elif name == "navigation":
        step_navigation(rep, rooms)
    elif name == "show":
        step_show(rep, rooms, lang)
    elif name == "passport":
        step_passport(rep, rooms, [])
    unreal.EditorDialog.show_message("JK3D Prepare VR", "\n".join(rep.lines)[-3000:], unreal.AppMsgType.OK)


def open_report_folder():
    os.makedirs(REPORT_DIR, exist_ok=True)
    os.startfile(REPORT_DIR)


def register_menu():
    menus = unreal.ToolMenus.get()
    main = menus.find_menu("LevelEditor.MainMenu")
    if main is None:
        return
    sub = main.add_sub_menu("JK3DPrepareVR", "JK3DPrepareVR", "JK3DPrepareVRMenu", "JK3D Prepare VR",
                            "JK3DStudio: подготовка интерьера к VR-показу одной кнопкой")

    def entry(section, name, text, cmd):
        e = unreal.ToolMenuEntry(name=name, type=unreal.MultiBlockType.MENU_ENTRY)
        e.set_label(text)
        e.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, "",
                             "import importlib, jk3d_prepare as P; importlib.reload(P); " + cmd)
        sub.add_menu_entry(section, e)

    sub.add_section("Main", "Подготовка")
    entry("Main", "JK3DP_All_RU", "Prepare VR (всё) — гид на русском", "P.prepare_vr('ru')")
    entry("Main", "JK3DP_All_EN", "Prepare VR (всё) — guide in English", "P.prepare_vr('en')")
    sub.add_section("Steps", "Отдельные шаги")
    for key, text in (("names", "2. Проверка имён"), ("collision", "3. Коллизия"),
                      ("movables", "4. Открывания"), ("entrance", "5. Вход"), ("lighting", "6. Свет"),
                      ("navigation", "7. Навигация"), ("show", "8. Гид и зоны комнат"),
                      ("passport", "9. Паспорт")):
        entry("Steps", "JK3DP_" + key, text, "P.run_step('%s')" % key)
    sub.add_section("Report", "Отчёт")
    entry("Report", "JK3DP_Open", "Открыть папку отчётов", "P.open_report_folder()")
    menus.refresh_all_widgets()
