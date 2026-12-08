# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — Материалы (v0.1)
#
#  1) Запуск через меню (Инструменты > Выполнить сценарий Python…):
#     создаёт библиотеку /Game/JK3D/Materials и ВЫДЕЛЯЕТ все объекты
#     без материала («шахматка»).
#
#  2) Назначить материал ВЫДЕЛЕННЫМ объектам — в поле Python:
#     JK="chrome"; exec(open(r"C:\UnrealProjects\MAX\jk3d_mat.py", encoding="utf-8").read())
#
#     Всем объектам без материала сразу:
#     JK="all:white"; exec(open(r"C:\UnrealProjects\MAX\jk3d_mat.py", encoding="utf-8").read())
#
#     Заменить материал выделенным целиком (даже если он был):
#     JK="force:wood"; exec(open(r"C:\UnrealProjects\MAX\jk3d_mat.py", encoding="utf-8").read())
#
#  Материалы: white, grey, black, chrome, brass, wood, glass, mirror, green, fabric
# =====================================================================
import unreal

FOLDER = "/Game/JK3D/Materials"
BAD = ("WorldGridMaterial", "DefaultMaterial")
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

#            имя       цвет (R,G,B)          metal rough  стекло
PRESETS = {
    "white":  ((0.80, 0.80, 0.78), 0.0, 0.60, False),
    "grey":   ((0.35, 0.35, 0.35), 0.0, 0.55, False),
    "black":  ((0.03, 0.03, 0.03), 0.0, 0.45, False),
    "chrome": ((0.90, 0.90, 0.90), 1.0, 0.12, False),
    "brass":  ((0.80, 0.60, 0.30), 1.0, 0.30, False),
    "wood":   ((0.33, 0.20, 0.11), 0.0, 0.55, False),
    "green":  ((0.08, 0.25, 0.06), 0.0, 0.70, False),
    "fabric": ((0.62, 0.56, 0.46), 0.0, 0.90, False),
    "mirror": ((0.95, 0.95, 0.95), 1.0, 0.02, False),
    "glass":  ((0.85, 0.92, 0.95), 0.0, 0.05, True),
}


def _scalar(mat, name, val, x, y, prop):
    e = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", val)
    MEL.connect_material_property(e, "", prop)


def _base(name, glass):
    path = FOLDER + "/" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    mat = AT.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    if glass:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    col = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -500, -100)
    col.set_editor_property("parameter_name", "Color")
    col.set_editor_property("default_value", unreal.LinearColor(0.8, 0.8, 0.8, 1))
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    _scalar(mat, "Metallic", 0.0, -500, 100, unreal.MaterialProperty.MP_METALLIC)
    _scalar(mat, "Roughness", 0.5, -500, 200, unreal.MaterialProperty.MP_ROUGHNESS)
    if glass:
        _scalar(mat, "Opacity", 0.2, -500, 300, unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    EAL.save_asset(path)
    return mat


def library():
    base = _base("M_JK3D_Base", False)
    glass = _base("M_JK3D_Glass", True)
    lib = {}
    for key, (c, met, rough, is_glass) in PRESETS.items():
        name = "MI_JK3D_" + key.capitalize()
        path = FOLDER + "/" + name
        if EAL.does_asset_exist(path):
            lib[key] = EAL.load_asset(path)
            continue
        mi = AT.create_asset(name, FOLDER, unreal.MaterialInstanceConstant,
                             unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, glass if is_glass else base)
        MEL.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(c[0], c[1], c[2], 1))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", met)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        MEL.update_material_instance(mi)
        EAL.save_asset(path)
        lib[key] = mi
    return lib


def _is_bad(m):
    return m is None or any(b in m.get_path_name() for b in BAD)


def missing_actors():
    res = []
    for a in EAS.get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            if c.static_mesh and any(_is_bad(c.get_material(i)) for i in range(c.get_num_materials())):
                res.append(a)
                break
    return res


def assign(key, actors, force=False):
    lib = library()
    if key not in lib:
        return "Нет материала «%s». Есть: %s" % (key, ", ".join(PRESETS))
    mi, n = lib[key], 0
    for a in actors:
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            for i in range(c.get_num_materials()):
                if force or _is_bad(c.get_material(i)):
                    c.set_material(i, mi)
                    n += 1
    return "Материал %s назначен: объектов %d, слотов %d" % (key, len(actors), n)


_jk = globals().get("JK")
if _jk:
    JK = None
    if _jk.startswith("reset:"):
        # вернуть «шахматку»: убрать назначенный материал MI_JK3D_<имя> со всех объектов
        tgt, n = "MI_JK3D_" + _jk[6:].capitalize(), 0
        for a in EAS.get_all_level_actors():
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                for i in range(c.get_num_materials()):
                    m = c.get_material(i)
                    if m and m.get_name() == tgt:
                        c.set_material(i, None)
                        n += 1
        msg = "Снят материал %s: слотов %d" % (tgt, n)
    elif _jk.startswith("clear"):
        # снять материал с ВЫДЕЛЕННЫХ (вернуть исходный из импорта)
        n = 0
        for a in EAS.get_selected_level_actors():
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                for i in range(c.get_num_materials()):
                    c.set_material(i, None)
                    n += 1
        msg = "Снято назначений: %d" % n
    elif _jk.startswith("all:"):
        msg = assign(_jk[4:], missing_actors())
    elif _jk.startswith("force:"):
        msg = assign(_jk[6:], EAS.get_selected_level_actors(), force=True)
    else:
        sel = EAS.get_selected_level_actors()
        msg = assign(_jk, sel) if sel else "Ничего не выделено — выделите объекты в сцене."
    left = len(missing_actors())
    msg += "\nОсталось объектов без материала: %d" % left
    unreal.log("[JK3D] " + msg)
    print(msg)
else:
    library()
    miss = missing_actors()
    EAS.select_nothing()
    for a in miss:
        EAS.set_actor_selection_state(a, True)
    unreal.EditorDialog.show_message(
        "JK3DStudio VR — Материалы",
        "Библиотека материалов готова: Content/JK3D/Materials\n"
        "Выделено объектов без материала: %d\n\n"
        "Материалы: %s" % (len(miss), ", ".join(PRESETS)),
        unreal.AppMsgType.OK)
