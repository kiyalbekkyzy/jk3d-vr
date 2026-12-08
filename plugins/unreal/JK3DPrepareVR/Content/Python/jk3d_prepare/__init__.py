# -*- coding: utf-8 -*-
"""JK3D Prepare VR — одна кнопка превращает импорт интерьера из 3ds Max (Datasmith)
в VR-презентацию: свет по сценариям, двери, навигация, меню, ИИ-гид с голосом.

Использование из Python:
    import jk3d_prepare
    jk3d_prepare.prepare_vr()          # все шаги + отчёт
    jk3d_prepare.analyze_only()        # только анализ сцены
"""
__version__ = "0.1.0"

from .run import prepare_vr, analyze_only, open_report, set_language  # noqa: F401
