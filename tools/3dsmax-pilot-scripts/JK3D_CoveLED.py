# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «LED-лента по периметру потолка» (v0.7)
#  ОДИН прямоугольный источник (Rect Light) на каждый прямой участок
#  стены: длина = длина участка, толщина 2 см -> сплошная полоса света,
#  без точек. Светящаяся полоска — тоже одна на участок.
#  • удаляет FILL_…, старые LEDSTRIP_/LEDGLOW_
#  • стены находятся лучами; где под потолком шкаф — участок прерывается
#  • метки JK3D_Light + Room_<КОМНАТА>  (пульт L и 4/5/6)
#  Отмена: Ctrl+Z.
# =====================================================================
import unreal

ROOMS     = ("KITCHENHALL", "BEDROOM", "LIVING", "BATH")
LM_PER_M  = 300.0
TEMP_K    = 3000.0
WALL_GAP  = 2.0       # светящаяся линия от стены, см
CEIL_GAP  = 3.0       # под потолком, см
STEP      = 10.0      # шаг поиска стены, см
MIN_RUN   = 40.0      # короче — не ставим

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
EAL = unreal.EditorAssetLibrary
ML = unreal.MathLibrary
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
try:
    TT = unreal.TraceTypeQuery.ECC_VISIBILITY
except Exception:
    TT = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
cube = EAL.load_asset("/Engine/BasicShapes/Cube")
glow = EAL.load_asset("/Game/JK3D/Materials/M_JK3D_LampGlow")


def trace(a, b):
    try:
        r = unreal.SystemLibrary.line_trace_single(world, a, b, TT, True, [],
                                                    unreal.DrawDebugTrace.NONE, True)
        hr = r[1] if isinstance(r, tuple) else r
        t = hr.to_tuple()
        if not t[0]:
            return None
        v = [x for x in t if isinstance(x, unreal.Vector)]
        return v[1] if len(v) > 1 else v[0]
    except Exception:
        return None


def trace_actor(a, b, ignore=()):
    try:
        r = unreal.SystemLibrary.line_trace_single(world, a, b, TT, True, list(ignore),
                                                    unreal.DrawDebugTrace.NONE, True)
        hr = r[1] if isinstance(r, tuple) else r
        t = hr.to_tuple()
        if not t[0]:
            return None, None
        v = [x for x in t if isinstance(x, unreal.Vector)]
        act = next((x for x in t if isinstance(x, unreal.Actor)), None)
        return (v[1] if len(v) > 1 else v[0]), act
    except Exception:
        return None, None


def ceiling_above(x, y, z_from, z_to):
    """потолок = первая БОЛЬШАЯ поверхность сверху (кондиционер, полка — пропускаются)"""
    ign, z = [], z_from
    for _ in range(6):
        h, act = trace_actor(unreal.Vector(x, y, z), unreal.Vector(x, y, z_to), ign)
        if h is None:
            return None
        if act is None:
            return h.z
        o, e = act.get_actor_bounds(False)
        if e.x > 80 and e.y > 80:
            return h.z
        ign.append(act)
    return None


def sp(o, k, v):
    try:
        o.set_editor_property(k, v)
    except Exception:
        pass


def make_strip(room, idx, a, b, d, z):
    """a, b — концы участка (у стены), d — направление К стене"""
    mid = unreal.Vector((a.x + b.x) / 2, (a.y + b.y) / 2, z)
    length = ((b.x - a.x) ** 2 + (b.y - a.y) ** 2) ** 0.5
    along = unreal.Vector((b.x - a.x) / length, (b.y - a.y) / length, 0)
    down = unreal.Vector(0, 0, -1)
    rot = ML.make_rot_from_xy(down, along)          # X = вниз, Y = вдоль стены
    r = EAS.spawn_actor_from_class(unreal.RectLight, mid, rot)
    c = r.rect_light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    sp(c, "intensity_units", unreal.LightUnits.LUMENS)
    c.set_intensity(LM_PER_M * length / 100.0)
    for fn, v in (("set_source_width", length), ("set_source_height", 2.0),
                  ("set_barn_door_angle", 88.0), ("set_barn_door_length", 0.0)):
        try:
            getattr(c, fn)(v)
        except Exception:
            sp(c, fn[4:], v)
    try:
        got = float(c.get_editor_property("source_width"))
    except Exception:
        got = -1
    CHECK.append((round(length), round(got)))
    sp(c, "use_temperature", True)
    c.set_temperature(TEMP_K)
    sp(c, "attenuation_radius", 400.0)
    c.set_cast_shadows(False)
    tag = "%s_%02d" % (room, idx)
    r.set_actor_label("LEDSTRIP_" + tag)
    r.tags = [unreal.Name("JK3D_Light"), unreal.Name("Room_" + room)]
    # светящаяся полоска — одна на участок
    g = EAS.spawn_actor_from_object(cube, unreal.Vector(mid.x, mid.y, z + 1.0),
                                    ML.make_rot_from_x(along))
    g.set_actor_scale3d(unreal.Vector(length / 100.0, 0.012, 0.008))
    sm = g.static_mesh_component
    if glow:
        sm.set_material(0, glow)
    sm.set_collision_profile_name("NoCollision")
    sp(sm, "cast_shadow", False)
    sp(sm, "can_ever_affect_navigation", False)
    g.set_actor_label("LEDGLOW_" + tag)
    g.tags = [unreal.Name("JK3D_Glow"), unreal.Name("JK3D_Near")]
    g.attach_to_actor(r, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                      unreal.AttachmentRule.KEEP_WORLD, False)
    return length


report = []
CHECK = []
with unreal.ScopedEditorTransaction("JK3D: LED по периметру v0.3"):
    for a in list(EAS.get_all_level_actors()):
        if a.get_actor_label().startswith(("FILL_", "LEDSTRIP_", "LEDGLOW_")):
            EAS.destroy_actor(a)
    actors = EAS.get_all_level_actors()

    for room in ROOMS:
        fl = next((a for a in actors if a.get_actor_label().upper() == "ROOM_%s_FLOOR" % room), None)
        if not fl:
            report.append("[!] нет пола ROOM_%s_FLOOR" % room)
            continue
        o, e = fl.get_actor_bounds(False)
        x0, x1, y0, y1 = o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y
        floor_z = o.z + e.z
        my_area = e.x * e.y
        # полы других (меньших) комнат внутри габарита этой — там ленты не ставим
        others = []
        for fa in actors:
            u = fa.get_actor_label().upper()
            if u.startswith("ROOM_") and "_FLOOR" in u and fa != fl:
                fo, fe = fa.get_actor_bounds(False)
                if fe.x * fe.y < my_area:
                    others.append((fo.x - fe.x - 15, fo.x + fe.x + 15, fo.y - fe.y - 15, fo.y + fe.y + 15))
        spots = [s for s in actors if isinstance(s, unreal.SpotLight)
                 and x0 <= s.get_actor_location().x <= x1 and y0 <= s.get_actor_location().y <= y1]
        ceil = (max(s.get_actor_location().z for s in spots) + 2.0) if spots else floor_z + 270
        z = ceil - CEIL_GAP

        # 4 направления к стенам; вдоль каждой стороны — проход с шагом STEP
        dirs = []
        n = int((x1 - x0) // STEP)
        dirs.append((unreal.Vector(0, -1, 0), [unreal.Vector(x0 + (i + .5) * STEP, o.y, z) for i in range(n)]))
        dirs.append((unreal.Vector(0, 1, 0), [unreal.Vector(x0 + (i + .5) * STEP, o.y, z) for i in range(n)]))
        n = int((y1 - y0) // STEP)
        dirs.append((unreal.Vector(-1, 0, 0), [unreal.Vector(o.x, y0 + (i + .5) * STEP, z) for i in range(n)]))
        dirs.append((unreal.Vector(1, 0, 0), [unreal.Vector(o.x, y0 + (i + .5) * STEP, z) for i in range(n)]))

        idx, total = 0, 0.0
        for d, starts in dirs:
            run = []                                   # текущий непрерывный участок
            pts = []
            for st in starts:
                w, wact = trace_actor(st, unreal.Vector(st.x + d.x * 1500, st.y + d.y * 1500, st.z))
                ok, p = False, None
                if w is not None and wact is not None:
                    wo, we = wact.get_actor_bounds(False)
                    if max(we.x, we.y) * 2 < 150 and we.z * 2 < 150:
                        w = None                       # мелкий предмет (кондиционер и т.п.), не стена
                if w is not None:
                    p = unreal.Vector(w.x - d.x * WALL_GAP, w.y - d.y * WALL_GAP, st.z)
                    inside = x0 - 30 <= p.x <= x1 + 30 and y0 - 30 <= p.y <= y1 + 30
                    if any(a0 <= p.x <= a1 and b0 <= p.y <= b1 for a0, a1, b0, b1 in others):
                        inside = False                 # это уже другая комната (санузел и т.п.)
                    # потолок именно над этой точкой (разные уровни потолка)
                    up = ceiling_above(p.x, p.y, floor_z + 200, floor_z + 500)
                    lc = up if up is not None else ceil
                    p = unreal.Vector(p.x, p.y, lc - CEIL_GAP)
                    below = trace(unreal.Vector(p.x, p.y, p.z - 1), unreal.Vector(p.x, p.y, floor_z + 5))
                    free = below is None or below.z < lc - 40
                    if inside and free:
                        ok = True
                pts.append(p if ok else None)
            # разбить на прямые участки: одна и та же стена (расстояние до стены меняется < 3 см)
            for p in pts + [None]:
                if p is not None and run:
                    prev = run[-1]
                    depth_prev = prev.x * d.x + prev.y * d.y
                    depth = p.x * d.x + p.y * d.y
                    if abs(depth - depth_prev) > 3 or abs(p.z - prev.z) > 3:
                        p_break = True
                    else:
                        p_break = False
                else:
                    p_break = p is None
                if p_break:
                    if len(run) * STEP >= MIN_RUN:
                        a_, b_ = run[0], run[-1]
                        z = min(q.z for q in run)
                        # продлить концы на полшага
                        L = ((b_.x - a_.x) ** 2 + (b_.y - a_.y) ** 2) ** 0.5 or 1
                        ux, uy = (b_.x - a_.x) / L, (b_.y - a_.y) / L
                        a_ = unreal.Vector(a_.x - ux * STEP / 2, a_.y - uy * STEP / 2, z)
                        b_ = unreal.Vector(b_.x + ux * STEP / 2, b_.y + uy * STEP / 2, z)
                        # дотянуть концы до соседней стены (стыковка в углах)
                        h = trace(a_, unreal.Vector(a_.x - ux * 60, a_.y - uy * 60, z))
                        if h is not None:
                            a_ = unreal.Vector(h.x + ux * WALL_GAP, h.y + uy * WALL_GAP, z)
                        h = trace(b_, unreal.Vector(b_.x + ux * 60, b_.y + uy * 60, z))
                        if h is not None:
                            b_ = unreal.Vector(h.x - ux * WALL_GAP, h.y - uy * WALL_GAP, z)
                        idx += 1
                        total += make_strip(room, idx, a_, b_, d, z)
                    run = [p] if p is not None else []
                else:
                    run.append(p)
        report.append("%s: участков %d, всего %.1f м ленты" % (room, idx, total / 100))

bad = [c for c in CHECK if abs(c[0] - c[1]) > 2]
report.append("Проверка длины источников: %s" % (
    "ВСЕ ОК (%d)" % len(CHECK) if not bad else "[!] не применилась у %d: нужно %s, стало %s"
    % (len(bad), bad[0][0], bad[0][1])))
msg = ("Лента = один прямой источник на каждый участок стены (без точек)\n" + "\n".join(report) +
       "\n\n%d лм/м, %d K. Лишний участок: Outliner → LEDSTRIP_… → Delete\nСохраните: Ctrl+Shift+S"
       % (LM_PER_M, TEMP_K))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — LED по периметру", msg, unreal.AppMsgType.OK)
