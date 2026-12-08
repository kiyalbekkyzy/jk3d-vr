# -*- coding: utf-8 -*-
"""Анализ сцены 3ds Max: комнаты, площади, высоты, свет, подсветка, выключатели, двери, техника.

Правила имён (можно не соблюдать полностью — всё правится в панели JK3D VR):
  ROOM_<КОМНАТА>_FLOOR            пол комнаты (по нему определяется комната)
  LIGHT_/LEDSPOT_/BOUNCE_ ...     светильники;  _S1 / _S12 / _S123 в конце — сценарии
  LED_/LEDGLOW_ ...               светящаяся геометрия подсветки
  DOOR_ WIN_ PART_ FRONT_ DRAWER_ (MOV_ в начале можно)   двери, окна, перегородки, фасады, ящики
      …_<КОМНАТА>_<№>[_L|_R][_IN|_OUT][_угол][_SLIDE|_FOLD|_LIFT|_DROP|_PULL|_ANIM]
  SWITCH_<КОМНАТА>_<№>[_K12][_DIM]   выключатели (_K12 — 2 клавиши: сценарии 1 и 2; _DIM — диммер)
  APPL_<КОМНАТА>_<имя>            техника (духовка, микроволновка…)
  ZONE_WALK_<имя> / ZONE_BLOCK_<имя>    своя зона ходьбы / запретная зона (плоскость или бокс)
  VAR_A_ / VAR_B_ / VAR_C_ …      варианты отделки
"""
import re

from pymxs import runtime as rt

from . import model

RX_FLOOR = re.compile(r"^ROOM_([A-Z0-9]+)_FLOOR", re.I)
RX_LIGHTNAME = re.compile(r"^(LIGHT|LEDSPOT|BOUNCE)_", re.I)
RX_GLOWNAME = re.compile(r"^(LEDGLOW|LED)_", re.I)
RX_OPEN = re.compile(r"^(?:MOV_)?(DOOR|WIN|PART|FRONT|DRAWER)_|^ДВЕР", re.I)
RX_SWITCH = re.compile(r"^SWITCH_", re.I)
RX_ZONE = re.compile(r"^ZONE_(WALK|BLOCK)_", re.I)
RX_VAR = re.compile(r"^VAR_([A-Z])_", re.I)
CATEGORY = {"DOOR": "door", "WIN": "window", "PART": "partition", "FRONT": "furniture", "DRAWER": "furniture"}
RX_APPL = re.compile(r"^APPL_", re.I)
RX_OLD = re.compile(r"^OLD_", re.I)
RX_SC = re.compile(r"_S([123]+)$", re.I)
RX_DOORP = re.compile(r"_(SLIDE|FOLD|LIFT|UP|DROP|DOWN|PULL|ANIM|L|R|IN|OUT|\d{2,3})(?=_|$)", re.I)

UNIT_CM = {"inches": 2.54, "feet": 30.48, "miles": 160934.4, "millimeters": 0.1,
           "centimeters": 1.0, "meters": 100.0, "kilometers": 100000.0}


def unit_to_cm():
    t = str(rt.units.SystemType).lower().replace("#", "")
    return UNIT_CM.get(t, 1.0) * float(rt.units.SystemScale)


def _bbox(node, k):
    a, b = node.min, node.max
    return (a.x * k, a.y * k, a.z * k), (b.x * k, b.y * k, b.z * k)


def _flat_area_m2(node, k):
    """Площадь граней пола, смотрящих вверх (точнее, чем габарит: Г-образные комнаты не завышаются)."""
    try:
        m = rt.snapshotAsMesh(node)
        area = 0.0
        for f in range(1, m.numfaces + 1):
            if rt.getFaceNormal(m, f).z > 0.9:
                area += rt.meshop.getFaceArea(m, f)
        rt.delete(m)
        return round(area * k * k / 1e4, 1)
    except Exception:
        return None


def _is_light(node):
    try:
        return rt.superClassOf(node) == rt.light
    except Exception:
        return False


def _has_light_mtl(node):
    def check(m):
        if m is None:
            return False
        c = str(rt.classOf(m))
        if "LightMtl" in c or "LightMaterial" in c:
            return True
        try:
            if c == "Multimaterial":
                return any(check(sm) for sm in m.materialList)
        except Exception:
            pass
        return False
    try:
        return check(node.material)
    except Exception:
        return False


def _is_geometry(node):
    try:
        return rt.superClassOf(node) == rt.GeometryClass
    except Exception:
        return False


def _door_params(name, dims_cm=(0, 0, 0)):
    """Вид открывания по имени. dims_cm — габарит (x, y, z) для хода по умолчанию."""
    up = name.upper()
    m = RX_OPEN.match(up)
    cat = CATEGORY.get(m.group(1), "door") if m and m.group(1) else "door"
    p = {"category": cat, "kind": "pull" if up.startswith(("DRAWER_", "MOV_DRAWER_")) else "swing",
         "side": "", "angle": 90, "dir": "", "travel_cm": 0}
    kinds = {"SLIDE": "slide", "FOLD": "fold", "LIFT": "lift", "UP": "lift", "DROP": "drop", "DOWN": "drop",
             "PULL": "pull", "ANIM": "anim"}
    for mm in RX_DOORP.finditer(up):
        t = mm.group(1)
        if t in kinds:
            p["kind"] = kinds[t]
        elif t in ("L", "R"):
            p["side"] = t
        elif t in ("IN", "OUT"):
            p["dir"] = t
        elif t.isdigit() and 30 <= int(t) <= 180:
            p["angle"] = int(t)
    if re.search("РАЗДВИЖ|SLIDING", up):
        p["kind"] = "slide"
    w, dpt, h = dims_cm
    if p["kind"] == "slide":
        p["travel_cm"] = int(round(max(w, dpt) * 0.95))
    elif p["kind"] == "pull":
        p["travel_cm"] = int(round(min(w, dpt) * 0.8)) or 40
    elif p["kind"] in ("lift", "drop"):
        p["travel_cm"] = int(round(h * 0.95))
    return p


_MS_ELEMS = r'''fn jk3dLeafWidth obj = (
  local m = snapshotAsMesh obj
  local nf = m.numfaces; local done = #{}; local best = 0.0
  local wide = (obj.max.x - obj.min.x) >= (obj.max.y - obj.min.y)
  for f = 1 to nf where not done[f] do (
    local el = meshop.getElementsUsingFace m #{f}
    done += el
    local vs = meshop.getVertsUsingFace m el
    local mn = 1e9; local mx = -1e9
    for v in vs do ( local p = getVert m v; local c = if wide then p.x else p.y; mn = amin mn c; mx = amax mx c )
    if mx - mn > best do best = mx - mn
  )
  delete m
  best
)'''
_ms_ready = False


def _frame_merged(node, k):
    """True, если в объекте кроме полотна есть коробка: объект заметно шире самой широкой своей части.
    Ручки по обе стороны дают толщину 10–19 см, но ширину не меняют — такие двери делить не нужно."""
    global _ms_ready
    try:
        if not _ms_ready:
            rt.execute(_MS_ELEMS)
            _ms_ready = True
        width = max(node.max.x - node.min.x, node.max.y - node.min.y)
        leaf = float(rt.jk3dLeafWidth(node))
        return (width - leaf) * k > 6.0
    except Exception:
        return False


def _has_anim(node):
    try:
        return bool(node.position.controller.keys.count or node.rotation.controller.keys.count)
    except Exception:
        return False


def scan(project_name=None):
    k = unit_to_cm()
    nodes = list(rt.objects)
    data = model.new_project(project_name or (rt.maxFileName.replace(".max", "") or "JK3D_Project"))
    warn = data["warnings"]

    # ---------- комнаты
    rooms = {}
    for n in nodes:
        m = RX_FLOOR.match(n.name)
        if m and _is_geometry(n):
            (x0, y0, z0), (x1, y1, z1) = _bbox(n, k)
            rid = m.group(1).upper()
            ru, en = model.default_names(rid)
            area = _flat_area_m2(n, k) or round((x1 - x0) * (y1 - y0) / 1e4, 1)
            rooms[rid] = {"id": rid, "floor_node": n.name, "name_ru": ru, "name_en": en, "walkable": True,
                          "area_m2": area, "size_m": [round((x1 - x0) / 100, 2), round((y1 - y0) / 100, 2)],
                          "ceiling_m": None, "entrance": False,
                          "bbox": [x0, y0, z0, x1, y1, z1]}
    if not rooms:
        warn.append("Не найдено ни одного пола ROOM_<КОМНАТА>_FLOOR. Выделите пол комнаты и нажмите "
                    "«Назначить пол комнаты» на вкладке «Комнаты».")
    for rid in model.ENTRANCE_ROOMS:
        if rid in rooms:
            rooms[rid]["entrance"] = True
            break

    def room_of(n):
        (x0, y0, _), (x1, y1, _) = _bbox(n, k)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hits = [r for r in rooms.values() if r["bbox"][0] - 5 <= cx <= r["bbox"][3] + 5
                and r["bbox"][1] - 5 <= cy <= r["bbox"][4] + 5]
        if not hits:
            return ""
        return min(hits, key=lambda r: (r["bbox"][3] - r["bbox"][0]) * (r["bbox"][4] - r["bbox"][1]))["id"]

    # ---------- объекты
    for n in nodes:
        name = n.name
        if RX_OLD.match(name) or RX_FLOOR.match(name):
            continue
        rid = room_of(n)
        if RX_APPL.match(name):
            data["appliances"].append({"node": name, "room": rid})
            continue
        if RX_SWITCH.match(name):
            up = name.upper()
            # как в jk3d_lighting: _K12 — две клавиши, первая ведёт сценарий 1, вторая — 2
            km = re.search(r"_K([1-3]{1,4})(?=_|$)", up)
            sw = {"node": name, "room": rid, "dimmer": "_DIM" in up}
            if km:
                digits = km.group(1)
                sw["keys"] = len(digits)
                for i in range(1, 5):
                    sw["k%d" % i] = digits[i - 1] if i <= len(digits) else ""
            else:
                sw.update({"keys": 1, "k1": "cycle", "k2": "", "k3": "", "k4": ""})
            data["switches"].append(sw)
            continue
        zm = RX_ZONE.match(name)
        if zm:
            data["zones"].append({"node": name, "room": rid, "type": zm.group(1).lower()})
            continue
        vm = RX_VAR.match(name)
        if vm:
            vid = vm.group(1).upper()
            var = next((v for v in data["variants"] if v["id"] == vid), None)
            if var is None:
                var = {"id": vid, "name_ru": "Вариант " + vid, "name_en": "Option " + vid, "nodes": []}
                data["variants"].append(var)
            var["nodes"].append(name)
            continue
        if RX_OPEN.search(name) and _is_geometry(n):
            (x0, y0, z0), (x1, y1, z1) = _bbox(n, k)
            dims = (x1 - x0, y1 - y0, z1 - z0)
            p = _door_params(name, dims)
            if _has_anim(n):
                p["kind"] = "anim"
            data["openings"].append(dict({"node": name, "room": rid, "enabled": True, "parent": ""}, **p))
            if p["category"] in ("door", "window") and p["kind"] in ("swing", "fold") and _frame_merged(n, k):
                warn.append("«%s»: полотно слито с коробкой (объект шире полотна). Выделите объект и нажмите "
                            "«Разделить на части» на вкладке «Открывание»." % name)
            continue
        if _is_light(n):
            sc = RX_SC.search(name)
            if sc:
                scen = sorted({int(c) for c in sc.group(1)})
            else:
                # высоко у потолка — основной свет (1), ниже — дополнительный (2), подсветка — 3
                (_, _, z0), (_, _, z1) = _bbox(n, k)
                floor = rooms[rid]["bbox"][2] if rid else 0.0
                scen = [1] if (z1 - floor) >= 220 else [2]
                if name.upper().startswith("LEDSPOT_"):
                    scen = [3]
            data["lights"].append({"node": name, "room": rid, "class": str(rt.classOf(n)), "scenarios": scen})
            if not rid:
                warn.append("Светильник «%s» не попадает ни в одну комнату." % name)
            continue
        if _is_geometry(n) and (RX_GLOWNAME.match(name) or _has_light_mtl(n)):
            (x0, y0, z0), (x1, y1, z1) = _bbox(n, k)
            dims = sorted([x1 - x0, y1 - y0, z1 - z0])
            if dims[0] > 16 and dims[1] > 30:   # объёмный: духовка с подсвеченным табло — тоже техника
                # объёмный предмет с именем LED_ — скорее всего не подсветка (так было с духовкой)
                data["appliances"].append({"node": name, "room": rid, "suggested": True})
                warn.append("«%s» назван как подсветка, но это объёмный предмет %d×%d×%d см — "
                            "предложен как техника. Проверьте на вкладке «Техника»."
                            % (name, x1 - x0, y1 - y0, z1 - z0))
                continue
            data["glows"].append({"node": name, "room": rid, "scenarios": [3]})

    # ---------- высота потолка: плоский объект над комнатой, покрывающий больше половины пола
    for r in rooms.values():
        x0, y0, fz, x1, y1, _ = r["bbox"]
        best = None
        for n in nodes:
            if n.name == r["floor_node"] or not _is_geometry(n):
                continue
            (a0, b0, c0), (a1, b1, c1) = _bbox(n, k)
            if c1 - c0 > 30:
                continue
            h = c0 - fz
            if not (200 <= h <= 450):
                continue
            ox = max(0.0, min(x1, a1) - max(x0, a0))
            oy = max(0.0, min(y1, b1) - max(y0, b0))
            if ox * oy >= 0.5 * (x1 - x0) * (y1 - y0) and (best is None or h < best):
                best = h
        r["ceiling_m"] = round(best / 100, 2) if best else None
        if not best:
            warn.append("Высота потолка в комнате %s не определена — впишите её на вкладке «Комнаты»." % r["id"])

    for r in rooms.values():
        if not any(l["room"] == r["id"] for l in data["lights"]):
            warn.append("В комнате %s нет ни одного светильника." % r["id"])
    if not any(o["category"] == "door" for o in data["openings"]):
        warn.append("Двери не найдены. Выделите полотно двери и нажмите «Добавить выделенные» на вкладке «Открывание».")
    for z in data["zones"]:
        if not z["room"]:
            warn.append("Зона «%s» лежит вне комнат." % z["node"])

    data["rooms"] = list(rooms.values())
    for r in data["rooms"]:
        data["lighting"]["rooms"][r["id"]] = {"kelvin": data["lighting"]["default_kelvin"], "brightness": 100}
    try:
        from . import export
        for f in export.missing_textures()[:20]:
            warn.append("Текстура не найдена: %s" % f)
    except Exception:
        pass
    model.fill_passport_auto(data)
    return data


def split_parts(name):
    """Делит объект на части по элементам сетки: полотно, коробка, ручка станут отдельными объектами
    <имя>_P1, _P2… Возвращает имена новых объектов (исходный объект становится _P1)."""
    n = rt.getNodeByName(name)
    if n is None:
        return []
    rt.convertToPoly(n)
    parts = []
    i = 1
    while True:
        faces = rt.polyop.getNumFaces(n)
        if faces == 0:
            break
        elem = rt.polyop.getElementsUsingFace(n, rt.execute("#{1}"))
        if int(elem.numberSet) >= int(faces):
            break
        nm = "%s_P%d" % (name, i + 1)
        rt.polyop.detachFaces(n, elem, asNode=True, name=nm)
        new = rt.getNodeByName(nm)
        if new is not None:
            rt.CenterPivot(new)
            parts.append(nm)
        i += 1
        if i > 50:
            break
    n.name = name + "_P1"
    rt.CenterPivot(n)
    return [n.name] + parts


def select_node(name):
    n = rt.getNodeByName(name)
    if n:
        rt.select(n)
        rt.execute("max zoomext sel")
    return n is not None
