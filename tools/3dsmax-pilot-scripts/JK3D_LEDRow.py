# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Лента = частый ряд мягких источников» (v0.1)
#  VR-проект работает в Forward Shading: длинный Rect Light там светит
#  как точка. Поэтому каждый LEDSTRIP_ заменяется рядом маленьких
#  Spot Light вниз: шаг STEP см, отступ от стены GAP см (STEP <= GAP ->
#  на стене сплошная полоса). Светящаяся линия LEDGLOW_ остаётся.
#  Метки JK3D_Light + Room_  -> пульт L и 4/5/6 работают.
#  Повторный запуск безопасен. Отмена: Ctrl+Z.
# =====================================================================
import unreal

STEP      = 20.0     # шаг между источниками, см
GAP       = 20.0     # источники от стены, см
STRIP_GAP = 2.0      # светящаяся полоска от стены, см
LM_PER_M  = 350.0
END_IN    = 15.0     # отступ ряда от концов участка, см
CONE      = 80.0
TEMP_K    = 3000.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
try:
    TT = unreal.TraceTypeQuery.ECC_VISIBILITY
except Exception:
    TT = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1


def hit_dist(a, d, ignore):
    b = unreal.Vector(a.x + d.x * 60, a.y + d.y * 60, a.z)
    try:
        r = unreal.SystemLibrary.line_trace_single(world, a, b, TT, True, ignore,
                                                    unreal.DrawDebugTrace.NONE, True)
        hr = r[1] if isinstance(r, tuple) else r
        t = hr.to_tuple()
        if not t[0]:
            return 1e9
        v = [x for x in t if isinstance(x, unreal.Vector)]
        p = v[1] if len(v) > 1 else v[0]
        return ((p.x - a.x) ** 2 + (p.y - a.y) ** 2) ** 0.5
    except Exception:
        return 1e9


def sp(o, k, v):
    try:
        o.set_editor_property(k, v)
    except Exception:
        pass


made, strips = 0, 0
with unreal.ScopedEditorTransaction("JK3D: лента рядом источников"):
    for a in list(EAS.get_all_level_actors()):
        if a.get_actor_label().startswith("LEDSPOT_"):
            EAS.destroy_actor(a)
    all_a = list(EAS.get_all_level_actors())
    strips_by = {x.get_actor_label()[9:]: x for x in all_a if x.get_actor_label().startswith("LEDSTRIP_")}
    for g in all_a:
        gl = g.get_actor_label()
        if not gl.startswith("LEDGLOW_"):
            continue
        tag = gl[8:]
        r = strips_by.get(tag)
        room = tag.rsplit("_", 1)[0]
        tags = list(r.tags) if r else [unreal.Name("JK3D_Light"), unreal.Name("Room_" + room)]
        if g.get_attach_parent_actor():
            g.detach_from_actor(unreal.DetachmentRule.KEEP_WORLD, unreal.DetachmentRule.KEEP_WORLD,
                                unreal.DetachmentRule.KEEP_WORLD)
        length = g.get_actor_scale3d().x * 100.0
        al = g.get_actor_forward_vector()
        al = unreal.Vector(al.x, al.y, 0)
        c = g.get_actor_location()
        z = (r.get_actor_location().z if r else c.z - 1.0) - 1.0
        ign = [g] + ([r] if r else [])
        n1 = unreal.Vector(-al.y, al.x, 0)
        n2 = unreal.Vector(al.y, -al.x, 0)
        st = unreal.Vector(c.x, c.y, z - 5)
        to_wall = n1 if hit_dist(st, n1, ign) < hit_dist(st, n2, ign) else n2
        near = "JK3D_Near" in [str(t) for t in g.tags]
        cur = STRIP_GAP if near else 8.0           # где полоска стоит сейчас
        shift = GAP - cur
        if not near:                                # придвинуть полоску к стене
            mv = cur - STRIP_GAP
            g.add_actor_world_offset(unreal.Vector(to_wall.x * mv, to_wall.y * mv, 0), False, True)
        # ряд не доходит до концов на END_IN: в углах два ряда не складываются в пятно
        run_len = max(length - 2 * END_IN, 0.0)
        n = max(1, int(run_len // STEP) + 1)
        lm = LM_PER_M * length / 100.0 / n
        for i in range(n):
            t = 0.0 if n == 1 else -run_len / 2 + run_len * i / (n - 1)
            p = unreal.Vector(c.x + al.x * t - to_wall.x * shift, c.y + al.y * t - to_wall.y * shift, z)
            s = EAS.spawn_actor_from_class(unreal.SpotLight, p, unreal.Rotator(0, -90, 0))
            k = s.spot_light_component
            k.set_mobility(unreal.ComponentMobility.MOVABLE)
            sp(k, "intensity_units", unreal.LightUnits.LUMENS)
            k.set_intensity(lm)
            k.set_outer_cone_angle(CONE)
            k.set_inner_cone_angle(0.0)
            sp(k, "source_radius", 6.0)
            sp(k, "use_temperature", True)
            k.set_temperature(TEMP_K)
            sp(k, "attenuation_radius", 350.0)
            k.set_cast_shadows(False)
            s.set_actor_label("LEDSPOT_%s_%02d" % (tag, i + 1))
            s.tags = tags
            s.attach_to_actor(g, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                              unreal.AttachmentRule.KEEP_WORLD, False)
            made += 1
        g.tags = [unreal.Name("JK3D_Glow"), unreal.Name("JK3D_Near")]
        strips += 1
    for x in strips_by.values():          # старые прямоугольные источники — удалить
        EAS.destroy_actor(x)

msg = ("Лента переделана: участков %d, источников в ряду %d\n"
       "шаг %d см, отступ %d см, %d лм/м, %d K\n\n"
       "Ярче/слабее: LM_PER_M в начале файла\nСохраните: Ctrl+Shift+S"
       % (strips, made, STEP, GAP, LM_PER_M, TEMP_K))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Лента", msg, unreal.AppMsgType.OK)
