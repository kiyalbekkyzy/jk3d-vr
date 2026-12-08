# -*- coding: utf-8 -*-
"""Шаг 3. Двери: найти, определить тип (распашная / раздвижная) и сделать открываемыми курком.

Пешка находит дверь по тегу JK3D_Door (функция FindDoor). Тип и направление берутся из имени:
  MOV_DOOR_<КОМНАТА>_<№>[_SLIDE][_L|_R][_<угол>][_IN|_OUT]
  примеры: MOV_DOOR_BEDROOM_01_90_IN, MOV_DOOR_LIVING_02_SLIDE_L
Если в имени ничего не указано — распашная, 90°, ось по ближнему к стене краю (определяется по габаритам)."""
import re

import unreal

from . import common as C

RX_PARAMS = re.compile(r"_(SLIDE|L|R|IN|OUT|\d{2,3})(?=_|$)", re.I)


def parse(label):
    p = {"kind": "swing", "side": None, "angle": 90, "dir": None}
    for m in RX_PARAMS.finditer(label.upper()):
        t = m.group(1)
        if t == "SLIDE":
            p["kind"] = "slide"
        elif t in ("L", "R"):
            p["side"] = t
        elif t in ("IN", "OUT"):
            p["dir"] = t
        elif t.isdigit() and 30 <= int(t) <= 180:
            p["angle"] = int(t)
    return p


def run(rep):
    st = rep.step("Двери")
    doors = rep.data.get("doors") or []
    if not doors:
        C.Report.warn(st, "Двери не найдены. Назовите полотна в 3ds Max MOV_DOOR_<КОМНАТА>_<№> "
                          "(например MOV_DOOR_BEDROOM_01_90_IN) и повторите экспорт.")
        return st
    kinds = {"swing": 0, "slide": 0}
    for d in doors:
        p = parse(C.label(d))
        from . import settings as S
        sp = S.door_params(rep, C.label(d))
        if sp:
            p.update({k: sp[k] for k in ("kind", "side", "angle", "dir") if sp.get(k)})
        kinds[p["kind"]] += 1
        extra = ["JK3D_Door", "JK3D_Door_" + p["kind"].upper(), "JK3D_DoorAngle_%d" % p["angle"]]
        if p["side"]:
            extra.append("JK3D_DoorSide_" + p["side"])
        if p["dir"]:
            extra.append("JK3D_DoorDir_" + p["dir"])
        C.add_tags(d, extra)
        # дверь должна двигаться в игре
        for c in d.get_components_by_class(unreal.SceneComponent):
            try:
                c.set_mobility(unreal.ComponentMobility.MOVABLE)
            except Exception:
                pass
    C.Report.ok(st, "Дверей: %d (распашных %d, раздвижных %d) — открываются курком, если навести руку"
                % (len(doors), kinds["swing"], kinds["slide"]))
    no_params = [C.label(d) for d in doors if not RX_PARAMS.search(C.label(d))]
    if no_params:
        C.Report.warn(st, "У %d дверей в имени нет угла и направления — взяты по умолчанию (90°, наружу). "
                          "Проверьте в очках: %s" % (len(no_params), ", ".join(no_params[:6])))
    return st
