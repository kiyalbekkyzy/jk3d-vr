# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Встроенные споты по-настоящему» (v0.1)
#  Для каждого спота LIGHT_… (маленький источник из Corona):
#   • луч вверх находит поверхность потолка / линзы над спотом
#   • ставится Spot Light Unreal: на CEIL_GAP см ниже потолка, конус вниз
#   • светящаяся линза-диск ровно на поверхности потолка
#   • старый источник: выключен, имя OLD_…, метка JK3D_Old
#   • новый получает старое имя и метки (пульт F5–F7 и L работает)
#  Ленты и панели не трогаются. Отмена: Ctrl+Z.
# =====================================================================
import unreal

SPOT_LM    = 500.0
OUTER_DEG  = 50.0
INNER_DEG  = 22.0
TEMP_K     = 4000.0
ATT_CM     = 450.0
CEIL_GAP   = 2.0       # см под потолком
LENS_CM    = 7.0       # диаметр светящейся линзы
GLOW       = 25.0
WHITE_TEMP = 6800.0

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
EAL = unreal.EditorAssetLibrary
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
try:
    TT = unreal.TraceTypeQuery.ECC_VISIBILITY
except Exception:
    TT = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1


def sp(o, k, v):
    try:
        o.set_editor_property(k, v)
        return True
    except Exception:
        return False


def ceiling_z(p, ignore):
    """z нижней поверхности потолка (или линзы) над точкой p"""
    start = unreal.Vector(p.x, p.y, p.z - 30)
    end = unreal.Vector(p.x, p.y, p.z + 80)
    try:
        r = unreal.SystemLibrary.line_trace_single(world, start, end, TT, True, ignore,
                                                    unreal.DrawDebugTrace.NONE, True)
        hr = r[1] if isinstance(r, tuple) else r
        t = hr.to_tuple()
        if not t[0]:
            return None
        vecs = [v for v in t if isinstance(v, unreal.Vector)]
        return vecs[1].z if len(vecs) > 1 else vecs[0].z
    except Exception:
        return None


def is_spot(c):
    if isinstance(c, unreal.RectLightComponent):
        w = float(c.get_editor_property("source_width"))
        h = float(c.get_editor_property("source_height"))
        return not ((max(w, h) > 60 and min(w, h) < 12) or w * h > 900)
    return isinstance(c, (unreal.PointLightComponent, unreal.SpotLightComponent))


glow_mat = EAL.load_asset("/Game/JK3D/Materials/M_JK3D_LampGlow")
cyl = EAL.load_asset("/Engine/BasicShapes/Cylinder")
done, gaps, no_hit = 0, [], 0

with unreal.ScopedEditorTransaction("JK3D: споты"):
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("JK3D_Glow_"):
            EAS.destroy_actor(a)

    for a in list(EAS.get_all_level_actors()):
        lb = a.get_actor_label()
        if not lb.upper().startswith("LIGHT_") or isinstance(a, unreal.SpotLight):
            continue
        comps = a.get_components_by_class(unreal.LightComponent)
        if not comps or not is_spot(comps[0]):
            continue
        p = comps[0].get_world_location()
        cz = ceiling_z(p, [a])
        if cz is None:
            cz = p.z + 3
            no_hit += 1
        gaps.append(p.z - cz)

        # новый Spot Light
        s = EAS.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(p.x, p.y, cz - CEIL_GAP),
                                       unreal.Rotator(0, -90, 0))
        c = s.spot_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        sp(c, "intensity_units", unreal.LightUnits.LUMENS)
        c.set_intensity(SPOT_LM)
        sp(c, "outer_cone_angle", OUTER_DEG)
        sp(c, "inner_cone_angle", INNER_DEG)
        sp(c, "use_temperature", True)
        c.set_temperature(TEMP_K)
        sp(c, "attenuation_radius", ATT_CM)
        sp(c, "source_radius", 2.0)
        c.set_cast_shadows(False)

        # линза
        g = EAS.spawn_actor_from_object(cyl, unreal.Vector(p.x, p.y, cz - 0.2), unreal.Rotator(0, 0, 0))
        g.set_actor_scale3d(unreal.Vector(LENS_CM / 100.0, LENS_CM / 100.0, 0.003))
        sm = g.static_mesh_component
        if glow_mat:
            sm.set_material(0, glow_mat)
        sm.set_collision_profile_name("NoCollision")
        sp(sm, "cast_shadow", False)
        sp(sm, "can_ever_affect_navigation", False)
        g.attach_to_actor(s, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, False)

        # имена и метки: новый берёт старое
        old_tags = list(a.tags)
        for oc in comps:
            oc.set_visibility(False)
        a.set_actor_label("OLD_" + lb)
        a.tags = [unreal.Name("JK3D_Old")]
        s.set_actor_label(lb)
        s.tags = [t for t in old_tags if not str(t).startswith("JK3D_I=")
                  and str(t) not in ("JK3D_Moved", "JK3D_Flipped")]
        g.set_actor_label("JK3D_Glow_" + lb)
        g.tags = [unreal.Name("JK3D_Glow")]
        done += 1

    for a in EAS.get_all_level_actors():
        if a.get_actor_label() == "JK3D_PostProcess":
            st = a.get_editor_property("settings")
            sp(st, "override_white_temp", True)
            sp(st, "white_temp", WHITE_TEMP)
            a.set_editor_property("settings", st)

above = len([x for x in gaps if x > 0.5])
msg = ("Споты заменены: %d\n"
       "   старые источники были ВЫШЕ поверхности потолка: %d из %d\n"
       "   потолок не найден лучом (поставлены по месту): %d\n"
       "Новые: Spot Light %d лм, конус %d°, %d K, линза Ø%d см\n"
       "Баланс белого: %d K\n\nСохраните: Ctrl+Shift+S" % (
           done, above, len(gaps), no_hit, SPOT_LM, OUTER_DEG, TEMP_K, LENS_CM, WHITE_TEMP))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Споты", msg, unreal.AppMsgType.OK)
