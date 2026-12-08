# -*- coding: utf-8 -*-
"""Плагин JK3D Prepare VR: пункт меню JK3D в главном меню редактора."""
import unreal

MENU = "LevelEditor.MainMenu.JK3D"

ENTRIES = [
    ("JK3D_PrepareVR", "Prepare VR — подготовить сцену к VR",
     "Анализ сцены, свет, двери, навигация, игрок, меню, гид, паспорт и голос — за один проход",
     "import jk3d_prepare; jk3d_prepare.prepare_vr()"),
    ("JK3D_Analyze", "Анализ сцены (только отчёт, ничего не меняет)",
     "Какие комнаты, свет, двери найдены и что проверить", "import jk3d_prepare; jk3d_prepare.analyze_only()"),
    ("JK3D_Report", "Открыть отчёт Prepare VR", "Saved/JK3D/PrepareVR_report.md",
     "import jk3d_prepare; jk3d_prepare.open_report()"),
    ("JK3D_LangRU", "Язык показа: русский", "Тексты и голос гида на русском",
     "import jk3d_prepare; jk3d_prepare.set_language('ru')"),
    ("JK3D_LangEN", "Язык показа: английский", "Guide texts and voice in English",
     "import jk3d_prepare; jk3d_prepare.set_language('en')"),
]


def register():
    menus = unreal.ToolMenus.get()
    menu = menus.find_menu(MENU)
    if not menu:
        main = menus.find_menu("LevelEditor.MainMenu")
        menu = main.add_sub_menu(main.get_name(), "JK3D", "JK3D", "JK3D")
    for name, text, tip, cmd in ENTRIES:
        e = unreal.ToolMenuEntry(name=name, type=unreal.MultiBlockType.MENU_ENTRY)
        e.set_label(text)
        e.set_tool_tip(tip)
        e.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, "", cmd)
        menu.add_menu_entry("PrepareVR", e)
    menus.refresh_all_widgets()


try:
    register()
except Exception as ex:  # меню не должно ломать запуск редактора
    unreal.log_warning("JK3D Prepare VR menu: %s" % ex)
