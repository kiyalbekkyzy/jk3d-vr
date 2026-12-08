# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Свет v2: споты вниз, светящиеся линзы, тёплый день»
#  1) Споты (маленькие источники), которые светят ВВЕРХ (в потолок),
#     разворачиваются ВНИЗ; источник ставится на 3 см под потолком.
#     Ленты и панели НЕ трогаются (подсветка в нише может светить вверх
#     специально).
#  2) На месте каждого спота — светящийся диск-линза (видно, что спот горит).
#     Диски: JK3D_Glow_<имя>, материал M_JK3D_LampGlow (тёплый белый).
#  3) Естественный день: свет неба SKY_INTENSITY, баланс белого WHITE_TEMP
#     (больше = теплее картинка; 6500 = нейтрально «как камера»).
#  Повторный запуск безопасен. Отмена: Ctrl+Z.
# =====================================================================
import unreal

SKY_INTENSITY = 0.3
WHITE_TEMP    = 7200.0     # 6500 нейтр., 7000–7500 теплее, как видит глаз
GLOW_STRENGTH = 25.0       # яркость светящейся линзы
GLOW_MIN_CM   = 6.0        # минимальный диаметр линзы, см

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
A = EAS.get_all_level_actors()


def sp(o, k, v):
    try:
        o.set_editor_property(k, v)
        return True
    except Exception:
        return False


def glow_material():
    path = "/Game/JK3D/Materials/M_JK3D_LampGlow"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = AT.create_asset("M_JK3D_LampGlow", "/Game/JK3D/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    col = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 0)
    col.set_editor_property("constant", unreal.LinearColor(1.0, 0.88, 0.72, 1))
    k = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 150)
    k.set_editor_property("parameter_name", "Strength")
    k.set_editor_property("default_value", GLOW_STRENGTH)
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 50)
    MEL.connect_material_expressions(col, "", mul, "A")
    MEL.connect_material_expressions(k, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_asset(path)
    return m


with unreal.ScopedEditorTransaction("JK3D: свет v2"):
    for a in A:
        if a.get_actor_label().startswith("JK3D_Glow_"):
            EAS.destroy_actor(a)

    mat = glow_material()
    cyl = EAL.load_asset("/Engine/BasicShapes/Cylinder")
    flipped, already_down, glows, skipped = 0, 0, 0, 0

    for a in EAS.get_all_level_actors():
        lb = a.get_actor_label()
        if not lb.upper().startswith("LIGHT_"):
            continue
        comps = a.get_components_by_class(unreal.LightComponent)
        if not comps:
            continue
        c = comps[0]
        size = 0.0
        if isinstance(c, unreal.RectLightComponent):
            w = float(c.get_editor_property("source_width"))
            h = float(c.get_editor_property("source_height"))
            if (max(w, h) > 60 and min(w, h) < 12) or w * h > 900:
                skipped += 1                    # лента / панель — не трогаем
                continue
            size = min(w, h)
        f = c.get_forward_vector()
        tags = [str(t) for t in a.tags]
        if f.z > 0.3:                           # светит вверх -> развернуть вниз
            if "JK3D_Moved" in tags:            # вернуть сдвиг прошлого скрипта
                a.add_actor_world_offset(unreal.Vector(-f.x * 3, -f.y * 3, -f.z * 3), False, True)
            down = unreal.Vector(0, 0, -1)
            a.set_actor_rotation(unreal.MathLibrary.make_rot_from_x(down), False)
            a.add_actor_world_offset(unreal.Vector(0, 0, -3), False, True)
            a.tags = [t for t in a.tags if str(t) != "JK3D_Moved"] + [unreal.Name("JK3D_Flipped")]
            flipped += 1
        elif f.z < -0.3:
            already_down += 1
        f = c.get_forward_vector()
        # светящаяся линза: на 2,5 см «за» источником (на уровне потолка)
        d = max(size, GLOW_MIN_CM)
        p = c.get_world_location()
        loc = unreal.Vector(p.x - f.x * 2.5, p.y - f.y * 2.5, p.z - f.z * 2.5)
        g = EAS.spawn_actor_from_object(cyl, loc, unreal.MathLibrary.make_rot_from_z(f))
        g.set_actor_label("JK3D_Glow_" + lb)
        g.set_actor_scale3d(unreal.Vector(d / 100.0, d / 100.0, 0.004))
        smc = g.static_mesh_component
        smc.set_material(0, mat)
        smc.set_collision_profile_name("NoCollision")
        sp(smc, "cast_shadow", False)
        sp(smc, "can_ever_affect_navigation", False)
        g.tags = [unreal.Name("JK3D_Glow")]
        g.attach_to_actor(a, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, False)
        glows += 1

    # небо и баланс белого
    n_sky = 0
    for a in EAS.get_all_level_actors():
        for c in a.get_components_by_class(unreal.SkyLightComponent):
            try:
                c.set_intensity(SKY_INTENSITY)
            except Exception:
                sp(c, "intensity", SKY_INTENSITY)
            n_sky += 1
        if a.get_actor_label() == "JK3D_PostProcess":
            s = a.get_editor_property("settings")
            sp(s, "override_white_temp", True)
            sp(s, "white_temp", WHITE_TEMP)
            a.set_editor_property("settings", s)

msg = ("1. Споты: развёрнуто вниз %d, уже смотрели вниз %d\n"
       "   ленты и панели не тронуты: %d\n"
       "2. Светящихся линз: %d\n"
       "3. Свет неба %.1f, баланс белого %d K (теплее)\n\n"
       "Сохраните: Ctrl+Shift+S" % (flipped, already_down, skipped, glows, SKY_INTENSITY, WHITE_TEMP))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Свет v2", msg, unreal.AppMsgType.OK)
