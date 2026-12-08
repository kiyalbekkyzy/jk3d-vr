# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Проверка материалов» (v0.1)
#  Находит объекты, у которых материал не перенёсся (серо-синяя «шахматка»
#  WorldGridMaterial / DefaultMaterial или пустой слот).
#  Ничего не меняет. Отчёт: окно + файл Saved/JK3D_materials.txt
# =====================================================================
import unreal, os

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
BAD = ("WorldGridMaterial", "DefaultMaterial", "DefaultDeferredDecalMaterial")

rows = []
by_slot = {}
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        sm = c.static_mesh
        if not sm:
            continue
        names = []
        try:
            names = [str(n) for n in c.get_material_slot_names()]
        except Exception:
            pass
        for i in range(c.get_num_materials()):
            m = c.get_material(i)
            path = m.get_path_name() if m else "—"
            if m is None or any(b in path for b in BAD):
                slot = names[i] if i < len(names) else str(i)
                rows.append("%s | слот: %s" % (a.get_actor_label(), slot))
                by_slot[slot] = by_slot.get(slot, 0) + 1

out = os.path.join(unreal.Paths.project_saved_dir(), "JK3D_materials.txt")
try:
    with open(out, "w", encoding="utf-8") as f:
        f.write("Объекты без материала: %d\n\n" % len(rows))
        f.write("По материалам из 3ds Max:\n")
        for s, n in sorted(by_slot.items(), key=lambda x: -x[1]):
            f.write("  %s : %d\n" % (s, n))
        f.write("\nОбъекты:\n" + "\n".join(rows))
except Exception:
    pass

msg = ["Объектов без материала: %d" % len(rows), "",
       "Какие материалы из 3ds Max не перенеслись:"]
for s, n in sorted(by_slot.items(), key=lambda x: -x[1])[:25]:
    msg.append("   %s  —  %d объект(ов)" % (s, n))
msg += ["", "Полный список: " + out]
unreal.log("[JK3D] " + "\n".join(msg))
unreal.EditorDialog.show_message("JK3DStudio VR — Проверка материалов",
                                 "\n".join(msg), unreal.AppMsgType.OK)
