# Выполняется автоматически при запуске редактора: добавляет меню JK3D.
try:
    import jk3d_lighting
    jk3d_lighting.register_menu()
except Exception as e:  # меню не должно ломать запуск редактора
    import unreal
    unreal.log_warning("JK3D menu: %s" % e)

# Вопросы к ИИ-гиду голосом (кнопки A/X, клавиша Q).
try:
    import jk3d_ask
    jk3d_ask.install()
except Exception as e:
    import unreal
    unreal.log_warning("JK3D ask: %s" % e)
