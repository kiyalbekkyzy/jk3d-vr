# -*- coding: utf-8 -*-
"""
JK3D Lighting — автоматизация сценариев света для VR-квартир JK3DStudio.

Меню редактора: JK3D (верхняя панель). Всё работает по шаблону имён из 3ds Max
(см. JK3D_Lighting/ШАБЛОН_освещения.md в корне проекта):

  ROOM_<КОМНАТА>_FLOOR        пол комнаты — по нему определяется комната
  LIGHT_<КОМНАТА>_<№>         источник света (потолочный -> сценарий 1, ниже -> 2)
  LIGHT_<КОМНАТА>_<№>_S2      явное указание сценария (S1 / S2 / S3)
  LIGHT_<КОМНАТА>_<№>_S12     светильник сразу в нескольких сценариях (здесь — в 1 и 2)
  LEDSPOT_<КОМНАТА>_<гр>_<№>  свет LED-подсветки -> сценарий 3
  LEDGLOW_ / LED_<КОМНАТА>_<№> светящаяся геометрия подсветки -> сценарий 3
  BOUNCE_<КОМНАТА>            заполняющий свет -> горит, когда в комнате включено хоть что-то
  SWITCH_<КОМНАТА>_<№>[_K12]  выключатель; _K12 = клавиши ведут сценарии 1 и 2
  OLD_*                       старое, в игре не участвует

Сценарии:  1 — основной (люстра / софиты), 2 — дополнительный (бра, торшеры, рабочая
подсветка), 3 — декоративный (LED-ленты, контурная подсветка).
Каждый выключатель листает: его клавиши по порядку -> «ВСЁ ВКЛ» -> «ВСЁ ВЫКЛ».
Два последних шага добавляются автоматически и не настраиваются.
"""
import os
import re

import unreal

ROOM_CLASS = "/Game/JK3D/Lighting/BP_JK3D_LightRoom"
SWITCH_CLASS = "/Game/JK3D/Lighting/BP_JK3D_LightSwitch"
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
DOC_DIR = os.path.join(PROJECT_DIR, "JK3D_Lighting")
TEMPLATE = os.path.join(DOC_DIR, "ШАБЛОН_освещения.md")
REPORT = os.path.join(DOC_DIR, "Отчёт_освещения.txt")

ROOM_NAMES = {
    "LIVING": "Гостиная", "KITCHENHALL": "Кухня-прихожая", "KITCHEN": "Кухня", "HALL": "Прихожая",
    "BEDROOM": "Спальня", "BATH": "Санузел", "WC": "Туалет", "BALCONY": "Балкон",
    "KIDS": "Детская", "CABINET": "Кабинет", "OFFICE": "Кабинет", "DINING": "Столовая",
}
SC_NAMES = {1: "основной", 2: "дополнительный", 3: "декоративный"}
CEILING_MIN_CM = 230.0     # выше — потолочный свет (сценарий 1)
FLOOR_ACCENT_MAX_CM = 40.0  # ниже — подсветка у пола (сценарий 3)
SWITCH_MIN_CM, SWITCH_MAX_CM = 60.0, 145.0
SWITCH_RE = re.compile(r"switch|выкл|vykl|jung|legrand|schneider|gira|berker|livolo|werkel|vimar|bticino|abb_", re.I)
# Служебные теги, которые скрипт пересчитывает сам (JK3D_Light / JK3D_Glow / JK3D_MANUAL не трогаем)
OWN_TAG = re.compile(r"^JK3D_(?!MANUAL$)[A-Z0-9_]+$")
NOT_ROOM = {"OLD", "FILL", "MANUAL", "SWITCH", "PLACEHOLDER"}


# ------------------------------------------------------------------ helpers
def _actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def _selected():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_selected_level_actors()


def _rooms():
    rooms = {}
    for a in _actors():
        m = re.match(r"^ROOM_(.+)_FLOOR$", a.get_actor_label(), re.I)
        if m:
            o, e = a.get_actor_bounds(False)
            rooms[m.group(1).upper()] = {"origin": o, "ext": e, "floor_z": o.z, "area": (e.x * 2) * (e.y * 2) / 10000.0}
    return rooms


def _room_at(p, rooms):
    best, best_a = None, 1e18
    for rid, r in rooms.items():
        o, e = r["origin"], r["ext"]
        if abs(p.x - o.x) <= e.x + 1 and abs(p.y - o.y) <= e.y + 1 and r["area"] < best_a:
            best, best_a = rid, r["area"]
    return best


def _room_of(actor, rooms):
    lab = actor.get_actor_label().upper()
    for rid in sorted(rooms, key=len, reverse=True):
        if re.search(r"(^|_)%s(_|$)" % re.escape(rid), lab):
            return rid
    return _room_at(actor.get_actor_location(), rooms)


def _set_tags(actor, new_tags, keep_manual=True):
    tags = [str(t) for t in actor.tags]
    manual = "JK3D_MANUAL" in tags
    kept = [t for t in tags if not OWN_TAG.match(t) or (keep_manual and manual and re.match(r"^JK3D_SC\d$", t))]
    for t in new_tags:
        if t not in kept:
            kept.append(t)
    # производные теги «комната + сценарий» — по ним Blueprint включает свет без циклов
    rooms = [t[5:] for t in kept if re.match(r"^JK3D_[A-Z0-9]+$", t) and t[5:] not in NOT_ROOM and not re.match(r"^SC\d$", t[5:])]
    derived = []
    for r in rooms:
        derived += ["JK3D_%s_%s" % (r, t[5:]) for t in kept if re.match(r"^JK3D_(SC\d|FILL)$", t)]
        if _light(actor) is not None and "JK3D_Light" in kept:
            derived.append("JK3D_%s_LIGHT" % r)
    actor.tags = [unreal.Name(t) for t in kept + [d for d in derived if d not in kept]]


def _scenarios(actor):
    return sorted(int(str(t)[-1]) for t in actor.tags if re.match(r"^JK3D_SC\d$", str(t)))


def _light(actor):
    comps = actor.get_components_by_class(unreal.LightComponent)
    return comps[0] if comps else None


def kelvin_color(k):
    c = unreal.MathLibrary.linear_color_set_temperature(unreal.LinearColor(1, 1, 1, 1), float(k))
    m = max(c.r, c.g, c.b) or 1.0   # нормируем по яркому каналу — иначе тёплые оттенки обрезаются
    return unreal.LinearColor(c.r / m, c.g / m, c.b / m, 1.0)


def set_room_temperature(light_components, k):
    """Тот же расчёт, что и в игре (BP_JK3D_LightRoom): цвет света из градусов Кельвина."""
    c = kelvin_color(k)
    for lc in light_components:
        lc.set_editor_property("use_temperature", False)
        lc.set_light_color(c, True)   # как ALight::SetLightColor в Blueprint (sRGB)


# ------------------------------------------------------------------ scan
def scan(quiet=False):
    """Найти комнаты, разложить свет по сценариям, поставить контроллеры комнат и выключатели."""
    rooms = _rooms()
    if not rooms:
        if not quiet:
            unreal.EditorDialog.show_message("JK3D Свет", "Не найдено ни одного пола ROOM_<КОМНАТА>_FLOOR.", unreal.AppMsgType.OK)
        return
    actors = _actors()
    stats = {rid: {1: 0, 2: 0, 3: 0, "fill": 0, "temp": None} for rid in rooms}
    lights_of_room = {}
    unreal.SystemLibrary.begin_transaction("JK3D", "JK3D: сканировать свет", None)
    try:
        # ---- 1. свет и подсветка
        for a in actors:
            lab = a.get_actor_label()
            up = lab.upper()
            lc = _light(a)
            if up.startswith("OLD_"):
                _set_tags(a, ["JK3D_OLD"], keep_manual=False)
                a.tags = [t for t in a.tags if str(t) not in ("JK3D_Light",)]
                a.set_actor_hidden_in_game(True)
                continue
            is_glow = up.startswith(("LEDGLOW_", "LED_")) and lc is None
            is_light = lc is not None and up.startswith(("LIGHT_", "LEDSPOT_", "BOUNCE_"))
            if not (is_glow or is_light):
                continue
            rid = _room_of(a, rooms)
            if rid is None:
                continue
            manual = "JK3D_MANUAL" in [str(t) for t in a.tags] and _scenarios(a)
            m = re.search(r"_S([123]+)$", up)
            if up.startswith("BOUNCE_"):
                tags = ["JK3D_FILL"]
                stats[rid]["fill"] += 1
            elif manual:
                tags = []
            elif m:
                tags = ["JK3D_SC" + d for d in sorted(set(m.group(1)))]
            elif up.startswith(("LEDSPOT_", "LEDGLOW_", "LED_")):
                tags = ["JK3D_SC3"]
            else:
                h = a.get_actor_location().z - rooms[rid]["floor_z"]
                tags = ["JK3D_SC1"] if h >= CEILING_MIN_CM else (["JK3D_SC3"] if h < FLOOR_ACCENT_MAX_CM else ["JK3D_SC2"])
            base = ["JK3D_Glow"] if is_glow else ["JK3D_Light"]
            _set_tags(a, base + ["JK3D_" + rid] + tags)
            if not up.startswith("BOUNCE_"):
                for s in _scenarios(a):
                    stats[rid][s] += 1
            if lc is not None:
                if stats[rid]["temp"] is None and not up.startswith("BOUNCE_") and lc.get_editor_property("use_temperature"):
                    stats[rid]["temp"] = lc.get_editor_property("temperature")
                lights_of_room.setdefault(rid, []).append(lc)

        # ---- 1a. цветовая температура: в игре её задаёт цвет света (так меню меняет её у всей комнаты разом)
        for rid, comps in lights_of_room.items():
            k = float(stats[rid]["temp"] or 4000.0)
            ra = next((x for x in actors if x.get_actor_label() == "JK3D_LightRoom_" + rid), None)
            if ra is not None:
                k = float(ra.get_editor_property("Temperature"))
            set_room_temperature(comps, k)

        # ---- 1b. светящиеся плафоны JK3D_Glow_<имя светильника> — вслед за своим светильником
        by_label = {a.get_actor_label(): a for a in actors}
        for a in actors:
            lab = a.get_actor_label()
            if not lab.startswith("JK3D_Glow_"):
                continue
            src = by_label.get(lab[len("JK3D_Glow_"):])
            if src is None:
                continue
            own = [str(t) for t in src.tags if re.match(r"^JK3D_(SC\d|[A-Z0-9]+)$", str(t)) and str(t) not in ("JK3D_Light", "JK3D_MANUAL", "JK3D_OLD")]
            _set_tags(a, ["JK3D_Glow"] + own, keep_manual=False)

        # ---- 2. контроллеры комнат
        by_label = {a.get_actor_label(): a for a in _actors()}
        room_cls = unreal.load_asset(ROOM_CLASS).generated_class()
        for rid, r in rooms.items():
            o, e = r["origin"], r["ext"]
            label = "JK3D_LightRoom_" + rid
            ra = by_label.get(label)
            center = unreal.Vector(o.x, o.y, r["floor_z"] + 150)
            if ra is None:
                ra = unreal.EditorLevelLibrary.spawn_actor_from_class(room_cls, center)
                ra.set_actor_label(label)
                ra.set_editor_property("Temperature", float(stats[rid]["temp"] or 4000.0))
            else:
                ra.set_actor_location(center, False, False)
            ra.set_editor_property("RoomId", rid)
            ra.set_editor_property("DisplayName", ROOM_NAMES.get(rid, rid.title()))
            ra.set_editor_property("AreaM2", float(r["area"]))
            ra.get_component_by_class(unreal.BoxComponent).set_box_extent(unreal.Vector(max(e.x, 50), max(e.y, 50), 150), False)
            _set_tags(ra, ["JK3D_ROOMACTOR_" + rid], keep_manual=False)
            ra.set_folder_path("JK3D_Lighting/Rooms")

        # ---- 3. выключатели
        switches = place_switches(rooms, stats)
    finally:
        unreal.SystemLibrary.end_transaction()
    text = _report_text(rooms, stats, switches)
    _write(REPORT, text)
    unreal.log(text)
    if not quiet:
        unreal.EditorDialog.show_message("JK3D Свет — готово", text[:1800], unreal.AppMsgType.OK)
    return text


def _default_steps(rid, stats):
    have = [s for s in (1, 2, 3) if stats.get(rid, {}).get(s)]
    return ",".join(str(s) for s in (have or [1]))


def place_switches(rooms, stats):
    actors = _actors()
    by_label = {a.get_actor_label(): a for a in actors}
    sw_cls = unreal.load_asset(SWITCH_CLASS).generated_class()
    found = []   # (source actor, room, steps or None)
    for a in actors:
        lab = a.get_actor_label()
        up = lab.upper()
        if up.startswith(("JK3D_SWITCH_", "JK3D_")):
            continue
        m = re.match(r"^SWITCH_([A-Z0-9]+?)_(\d+)(?:_K(\d+))?$", up)
        if m:
            found.append((a, m.group(1) if m.group(1) in rooms else _room_at(a.get_actor_location(), rooms),
                          ",".join(m.group(3)) if m.group(3) else None))
            continue
        if not isinstance(a, unreal.StaticMeshActor):
            continue
        mesh = a.static_mesh_component.static_mesh
        name = lab + " " + (mesh.get_name() if mesh else "")
        if not SWITCH_RE.search(name):
            continue
        c, e = a.get_actor_bounds(False)
        rid = _room_at(c, rooms)
        if rid is None or max(e.x, e.y, e.z) * 2 > 35:
            continue
        h = c.z - rooms[rid]["floor_z"]
        if SWITCH_MIN_CM <= h <= SWITCH_MAX_CM:   # ниже — это розетки
            found.append((a, rid, None))

    result = []
    for src, rid, steps in found:
        if rid is None:
            continue
        label = "JK3D_Switch_%s_%s" % (rid, src.get_actor_label())
        c, _e = src.get_actor_bounds(False)
        sw = by_label.get(label)
        new = sw is None
        if new:
            sw = unreal.EditorLevelLibrary.spawn_actor_from_class(sw_cls, c)
            sw.set_actor_label(label)
        else:
            sw.set_actor_location(c, False, False)
        sw.set_editor_property("RoomId", rid)
        if steps or new:
            sw.set_editor_property("Steps", steps or _default_steps(rid, stats))
        _set_tags(sw, ["JK3D_SWITCH"], keep_manual=False)
        sw.set_folder_path("JK3D_Lighting/Switches")
        result.append((rid, label, str(sw.get_editor_property("Steps")), False))

    # комнаты без выключателя -> временный выключатель у двери (дизайнер переставит)
    have = {r[0] for r in result}
    for a in _actors():
        if a.get_actor_label().startswith("JK3D_Switch_") and "_AUTO" in a.get_actor_label():
            have_room = str(a.get_editor_property("RoomId"))
            if have_room in have:
                continue
            have.add(have_room)
            result.append((have_room, a.get_actor_label(), str(a.get_editor_property("Steps")), True))
    for rid, r in rooms.items():
        if rid in have:
            continue
        p = _placeholder_point(rid, r, rooms)
        sw = unreal.EditorLevelLibrary.spawn_actor_from_class(sw_cls, p)
        label = "JK3D_Switch_%s_AUTO" % rid
        sw.set_actor_label(label)
        sw.set_editor_property("RoomId", rid)
        sw.set_editor_property("Steps", _default_steps(rid, stats))
        _set_tags(sw, ["JK3D_SWITCH", "JK3D_PLACEHOLDER"], keep_manual=False)
        sw.set_folder_path("JK3D_Lighting/Switches")
        result.append((rid, label, str(sw.get_editor_property("Steps")), True))
    return result


def _placeholder_point(rid, r, rooms):
    """Возле двери этой комнаты, на высоте 1 м, чуть внутрь комнаты."""
    o, e = r["origin"], r["ext"]
    best, best_d = None, 1e18
    for a in _actors():
        if not a.get_actor_label().upper().startswith("DOOR_"):
            continue
        c, de = a.get_actor_bounds(False)
        inside_x = abs(c.x - o.x) <= e.x + 40
        inside_y = abs(c.y - o.y) <= e.y + 40
        if not (inside_x and inside_y):
            continue
        d = (c.x - o.x) ** 2 + (c.y - o.y) ** 2
        if rid in a.get_actor_label().upper():
            d *= 0.01
        if d < best_d:
            best, best_d = (c, de), d
    z = r["floor_z"] + 100
    if best is None:
        return unreal.Vector(o.x - e.x + 20, o.y, z)
    c, de = best
    # дверь вдоль той оси, где она шире; выключатель — сбоку от полотна
    if de.x >= de.y:
        x = c.x + de.x + 15
        y = c.y + (15 if o.y > c.y else -15)
    else:
        y = c.y + de.y + 15
        x = c.x + (15 if o.x > c.x else -15)
    return unreal.Vector(x, y, z)


# ------------------------------------------------------------------ designer actions
def assign_selected(scenario, add=False):
    """Выделенным источникам света / подсветке назначить сценарий 1, 2 или 3 (0 — убрать)."""
    rooms = _rooms()
    n = 0
    for a in _selected():
        if _light(a) is None and not a.get_actor_label().upper().startswith(("LEDGLOW_", "LED_")):
            continue
        rid = _room_of(a, rooms)
        new = ["JK3D_" + rid] if rid else []
        if add:
            new += ["JK3D_SC%d" % s for s in _scenarios(a)]
        if scenario:
            new.append("JK3D_SC%d" % scenario)
        a.tags = [t for t in a.tags if str(t) != "JK3D_MANUAL"]
        _set_tags(a, new, keep_manual=False)
        a.tags = list(a.tags) + [unreal.Name("JK3D_MANUAL")]
        n += 1
    what = ("сценарий %d (%s)" % (scenario, SC_NAMES[scenario])) if scenario else "без сценария"
    if add:
        what = "добавлен " + what
    unreal.EditorDialog.show_message("JK3D Свет", "Назначено: %s — %d шт." % (what, n), unreal.AppMsgType.OK)


def set_switch_steps(steps):
    """Выделенным выключателям задать клавиши, например '1,2'. ВСЁ ВКЛ и ВСЁ ВЫКЛ добавятся сами."""
    n = 0
    for a in _selected():
        if a.get_actor_label().startswith("JK3D_Switch_"):
            a.set_editor_property("Steps", steps)
            n += 1
    unreal.EditorDialog.show_message("JK3D Свет", "Клавиши «%s» + ВСЁ ВКЛ + ВСЁ ВЫКЛ — %d выключател(ей)." % (steps, n), unreal.AppMsgType.OK)


def add_switch_at_selected(steps="2"):
    """Поставить дополнительный выключатель у выделенного объекта (например, у прикроватной тумбы)."""
    rooms = _rooms()
    sw_cls = unreal.load_asset(SWITCH_CLASS).generated_class()
    made = []
    for a in _selected():
        c, e = a.get_actor_bounds(False)
        rid = _room_at(c, rooms)
        if rid is None:
            continue
        p = unreal.Vector(c.x, c.y, c.z + e.z + 5)
        sw = unreal.EditorLevelLibrary.spawn_actor_from_class(sw_cls, p)
        label = "JK3D_Switch_%s_%s" % (rid, a.get_actor_label())
        sw.set_actor_label(label)
        sw.set_editor_property("RoomId", rid)
        sw.set_editor_property("Steps", steps)
        _set_tags(sw, ["JK3D_SWITCH"], keep_manual=False)
        sw.set_folder_path("JK3D_Lighting/Switches")
        made.append(label)
    unreal.EditorDialog.show_message("JK3D Свет", "Добавлено выключателей: %d\n%s" % (len(made), "\n".join(made)), unreal.AppMsgType.OK)


# ------------------------------------------------------------------ report / template
def _report_text(rooms, stats, switches):
    lines = ["JK3D — освещение по комнатам", "=" * 40]
    for rid in sorted(rooms):
        s = stats[rid]
        lines.append("%s (%s), %.1f м²" % (ROOM_NAMES.get(rid, rid), rid, rooms[rid]["area"]))
        lines.append("   1 основной: %d   2 дополнительный: %d   3 декоративный: %d   заполняющий: %d"
                     % (s[1], s[2], s[3], s["fill"]))
        for r, label, steps, auto in switches:
            if r == rid:
                lines.append("   выключатель %s: клавиши %s -> ВСЁ ВКЛ -> ВСЁ ВЫКЛ%s"
                             % (label, steps, "   [ВРЕМЕННЫЙ — переставьте на место]" if auto else ""))
    lines.append("")
    lines.append("Поменять сценарий светильника: выделите его -> JK3D -> Свет: сценарий 1/2/3.")
    lines.append("Поменять клавиши выключателя: выделите JK3D_Switch_… -> JK3D -> Клавиши, или поле Steps в Details.")
    return "\n".join(lines)


def report(quiet=False):
    rooms = _rooms()
    stats = {rid: {1: 0, 2: 0, 3: 0, "fill": 0} for rid in rooms}
    sw = []
    for a in _actors():
        tags = [str(t) for t in a.tags]
        for rid in rooms:
            if "JK3D_" + rid in tags:
                if "JK3D_FILL" in tags:
                    stats[rid]["fill"] += 1
                for s in _scenarios(a):
                    stats[rid][s] += 1
        if a.get_actor_label().startswith("JK3D_Switch_"):
            sw.append((str(a.get_editor_property("RoomId")), a.get_actor_label(), str(a.get_editor_property("Steps")),
                       "JK3D_PLACEHOLDER" in tags))
    text = _report_text(rooms, stats, sw)
    _write(REPORT, text)
    if not quiet:
        unreal.EditorDialog.show_message("JK3D Свет — отчёт", text[:1800], unreal.AppMsgType.OK)
    return text


def open_template():
    if os.path.exists(TEMPLATE):
        os.startfile(TEMPLATE)
    else:
        unreal.EditorDialog.show_message("JK3D Свет", "Нет файла шаблона: " + TEMPLATE, unreal.AppMsgType.OK)


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ------------------------------------------------------------------ editor menu
def register_menu():
    menus = unreal.ToolMenus.get()
    main = menus.find_menu("LevelEditor.MainMenu")
    if main is None:
        return
    sub = main.add_sub_menu("JK3D", "JK3D", "JK3DMenu", "JK3D", "Инструменты JK3DStudio")
    def entry(name, label, cmd, section="Свет"):
        e = unreal.ToolMenuEntry(name=name, type=unreal.MultiBlockType.MENU_ENTRY)
        e.set_label(label)
        e.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, "",
                             "import importlib, jk3d_lighting as L; importlib.reload(L); " + cmd)
        sub.add_menu_entry(section, e)
    sub.add_section("Свет", "Освещение: сценарии и выключатели")
    entry("JK3D_Scan", "Свет: найти комнаты, светильники и выключатели", "L.scan()")
    entry("JK3D_SC1", "Свет: выделенным — сценарий 1 (основной)", "L.assign_selected(1)")
    entry("JK3D_SC2", "Свет: выделенным — сценарий 2 (дополнительный: бра, торшер)", "L.assign_selected(2)")
    entry("JK3D_SC3", "Свет: выделенным — сценарий 3 (декоративный: подсветка)", "L.assign_selected(3)")
    entry("JK3D_SC0", "Свет: выделенным — убрать из сценариев", "L.assign_selected(0)")
    for k in (1, 2, 3):
        entry("JK3D_ADD%d" % k, "Свет: выделенным — ДОБАВИТЬ сценарий %d (не стирая другие)" % k, "L.assign_selected(%d, add=True)" % k)
    for st in ("1", "1,2", "1,2,3", "1,3", "2", "2,3", "3"):
        entry("JK3D_K" + st.replace(",", ""), "Выключатель: клавиши %s (+ всё вкл / всё выкл)" % st, "L.set_switch_steps('%s')" % st, "Выключатели")
    entry("JK3D_AddSw", "Выключатель: добавить у выделенного объекта (клавиша 2)", "L.add_switch_at_selected('2')", "Выключатели")
    entry("JK3D_Report", "Отчёт по освещению", "L.report()", "Справка")
    entry("JK3D_Template", "Открыть шаблон для дизайнера", "L.open_template()", "Справка")
    menus.refresh_all_widgets()
