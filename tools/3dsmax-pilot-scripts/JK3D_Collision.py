# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Точная коллизия по форме предметов» (v0.1)
#  После импорта Datasmith у многих предметов коллизия — грубая
#  КОРОБКА по габаритам. Коробка дверной коробки/наличника закрывает
#  весь проём -> в проёмах застреваешь. Г-образный диван/кухня —
#  коробка занимает пустое место рядом.
#  Скрипт ставит всем мешам уровня (из /Game) коллизию «как форма
#  предмета» (Use Complex As Simple): упираешься ровно в стену/мебель,
#  проёмы свободны.
#  Повторный запуск безопасен. После него: Сохранить всё, перезапуск
#  Unreal, Сборка -> Создать пути.
# =====================================================================
import unreal

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
EAL = unreal.EditorAssetLibrary
FLAG = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE

meshes = {}
for a in EAS.get_all_level_actors():
    if isinstance(a, unreal.Pawn):
        continue
    try:
        comps = a.get_components_by_class(unreal.StaticMeshComponent)
    except Exception:
        continue
    for c in comps:
        m = c.get_editor_property("static_mesh")
        if m is None:
            continue
        p = m.get_path_name()
        if not p.startswith("/Game/"):
            continue          # движковые кубы (WALK_ADD_) и т.п. не трогаем
        meshes[p] = m

changed, same, fail = 0, 0, []
with unreal.ScopedSlowTask(len(meshes), "JK3D: точная коллизия") as task:
    task.make_dialog(True)
    for p, m in meshes.items():
        task.enter_progress_frame(1, p.split("/")[-1])
        try:
            bs = m.get_editor_property("body_setup")
            if bs is None:
                fail.append(p.split("/")[-1] + " (нет BodySetup)")
                continue
            if bs.get_editor_property("collision_trace_flag") == FLAG:
                same += 1
                continue
            m.modify()
            bs.modify()
            bs.set_editor_property("collision_trace_flag", FLAG)
            EAL.save_loaded_asset(m, False)
            changed += 1
        except Exception as e:
            fail.append("%s (%s)" % (p.split("/")[-1], e))

msg = ("Точная коллизия:\n"
       "   изменено мешей: %d\n   уже были точными: %d\n   ошибок: %d\n%s\n\n"
       "Дальше:\n 1) Ctrl+Shift+S\n 2) закрыть и снова открыть Unreal\n"
       " 3) Сборка -> Создать пути"
       % (changed, same, len(fail), "\n".join("   " + f for f in fail[:10])))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Коллизия", msg, unreal.AppMsgType.OK)
