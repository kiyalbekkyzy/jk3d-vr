# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Зеркала и стекло» (v0.1)
#  1) Стекло: новый прозрачный материал MI_JK3D_GlassClear (почти без
#     блика) — заменяет MI_JK3D_Glass везде. Окна перестают «зеркалить».
#  2) Зеркала (объекты с MI_JK3D_Mirror): на ЛИЦЕВУЮ сторону ставится
#     Planar Reflection, развёрнутый от стены в комнату.
#     Сторона стены определяется лучом (какая сторона ближе к препятствию).
#  Нужна галочка: Настройки проекта > «Support global clip plane for
#  Planar Reflections» (+ перезапуск Unreal).
#  Повторный запуск безопасен.
# =====================================================================
import unreal, math

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
FOLDER = "/Game/JK3D/Materials"
rep = []


# ---------------------------------------------------------------- 1. стекло
def clear_glass():
    mpath = FOLDER + "/M_JK3D_GlassClear"
    if EAL.does_asset_exist(mpath):
        mat = EAL.load_asset(mpath)
    else:
        mat = AT.create_asset("M_JK3D_GlassClear", FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        try:
            mat.set_editor_property("two_sided", True)
        except Exception:
            pass
        col = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -500, -150)
        col.set_editor_property("constant", unreal.LinearColor(0.92, 0.96, 0.97, 1))
        MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
        for i, (val, prop) in enumerate(((0.0, unreal.MaterialProperty.MP_METALLIC),
                                         (0.05, unreal.MaterialProperty.MP_ROUGHNESS),
                                         (0.08, unreal.MaterialProperty.MP_SPECULAR),
                                         (0.08, unreal.MaterialProperty.MP_OPACITY))):
            e = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -500, i * 100)
            e.set_editor_property("r", val)
            MEL.connect_material_property(e, "", prop)
        MEL.recompile_material(mat)
        EAL.save_asset(mpath)
    return mat


glass = clear_glass()
n_glass = 0
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        for i in range(c.get_num_materials()):
            m = c.get_material(i)
            if m and m.get_name() == "MI_JK3D_Glass":
                c.set_material(i, glass)
                n_glass += 1
rep.append("1. Стекло заменено на прозрачное: слотов %d" % n_glass)

# ---------------------------------------------------------------- 2. зеркала
world = UES.get_editor_world()
for a in EAS.get_all_level_actors():
    if a.get_actor_label().startswith("JK3D_Mirror_"):
        EAS.destroy_actor(a)

mirrors = []
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if any((c.get_material(i) and c.get_material(i).get_name() == "MI_JK3D_Mirror")
               for i in range(c.get_num_materials())):
            mirrors.append(a)
            break

floors = []
for a in EAS.get_all_level_actors():
    u = a.get_actor_label().upper()
    if u.startswith("ROOM_") and "_FLOOR" in u:
        floors.append(a.get_actor_bounds(False)[0])


def hit_dist(start, d, ignore):
    end = unreal.Vector(start.x + d.x * 60, start.y + d.y * 60, start.z)
    try:
        r = unreal.SystemLibrary.line_trace_single(
            world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [ignore],
            unreal.DrawDebugTrace.NONE, True)
        hr = r[1] if isinstance(r, tuple) else r
        if hr is None:
            return 1e9
        t = hr.to_tuple()
        return t[3] if t[0] else 1e9
    except Exception:
        return 1e9


for mr in mirrors:
    o, e = mr.get_actor_bounds(False)
    if e.x <= e.y:
        n, thin = unreal.Vector(1, 0, 0), e.x
    else:
        n, thin = unreal.Vector(0, 1, 0), e.y
    neg = unreal.Vector(-n.x, -n.y, 0)
    p_pos = unreal.Vector(o.x + n.x * (thin + 1), o.y + n.y * (thin + 1), o.z)
    p_neg = unreal.Vector(o.x - n.x * (thin + 1), o.y - n.y * (thin + 1), o.z)
    d_pos, d_neg = hit_dist(p_pos, n, mr), hit_dist(p_neg, neg, mr)
    how = "по стене"
    if d_pos > 1e8 and d_neg > 1e8 and floors:
        fc = min(floors, key=lambda f: (f.x - o.x) ** 2 + (f.y - o.y) ** 2)
        face = n if (fc.x - o.x) * n.x + (fc.y - o.y) * n.y > 0 else neg
        how = "по центру комнаты"
    else:
        face = neg if d_pos < d_neg else n       # стена с ближней стороны -> смотрим в другую
    loc = unreal.Vector(o.x + face.x * (thin + 0.2), o.y + face.y * (thin + 0.2), o.z)
    rot = unreal.MathLibrary.make_rot_from_z(face)
    pr = EAS.spawn_actor_from_class(unreal.PlanarReflection, loc, rot)
    pr.set_actor_label("JK3D_Mirror_" + mr.get_actor_label())
    comp = pr.get_component_by_class(unreal.PlanarReflectionComponent)
    for k, v in (("screen_percentage", 50.0),
                 ("distance_from_plane_fadeout_start", 0.5),
                 ("distance_from_plane_fadeout_end", 2.0),
                 ("prefilter_roughness", 0.0),
                 ("show_preview_plane", False)):
        try:
            comp.set_editor_property(k, v)
        except Exception:
            pass
    rep.append("   %s → лицом %s (%s)" % (mr.get_actor_label(),
               "+X" if face.x > 0.5 else "-X" if face.x < -0.5 else "+Y" if face.y > 0.5 else "-Y", how))

rep.insert(1, "2. Зеркал найдено: %d" % len(mirrors))
if len(mirrors) > 2:
    rep.append("[!] Каждое зеркало заново рисует сцену — для VR лучше оставить 1–2.")
if not mirrors:
    rep.append("   Назначьте зеркалу материал mirror (JK=\"force:mirror\") и запустите снова.")
rep += ["", "Если ещё не сделали: Настройки проекта → «clip plane» → галочка → перезапуск.",
        "Сохраните: Ctrl+Shift+S"]
unreal.EditorDialog.show_message("JK3DStudio VR — Зеркала и стекло", "\n".join(rep), unreal.AppMsgType.OK)
