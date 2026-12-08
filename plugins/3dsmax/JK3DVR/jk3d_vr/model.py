# -*- coding: utf-8 -*-
"""Файл настроек проекта <сцена>.jk3d.json — общий «язык» между 3ds Max и Unreal.

3ds Max (плагин JK3DVR) заполняет его по сцене, дизайнер правит в панели,
Unreal (JK3D Prepare VR) читает и применяет при сборке VR-программы."""
import json
import os
import time

SCHEMA_VERSION = 2

ROOM_NAMES = {
    "LIVING": ("гостиная", "living room"), "KITCHENHALL": ("кухня-прихожая", "kitchen and entrance hall"),
    "KITCHEN": ("кухня", "kitchen"), "HALL": ("прихожая", "entrance hall"), "BEDROOM": ("спальня", "bedroom"),
    "BATH": ("санузел", "bathroom"), "WC": ("туалет", "toilet"), "BALCONY": ("балкон", "balcony"),
    "KIDS": ("детская", "children's room"), "OFFICE": ("кабинет", "study"), "CORRIDOR": ("коридор", "corridor"),
    "DINING": ("столовая", "dining room"),
}
ENTRANCE_ROOMS = ["HALL", "KITCHENHALL", "CORRIDOR", "KITCHEN", "LIVING"]

# языки: код, название, голос Windows для озвучки. Новый язык добавляется строкой в панели.
DEFAULT_LANGUAGES = [
    {"code": "ru", "name": "Русский", "voice": "Microsoft Irina Desktop"},
    {"code": "en", "name": "English", "voice": "Microsoft Zira Desktop"},
]

# виды открывания (ключ, подпись) — общие для дверей, окон, перегородок и мебели
OPEN_KINDS = [("swing", "распашная"), ("slide", "раздвижная"), ("fold", "складная (гармошка)"),
              ("lift", "подъём вверх"), ("drop", "опускание вниз"), ("pull", "выдвижная (ящик)"),
              ("anim", "анимация из 3ds Max")]
OPEN_CATEGORIES = [("door", "дверь"), ("window", "окно"), ("partition", "стеклянная перегородка"),
                   ("furniture", "мебель (фасад, ящик)")]

# время суток по умолчанию; час можно поставить любой, сценариев — сколько нужно
DEFAULT_DAYTIMES = [
    {"id": "morning", "name_ru": "Утро", "name_en": "Morning", "hour": 8.0},
    {"id": "day", "name_ru": "День", "name_en": "Day", "hour": 13.0},
    {"id": "evening", "name_ru": "Вечер", "name_en": "Evening", "hour": 19.0},
    {"id": "night", "name_ru": "Ночь", "name_en": "Night", "hour": 22.0},
]

# паспорт: ключ, подпись RU, подпись EN, обязательное, считается автоматически
PASSPORT_FIELDS = [
    ("total_area", "Общая площадь, м²", "Total area, m²", True, True),
    ("rooms_count", "Количество комнат", "Number of rooms", True, True),
    ("ceiling", "Высота потолков, м", "Ceiling height, m", True, True),
    ("floor", "Этаж / этажность дома", "Floor / storeys", True, False),
    ("orientation", "Окна выходят на (сторона света)", "Windows face", True, False),
    ("bathrooms", "Санузлы", "Bathrooms", False, True),
    ("balcony", "Балкон / лоджия", "Balcony / loggia", False, True),
    ("beams", "Ригели, балки (размер)", "Beams (size)", False, False),
    ("complex", "ЖК / адрес", "Residential complex / address", False, False),
    ("walls", "Материал стен", "Wall material", False, False),
    ("heating", "Отопление", "Heating", False, False),
    ("style", "Стиль интерьера", "Interior style", False, False),
    ("year", "Год сдачи дома", "Year built", False, False),
]


def default_names(rid):
    return ROOM_NAMES.get(rid.upper(), (rid.lower(), rid.lower()))


def new_passport():
    return {"fields": [{"key": k, "label_ru": ru, "label_en": en, "required": req, "auto": auto, "value": ""}
                       for k, ru, en, req, auto in PASSPORT_FIELDS],
            "strengths": {}, "notes": "", "approved": False, "approved_at": ""}


def new_project(name):
    return {
        "schema": SCHEMA_VERSION,
        "project_name": name,
        "created": time.strftime("%Y-%m-%d %H:%M"),
        "units": "cm",
        "languages": [dict(x) for x in DEFAULT_LANGUAGES],
        "language": "ru",                      # язык показа по умолчанию
        "rooms": [],        # [{id, floor_node, name_<lang>, area_m2, size_m, ceiling_m, entrance, walkable}]
        "lights": [],       # [{node, room, class, scenarios:[1,2,3]}]
        "glows": [],        # [{node, room, scenarios:[3]}] — светящаяся геометрия подсветки
        "lighting": {
            "daytimes": [dict(x) for x in DEFAULT_DAYTIMES],
            "rooms": {},    # {ROOM: {"kelvin": 3000, "brightness": 100}}
            "default_kelvin": 3000,
        },
        "switches": [],     # [{node, room, keys:1..4, dimmer, k1..k4: "1"|"2"|"3"|"all"|""}]
        "openings": [],     # [{node, room, category, kind, side, dir, angle, travel_cm, enabled, parent}]
        "appliances": [],   # [{node, room}] — никогда не скрывать вместе со светом
        "zones": [],        # [{node, room, type: walk|block}] — ручные зоны ходьбы
        "variants": [],     # [{id: A|B|C, name_<lang>, nodes:[...]}]
        "viewer": {"eye_height_cm": 165, "use_real_height": True, "start_room": "", "start_node": "",
                   "start_yaw": 0},
        "window_view": {"mode": "none", "image": "", "floor": 1, "rotation": 0},   # none | panorama
        "warnings": [],
        "passport": new_passport(),
        "guide": {"greeting": {}, "texts": {}},       # greeting: {lang: text}; texts: {ROOM: {lang: text}}
        "build": {"mode": "both", "output_dir": "", "materials_folder": True},
    }


def languages(d):
    return [l["code"] for l in d.get("languages") or DEFAULT_LANGUAGES]


def migrate(d):
    """Файлы первой версии (двери в doors, паспорт strengths_ru/en) переводим в схему 2."""
    base = new_project(d.get("project_name", "JK3D_Project"))
    for k, v in base.items():
        d.setdefault(k, v)
    if d.get("doors") and not d.get("openings"):
        for o in d.pop("doors"):
            for k, v in (("category", "door"), ("kind", "swing"), ("side", ""), ("dir", ""), ("angle", 90),
                         ("travel_cm", 0), ("enabled", True), ("parent", ""), ("room", "")):
                o.setdefault(k, v)
            d["openings"].append(o)
    d.pop("doors", None)
    p = d["passport"]
    if "fields" not in p:
        np_ = new_passport()
        np_["strengths"] = {"ru": p.get("strengths_ru", []), "en": p.get("strengths_en", [])}
        np_["notes"] = p.get("notes", "")
        d["passport"] = np_
    for k in ("lighting", "viewer", "window_view", "build"):
        for kk, vv in base[k].items():
            d[k].setdefault(kk, vv)
    for r in d["rooms"]:
        r.setdefault("walkable", True)
    d["schema"] = SCHEMA_VERSION
    return d


def path_for_max(max_path):
    """Настройки лежат рядом с .max: Квартира.max -> Квартира.jk3d.json"""
    base, _ = os.path.splitext(max_path)
    return base + ".jk3d.json"


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return migrate(data)


def save(data, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path


def fill_passport_auto(d):
    """Автоматические поля паспорта считаются из комнат; ручные значения дизайнера не трогаем."""
    rooms = d.get("rooms", [])
    living = [r for r in rooms if r["id"] not in ("HALL", "CORRIDOR", "BATH", "WC", "BALCONY", "KITCHEN", "KITCHENHALL")]
    ceil = sorted({r["ceiling_m"] for r in rooms if r.get("ceiling_m")})
    auto = {
        "total_area": "%.1f" % sum(r.get("area_m2") or 0 for r in rooms) if rooms else "",
        "rooms_count": str(len(living)) if rooms else "",
        "ceiling": ("%.2f" % ceil[0] if len(ceil) == 1 else "%.2f–%.2f" % (ceil[0], ceil[-1])) if ceil else "",
        "bathrooms": str(sum(1 for r in rooms if r["id"] in ("BATH", "WC"))) if rooms else "",
        "balcony": ("есть" if any(r["id"] == "BALCONY" for r in rooms) else "нет") if rooms else "",
    }
    for f in d["passport"]["fields"]:
        if f["auto"] and not f.get("value") and auto.get(f["key"]):
            f["value"] = auto[f["key"]]


def passport_problems(d):
    p = d["passport"]
    miss = [f["label_ru"] for f in p["fields"] if f["required"] and not str(f.get("value", "")).strip()]
    out = []
    if miss:
        out.append("Паспорт: не заполнены обязательные поля — " + ", ".join(miss) + ".")
    if not p.get("approved"):
        out.append("Паспорт не утверждён (вкладка «Паспорт», кнопка «Утвердить паспорт»).")
    return out


def merge_scan(old, scan):
    """Новое сканирование + ручные правки дизайнера: правки по тем же объектам сохраняются."""
    if not old:
        return scan
    out = dict(scan)
    for key, keyf in (("rooms", "id"), ("lights", "node"), ("glows", "node"), ("openings", "node"),
                      ("appliances", "node"), ("switches", "node"), ("zones", "node"), ("variants", "id")):
        prev = {it[keyf]: it for it in old.get(key, [])}
        merged = []
        for it in scan.get(key, []):
            p = prev.get(it[keyf])
            if p:
                keep = dict(it)
                for k, v in p.items():
                    if k not in ("area_m2", "size_m", "bbox", "nodes") and v not in (None, "", []):
                        keep[k] = v                       # ручное значение важнее автоматического
                if key == "variants":
                    keep["nodes"] = sorted(set(it.get("nodes", [])) | set(p.get("nodes", [])))
                merged.append(keep)
            else:
                merged.append(it)
        # объекты, которые дизайнер добавил вручную (manual=True), сохраняем даже если скан их не нашёл
        found = {it[keyf] for it in merged}
        merged += [p for k, p in prev.items() if p.get("manual") and k not in found]
        out[key] = merged
    for k in ("passport", "guide", "build", "language", "languages", "project_name", "lighting", "viewer",
              "window_view"):
        if old.get(k):
            out[k] = old[k]
    known = {r["id"] for r in out["rooms"]}
    for rid in known:
        out["lighting"]["rooms"].setdefault(rid, {"kelvin": out["lighting"].get("default_kelvin", 3000),
                                                  "brightness": 100})
    fill_passport_auto(out)
    return out
