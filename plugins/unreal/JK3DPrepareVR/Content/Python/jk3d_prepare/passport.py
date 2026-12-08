# -*- coding: utf-8 -*-
"""Шаг 6. Паспорт квартиры и голос гида.

1) Паспорт (Saved/JK3D/passport.json и .md): комнаты, площади, высоты, свет, двери, техника.
2) Тексты гида RU/EN по комнатам. Приоритет: тексты, утверждённые дизайнером
   (Content/Python/jk3d_guide_texts.json или Saved/JK3D/designer_notes.json), иначе — шаблон
   только с числами из паспорта (Fact Guard: никаких чисел, которых нет в паспорте).
3) Озвучка без интернета (Windows SAPI: Irina RU, Zira EN), импорт WAV и подключение к зонам и гиду.
4) knowledge.md для сервиса вопросов к гиду."""
import json
import os
import re
import subprocess

import unreal

from . import common as C

AUDIO_DIR = "/Game/JK3D/Guide/Audio"
TEXTS_JSON = os.path.join(C.PROJECT_DIR, "Content", "Python", "jk3d_guide_texts.json")
NOTES_JSON = os.path.join(C.OUT_DIR, "designer_notes.json")
ASK_KNOWLEDGE = os.path.join(C.PROJECT_DIR, "Tools", "jk3d_ask", "knowledge.md")
VOICES = {"ru": ("Microsoft Irina Desktop", 2), "en": ("Microsoft Zira Desktop", 0)}

GREETING = {
    "ru": "Здравствуйте! Я ваш гид по этому проекту. Я покажу квартиру и расскажу о решениях дизайнера. "
          "Меню открывается кнопкой на контроллере, а вопрос мне можно задать, зажав кнопку A или X.",
    "en": "Hello! I am your guide to this project. I will walk you through the apartment and explain the "
          "designer's decisions. Open the menu with the button on your controller, and hold A or X to ask me a question.",
}


def _num(x, lang):
    s = ("%.1f" % x).rstrip("0").rstrip(".")
    return s.replace(".", ",") if lang == "ru" else s


def _features(r):
    """Сильные стороны, которые видны по сцене (без выдуманных фактов)."""
    f = {"ru": [], "en": []}
    if r["glow"]:
        f["ru"].append("скрытая светодиодная подсветка даёт мягкий свет вечером")
        f["en"].append("hidden LED lighting gives soft light in the evening")
    slides = [d for d in r["doors"] if "SLIDE" in C.label(d).upper()]
    if slides:
        f["ru"].append("раздвижные двери экономят место и объединяют пространство")
        f["en"].append("sliding doors save space and connect the rooms")
    if r["appliances"]:
        f["ru"].append("техника встроена и не загромождает пространство")
        f["en"].append("the appliances are built in and keep the space tidy")
    if len(r["lights"]) >= 3:
        f["ru"].append("свет можно настроить под любой сценарий")
        f["en"].append("the lighting can be set for any situation")
    return f


def _template(r, lang):
    name = C.room_name(r["id"], lang)
    parts = []
    if lang == "ru":
        s = "Это %s, около %s квадратного метра" % (name, _num(r["area_m2"], lang))
        if r.get("ceiling_m"):
            s += ", высота потолка %s метра" % _num(r["ceiling_m"], lang)
        parts.append(s + ".")
        feats = _features(r)["ru"]
        if feats:
            parts.append(feats[0][0].upper() + feats[0][1:] + ".")
        if len(feats) > 1:
            parts.append(feats[1][0].upper() + feats[1][1:] + ".")
        parts.append("В меню можно включить свет и выбрать его оттенок.")
    else:
        s = "This is the %s, about %s square meters" % (name, _num(r["area_m2"], lang))
        if r.get("ceiling_m"):
            s += ", with a %s meter ceiling" % _num(r["ceiling_m"], lang)
        parts.append(s + ".")
        feats = _features(r)["en"]
        if feats:
            parts.append(feats[0][0].upper() + feats[0][1:] + ".")
        if len(feats) > 1:
            parts.append(feats[1][0].upper() + feats[1][1:] + ".")
        parts.append("Use the menu to switch the light and change its colour.")
    return " ".join(parts)


def _fact_guard(text, allowed):
    """Все числа в тексте должны быть в паспорте."""
    bad = []
    for n in re.findall(r"\d+(?:[.,]\d+)?", text):
        v = n.replace(",", ".")
        if v not in allowed:
            bad.append(n)
    return bad


def _tts(items, out_dir):
    """items: [(key, lang, text)] -> WAV 48 кГц моно в out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    lines = ["Add-Type -AssemblyName System.Speech",
             "$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(48000, "
             "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)"]
    for key, lang, text in items:
        voice, rate = VOICES[lang]
        spoken = text.replace("'", "''").replace("|", " ")
        path = os.path.join(out_dir, "VO_%s_%s.wav" % (key, lang.upper())).replace("\\", "/")
        lines += ["$s = New-Object System.Speech.Synthesis.SpeechSynthesizer",
                  "try { $s.SelectVoice('%s') } catch {}" % voice,
                  "$s.Rate = %d; $s.Volume = 100" % rate,
                  "$s.SetOutputToWaveFile('%s', $fmt)" % path,
                  "$s.Speak('%s')" % spoken, "$s.Dispose()"]
    ps = os.path.join(out_dir, "jk3d_tts.ps1")
    with open(ps, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps],
                   creationflags=0x08000000, timeout=600)


def _import(files):
    tasks = []
    for path, name in files:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", path)
        t.set_editor_property("destination_path", AUDIO_DIR)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)


def _lang_now(guide):
    try:
        txt = str(guide.get_editor_property("GreetingText"))
        return "ru" if re.search("[а-яА-Я]", txt) else "en"
    except Exception:
        return "en"


def _split(text):
    return "|".join(p.strip() for p in re.split(r"(?<=[.!?…])\s+", text.strip()) if p.strip())


def run(rep):
    st = rep.step("Паспорт квартиры и голос гида")
    rooms = rep.data.get("rooms") or {}
    if not rooms:
        C.Report.fail(st, "Нет комнат — шаг пропущен.")
        return st

    # ---------- паспорт
    passport = {"rooms": [], "total_area_m2": round(sum(r["area_m2"] for r in rooms.values()), 1),
                "doors": len(rep.data.get("doors", [])), "lights": len(rep.data.get("lights", [])),
                "glow": len(rep.data.get("glows", [])), "appliances": [C.label(a) for a in rep.data.get("appliances", [])]}
    allowed = set()
    for r in rooms.values():
        passport["rooms"].append({"id": r["id"], "name_ru": C.room_name(r["id"], "ru"),
                                  "name_en": C.room_name(r["id"], "en"), "area_m2": r["area_m2"],
                                  "size_m": r["size_m"], "ceiling_m": r.get("ceiling_m"),
                                  "lights": len(r["lights"]), "glow": len(r["glow"]),
                                  "doors": len(r["doors"]), "appliances": [C.label(a) for a in r["appliances"]]})
        for v in [r["area_m2"], r.get("ceiling_m")] + list(r["size_m"]):
            if v:
                allowed.add(("%.2f" % v).rstrip("0").rstrip("."))
                allowed.add(("%.1f" % v).rstrip("0").rstrip("."))
    os.makedirs(C.OUT_DIR, exist_ok=True)
    with open(os.path.join(C.OUT_DIR, "passport.json"), "w", encoding="utf-8") as f:
        json.dump(passport, f, ensure_ascii=False, indent=2)
    md = ["# Паспорт квартиры (черновик, собран автоматически)", "",
          "Общая площадь по габаритам полов: ≈%s м²" % passport["total_area_m2"], "",
          "| Комната | Размер, м | ≈ Площадь, м² | Потолок, м | Свет | Подсветка | Двери |", "|---|---|---|---|---|---|---|"]
    for p in passport["rooms"]:
        md.append("| %s (%s) | %s × %s | %s | %s | %d | %d | %d |" % (
            p["name_ru"], p["id"], p["size_m"][0], p["size_m"][1], p["area_m2"], p["ceiling_m"] or "—",
            p["lights"], p["glow"], p["doors"]))
    md += ["", "Дизайнер проверяет цифры и дописывает 5–8 сильных сторон в `Saved/JK3D/designer_notes.json`."]
    with open(os.path.join(C.OUT_DIR, "passport.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    C.Report.ok(st, "Паспорт: Saved/JK3D/passport.md (комнат %d, общая площадь ≈%s м²)"
                % (len(rooms), passport["total_area_m2"]))

    # ---------- тексты
    texts = {}
    if os.path.exists(TEXTS_JSON):
        with open(TEXTS_JSON, encoding="utf-8") as f:
            texts = json.load(f)
    notes = {}
    if rep.data.get("settings"):
        from . import settings as S
        S.designer_notes(rep)
    if os.path.exists(NOTES_JSON):
        with open(NOTES_JSON, encoding="utf-8") as f:
            notes = json.load(f)
    made, kept = [], []
    for r in rooms.values():
        for lang in ("ru", "en"):
            approved = (notes.get(r["id"], {}) or {}).get(lang) or (texts.get(r["id"], {}) or {}).get(lang)
            if approved:
                kept.append(r["id"])
                texts.setdefault(r["id"], {})[lang] = approved
                continue
            t = _template(r, lang)
            bad = _fact_guard(t, allowed)
            if bad:
                C.Report.warn(st, "%s/%s: числа %s нет в паспорте — убраны из текста" % (r["id"], lang, bad))
                for b in bad:
                    t = t.replace(b, "")
            texts.setdefault(r["id"], {})[lang] = t
            made.append("%s/%s" % (r["id"], lang))
    texts.setdefault("GREETING", {})
    if isinstance(notes.get("GREETING"), dict):
        texts["GREETING"].update({k: v for k, v in notes["GREETING"].items() if v})
    for lang in ("ru", "en"):
        texts["GREETING"].setdefault(lang, GREETING[lang])
    with open(TEXTS_JSON, "w", encoding="utf-8") as f:
        json.dump(texts, f, ensure_ascii=False, indent=1)
    C.Report.ok(st, "Тексты гида: утверждённых сохранено %d, новых по шаблону %d" % (len(set(kept)), len(made)))
    if made:
        C.Report.warn(st, "Новые тексты собраны по шаблону из паспорта — дизайнеру прочитать и при желании "
                          "переписать в Content/Python/jk3d_guide_texts.json: " + ", ".join(made))

    # ---------- озвучка
    wav_dir = os.path.join(C.PROJECT_DIR, "Saved", "JK3D_Audio")
    keys = list(rooms.keys()) + ["GREETING"]
    items = [(k, lang, texts[k][lang]) for k in keys for lang in ("ru", "en") if texts.get(k, {}).get(lang)]
    try:
        _tts(items, wav_dir)
        files = [(os.path.join(wav_dir, "VO_%s_%s.wav" % (k, l.upper())), "VO_%s_%s" % (k, l.upper()))
                 for k, l, _ in items if os.path.exists(os.path.join(wav_dir, "VO_%s_%s.wav" % (k, l.upper())))]
        _import(files)
        C.Report.ok(st, "Озвучка без интернета: %d файлов (RU — Irina, EN — Zira)" % len(files))
    except Exception as e:
        C.Report.fail(st, "Озвучка не удалась: %s" % e)

    # ---------- подключение к зонам и гиду (на текущем языке гида)
    guide = rep.data.get("guide")
    lang = notes.get("language") or (_lang_now(guide) if guide else "en")
    for rid, z in (rep.data.get("zones") or {}).items():
        if rid in texts and lang in texts[rid]:
            z.set_editor_property("Lines", _split(texts[rid][lang]))
            snd = unreal.load_asset("%s/VO_%s_%s" % (AUDIO_DIR, rid, lang.upper()))
            if snd:
                z.set_editor_property("Voice", snd)
    if guide:
        guide.set_editor_property("GreetingText", _split(texts["GREETING"][lang]))
        snd = unreal.load_asset("%s/VO_GREETING_%s" % (AUDIO_DIR, lang.upper()))
        if snd:
            guide.set_editor_property("GreetingVoice", snd)
    C.Report.ok(st, "Тексты и голос подключены к зонам и гиду, язык показа: %s "
                    "(сменить: JK3D → Язык RU/EN)" % lang.upper())

    # ---------- знания для вопросов к гиду
    try:
        os.makedirs(os.path.dirname(ASK_KNOWLEDGE), exist_ok=True)
        kn = ["# Паспорт квартиры / Apartment passport (generated by JK3D Prepare VR)", ""]
        for p in passport["rooms"]:
            kn.append("- %s / %s: about %s m², %s × %s m%s." % (
                p["name_ru"], p["name_en"], p["area_m2"], p["size_m"][0], p["size_m"][1],
                (", ceiling %s m" % p["ceiling_m"]) if p["ceiling_m"] else ""))
        kn += ["", "## Тексты гида / Guide texts"]
        for k, v in texts.items():
            kn.append("- %s: %s / %s" % (k, v.get("ru", ""), v.get("en", "")))
        if notes.get("facts"):
            kn += ["", "## Паспорт, утверждён дизайнером / Approved passport facts"]
            kn += ["- %s / %s: %s" % (f["ru"], f["en"], f["value"]) for f in notes["facts"]]
        if notes.get("strengths"):
            kn += ["", "## Сильные стороны (дизайнер) / Strengths"] + ["- " + s for s in notes["strengths"]]
        target = ASK_KNOWLEDGE
        if os.path.exists(ASK_KNOWLEDGE):
            with open(ASK_KNOWLEDGE, encoding="utf-8") as f:
                if "generated by JK3D Prepare VR" not in f.read(300):
                    # файл написан вручную — не затираем, кладём рядом
                    target = ASK_KNOWLEDGE.replace("knowledge.md", "knowledge_generated.md")
        with open(target, "w", encoding="utf-8") as f:
            f.write("\n".join(kn))
        if target == ASK_KNOWLEDGE:
            C.Report.ok(st, "Знания для вопросов к гиду обновлены (Tools/jk3d_ask/knowledge.md)")
        else:
            C.Report.warn(st, "knowledge.md для вопросов к гиду написан вручную и не изменён; "
                              "новый вариант — knowledge_generated.md, сравните и объедините")
    except Exception as e:
        C.Report.warn(st, "knowledge.md не обновлён: %s" % e)
    rep.data["passport"] = passport
    return st
