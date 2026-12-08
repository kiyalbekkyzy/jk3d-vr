# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Почему пропала зелёная зона» (диагностика)
#  Ничего не меняет. По каждому полу ROOM_*_FLOOR берёт 7x7 точек и
#  смотрит сверху вниз (до 2 м над полом), что стоит над полом и
#  мешает навигации (ниже 144 см = рост «агента»).
#  Показывает список объектов-«виновников» по комнатам.
# =====================================================================
import unreal

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
OBJ = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]
N = 7

A = EAS.get_all_level_actors()
floors = [a for a in A if a.get_actor_label().upper().startswith("ROOM_") and "_FLOOR" in a.get_actor_label().upper()]
nav = [a for a in A if isinstance(a, unreal.NavMeshBoundsVolume)]
rep = ["NavMeshBoundsVolume: %d" % len(nav)]
for v in nav:
    o, e = v.get_actor_bounds(False)
    rep.append("   центр z=%d, низ z=%d, верх z=%d" % (o.z, o.z - e.z, o.z + e.z))


def hits(start, end):
    try:
        r = unreal.SystemLibrary.line_trace_multi_for_objects(
            world, start, end, OBJ, True, [], unreal.DrawDebugTrace.NONE, True)
    except Exception as ex:
        return []
    arr = r[1] if isinstance(r, tuple) else r
    out = []
    for h in arr or []:
        t = h.to_tuple()
        vec = [x for x in t if isinstance(x, unreal.Vector)]
        act = next((x for x in t if isinstance(x, unreal.Actor)), None)
        if act and vec:
            out.append((act, vec[1] if len(vec) > 1 else vec[0]))
    return out


for f in floors:
    o, e = f.get_actor_bounds(False)
    fz = o.z + e.z
    blockers, free, nofloor = {}, 0, 0
    for i in range(N):
        for j in range(N):
            x = o.x - e.x + (i + 0.5) * 2 * e.x / N
            y = o.y - e.y + (j + 0.5) * 2 * e.y / N
            hs = hits(unreal.Vector(x, y, fz + 200), unreal.Vector(x, y, fz - 10))
            above = [(a, p) for a, p in hs if a != f and p.z > fz + 3 and p.z < fz + 144]
            if above:
                a, p = above[0]
                k = a.get_actor_label()
                if k not in blockers:
                    blockers[k] = [0, round(p.z - fz)]
                blockers[k][0] += 1
            elif any(a == f for a, p in hs):
                free += 1
            else:
                nofloor += 1
    rep.append("")
    rep.append("%s: свободно %d из %d, пол не найден %d" % (f.get_actor_label(), free, N * N, nofloor))
    for k, (c, h) in sorted(blockers.items(), key=lambda x: -x[1][0])[:6]:
        rep.append("   мешает: %s — %d точек, высота %d см" % (k, c, h))

msg = "\n".join(rep)
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Диагностика навигации", msg, unreal.AppMsgType.OK)
