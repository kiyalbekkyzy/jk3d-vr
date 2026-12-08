# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Режим VR» (v0.1)
#  1) Копирует шаблонные BP_XRPawn и BP_XRGameMode в /Game/JK3D/Blueprints
#     как BP_JK3D_XRPawn и BP_JK3D_GameMode (шаблон не трогаем)
#  2) В BP_JK3D_GameMode ставит Default Pawn = BP_JK3D_XRPawn
#  3) Уровню ставит режим игры:
#       JK_MODE = "vr"      -> BP_JK3D_GameMode (очки)
#       JK_MODE = "desktop" -> GameModeBase     (тест мышью на ноутбуке)
#  Запуск из меню = режим VR.
#  Тест на ноутбуке (поле Python):
#   JK_MODE="desktop"; exec(open(r"C:\UnrealProjects\MAX\JK3D_VRSetup.py", encoding="utf-8").read())
# =====================================================================
import unreal

EAL = unreal.EditorAssetLibrary
SRC = "/Game/XRFramework/Blueprints/"
DST = "/Game/JK3D/Blueprints/"
mode = globals().get("JK_MODE") or "vr"
JK_MODE = None
rep = []

for src, dst in (("BP_XRPawn", "BP_JK3D_XRPawn"), ("BP_XRGameMode", "BP_JK3D_GameMode")):
    if not EAL.does_asset_exist(DST + dst):
        EAL.duplicate_asset(SRC + src, DST + dst)
        rep.append("Скопировано: %s → %s" % (src, dst))
    else:
        rep.append("Уже есть: " + dst)

pawn_cls = EAL.load_blueprint_class(DST + "BP_JK3D_XRPawn")
gm_cls = EAL.load_blueprint_class(DST + "BP_JK3D_GameMode")
try:
    cdo = unreal.get_default_object(gm_cls)
    cdo.set_editor_property("default_pawn_class", pawn_cls)
    EAL.save_asset(DST + "BP_JK3D_GameMode")
    rep.append("BP_JK3D_GameMode: Default Pawn = BP_JK3D_XRPawn")
except Exception as e:
    rep.append("[!] Default Pawn не записан (%s) — поставьте вручную" % e)

ws = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_world_settings()
if mode == "desktop":
    ws.set_editor_property("default_game_mode", unreal.GameModeBase)
    rep.append("\nРЕЖИМ: ТЕСТ НА НОУТБУКЕ (мышь + WASD)")
else:
    ws.set_editor_property("default_game_mode", gm_cls)
    rep.append("\nРЕЖИМ: VR (очки)")

rep.append("Сохраните: Ctrl+Shift+S")
msg = "\n".join(rep)
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Режим", msg, unreal.AppMsgType.OK)
