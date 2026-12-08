# -*- coding: utf-8 -*-
# =====================================================================
#  JK3DStudio VR — «Яркость светильников» (v0.1)
#  • включает все светильники LIGHT_… (видимость = вкл)
#  • при ПЕРВОМ запуске запоминает исходную яркость каждого в метку
#    JK3D_I=<число>
#  • ставит яркость = исходная × K  (K — множитель, по умолчанию 0.25)
#  Повторный запуск всегда считает от ИСХОДНОЙ яркости, не накапливается.
#
#  Подобрать множитель (поле Python):
#   JK_K=0.1; exec(open(r"C:\UnrealProjects\MAX\JK3D_LightLevel.py", encoding="utf-8").read())
#  меньше K = темнее, больше K = ярче;  K=1 — вернуть как было в 3ds Max
# =====================================================================
import unreal

K = float(globals().get("JK_K") or 0.25)
JK_K = None
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
n, vals = 0, []

for a in EAS.get_all_level_actors():
    if not a.get_actor_label().upper().startswith("LIGHT_"):
        continue
    comps = a.get_components_by_class(unreal.LightComponent)
    if not comps:
        continue
    tags = [str(t) for t in a.tags]
    orig = None
    for t in tags:
        if t.startswith("JK3D_I="):
            try:
                orig = float(t[7:])
            except Exception:
                pass
    c0 = comps[0]
    if orig is None:
        orig = float(c0.get_editor_property("intensity"))
        a.tags = list(a.tags) + [unreal.Name("JK3D_I=%g" % orig)]
    for c in comps:
        try:
            c.set_visibility(True)
        except Exception:
            pass
        try:
            c.set_intensity(orig * K)
        except Exception:
            c.set_editor_property("intensity", orig * K)
    vals.append(orig)
    n += 1

vals.sort()
med = vals[len(vals) // 2] if vals else 0
msg = ("Светильников включено: %d\n"
       "Множитель яркости K = %g\n"
       "Исходная яркость (средняя): %g → сейчас %g\n\n"
       "Темнее: JK_K=0.1   Ярче: JK_K=0.5   Как в Max: JK_K=1\n"
       "Сохраните: Ctrl+Shift+S" % (n, K, med, med * K))
print(msg)
unreal.EditorDialog.show_message("JK3DStudio VR — Яркость света", msg, unreal.AppMsgType.OK)
