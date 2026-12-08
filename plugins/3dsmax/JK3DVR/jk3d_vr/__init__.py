# -*- coding: utf-8 -*-
"""JK3D VR — плагин 3ds Max 2024: подготовка интерьера к VR-презентации и экспорт в VR-программу.

    import jk3d_vr; jk3d_vr.show()
"""
__version__ = "0.1.0"


def show():
    from . import ui
    return ui.show()
