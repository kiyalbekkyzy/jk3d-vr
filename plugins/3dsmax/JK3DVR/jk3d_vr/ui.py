# -*- coding: utf-8 -*-
"""Панель JK3DVR в 3ds Max 2024–2026 (PySide2/PySide6): вкладки настроек и экспорт в VR."""
import os
import time

try:
    from PySide6 import QtCore, QtWidgets          # 3ds Max 2025+
except ImportError:
    from PySide2 import QtCore, QtWidgets          # 3ds Max 2024
from pymxs import runtime as rt

from . import model, scan_max, export, lighting_preview

try:
    from qtmax import GetQMaxMainWindow
except Exception:  # вне 3ds Max (для отладки)
    def GetQMaxMainWindow():
        return None

SIDE = [("", "авто"), ("L", "левая"), ("R", "правая")]
DIRS = [("", "авто"), ("IN", "внутрь"), ("OUT", "наружу")]
ZONE_TYPES = [("walk", "можно ходить"), ("block", "нельзя ходить")]
KEYS = [(1, "1"), (2, "2"), (3, "3"), (4, "4")]
KEY_ACT = [("", "—"), ("cycle", "листать 1→2→3→всё→выкл"), ("1", "сценарий 1"), ("2", "сценарий 2"),
           ("3", "сценарий 3"), ("all", "всё вкл/выкл")]
VIEW_MODES = [("none", "без вида из окна"), ("panorama", "панорама 360° (картинка)")]
MODES = [("both", "Оба: .exe и VR Player"), ("exe", "Отдельная программа .exe (10–30 мин)"),
         ("player", "JK3D VR Player (1–2 мин)")]
OPTIONS = {"kind": model.OPEN_KINDS, "category": model.OPEN_CATEGORIES, "side": SIDE, "dir": DIRS,
           "zone": ZONE_TYPES, "keys": KEYS, "act": KEY_ACT}


# ---------------------------------------------------------------- таблица списка словарей
class DictTable(QtWidgets.QTableWidget):
    """Колонки: (ключ, заголовок, тип), тип: ro | text | float | int | check | combo:<список> | scen | room."""
    edited = QtCore.Signal()

    def __init__(self, cols, parent=None):
        super().__init__(0, len(cols), parent)
        self.rows = []
        self.rooms = []
        self.set_cols(cols)
        self.horizontalHeader().setStretchLastSection(True)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.itemDoubleClicked.connect(self._show)
        self.itemChanged.connect(lambda *_: self.edited.emit())

    def set_cols(self, cols):
        self.cols = cols
        self.setColumnCount(len(cols))
        self.setHorizontalHeaderLabels([c[1] for c in cols])

    def _show(self, item):
        r = self.rows[item.row()]
        name = r.get("node") or r.get("floor_node")
        if name and self.cols[item.column()][2] == "ro":
            scan_max.select_node(name)

    def fill(self, rows, rooms=None):
        self.blockSignals(True)
        self.rows, self.rooms = rows, rooms or []
        self.setRowCount(0)
        self.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, (key, _, typ) in enumerate(self.cols):
                self._cell(i, j, key, typ, r)
        self.resizeColumnsToContents()
        self.blockSignals(False)

    def _cell(self, i, j, key, typ, r):
        val = r.get(key)
        if typ in ("ro", "text", "float", "int"):
            it = QtWidgets.QTableWidgetItem("" if val is None else str(val))
            if typ == "ro":
                it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
            self.setItem(i, j, it)
        elif typ == "check":
            it = QtWidgets.QTableWidgetItem()
            it.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled)
            it.setCheckState(QtCore.Qt.Checked if val else QtCore.Qt.Unchecked)
            self.setItem(i, j, it)
        elif typ.startswith("combo:") or typ == "room":
            cb = QtWidgets.QComboBox()
            opts = [(x, x or "—") for x in [""] + self.rooms] if typ == "room" else OPTIONS[typ.split(":")[1]]
            for v, t in opts:
                cb.addItem(t, v)
            idx = cb.findData(val if val is not None else "")
            cb.setCurrentIndex(max(0, idx))
            cb.currentIndexChanged.connect(lambda *_: self.edited.emit())
            self.setCellWidget(i, j, cb)
        elif typ == "scen":
            w = QtWidgets.QWidget()
            lay = QtWidgets.QHBoxLayout(w)
            lay.setContentsMargins(4, 0, 4, 0)
            for s in (1, 2, 3):
                c = QtWidgets.QCheckBox(str(s))
                c.setChecked(s in (val or []))
                lay.addWidget(c)
            self.setCellWidget(i, j, w)

    def collect(self):
        out = []
        for i, r in enumerate(self.rows):
            r = dict(r)
            for j, (key, _, typ) in enumerate(self.cols):
                if typ == "ro":
                    continue
                if typ in ("text", "float", "int"):
                    t = self.item(i, j).text().strip() if self.item(i, j) else ""
                    if typ == "float":
                        try:
                            r[key] = float(t.replace(",", ".")) if t else None
                        except ValueError:
                            pass
                    elif typ == "int":
                        try:
                            r[key] = int(float(t.replace(",", "."))) if t else None
                        except ValueError:
                            pass
                    else:
                        r[key] = t
                elif typ == "check":
                    r[key] = self.item(i, j).checkState() == QtCore.Qt.Checked
                elif typ.startswith("combo:") or typ == "room":
                    r[key] = self.cellWidget(i, j).currentData()
                elif typ == "scen":
                    boxes = self.cellWidget(i, j).findChildren(QtWidgets.QCheckBox)
                    r[key] = [int(b.text()) for b in boxes if b.isChecked()]
            out.append(r)
        return out

    def selected_index(self):
        return sorted({i.row() for i in self.selectedIndexes()})


def _buttons(pairs):
    hb = QtWidgets.QHBoxLayout()
    for txt, fn in pairs:
        b = QtWidgets.QPushButton(txt)
        b.clicked.connect(fn)
        hb.addWidget(b)
    return hb


def _label(text):
    l = QtWidgets.QLabel(text)
    l.setWordWrap(True)
    return l


# ---------------------------------------------------------------- панель
class JK3DPanel(QtWidgets.QDockWidget):
    def __init__(self, parent=None):
        super().__init__("JK3DVR — подготовка к VR-презентации", parent)
        self.setObjectName("JK3D_VR_Panel")
        self.data = None
        self.path = None
        self._str_lang = None
        root = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(root)

        top = QtWidgets.QHBoxLayout()
        self.name = QtWidgets.QLineEdit()
        self.name.setPlaceholderText("Название проекта")
        b_scan = QtWidgets.QPushButton("1. Сканировать сцену")
        b_save = QtWidgets.QPushButton("Сохранить настройки")
        b_exp = QtWidgets.QPushButton("Экспорт в VR")
        b_exp.setStyleSheet("font-weight: bold; padding: 4px 14px; background: #d9822b; color: white;")
        b_scan.clicked.connect(self.do_scan)
        b_save.clicked.connect(self.do_save)
        b_exp.clicked.connect(self.do_export)
        top.addWidget(QtWidgets.QLabel("Проект:"))
        top.addWidget(self.name, 1)
        for b in (b_scan, b_save, b_exp):
            top.addWidget(b)
        v.addLayout(top)

        self.tabs = QtWidgets.QTabWidget()
        v.addWidget(self.tabs, 1)
        self._tab_rooms()
        self._tab_light()
        self._tab_switches()
        self._tab_openings()
        self._tab_appl()
        self._tab_zones()
        self._tab_variants()
        self._tab_viewer()
        self._tab_passport()
        self._tab_guide()
        self._tab_export()

        self.setWidget(root)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.poll_log)
        self.job = None
        self.load_for_scene()

    # ================================================= вкладки
    def _page(self, hint, widgets, buttons):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.addWidget(_label(hint))
        for wd, stretch in widgets:
            lay.addWidget(wd, stretch)
        if buttons:
            lay.addLayout(_buttons(buttons))
        return w

    def _tab_rooms(self):
        self.t_rooms = DictTable([])
        self.tabs.addTab(self._page(
            "Комната определяется по полу ROOM_<КОМНАТА>_FLOOR. Площадь и потолок считаются сами — их можно поправить. "
            "«Ходить» — по полу комнаты можно ходить в VR. «Вход» — комната, где клиент начинает. "
            "Двойной щелчок по имени — показать объект в сцене.",
            [(self.t_rooms, 1)],
            [("Назначить выделенный объект полом комнаты…", self.add_floor),
             ("Убрать комнату", lambda: self.remove(self.t_rooms, "rooms"))]), "Комнаты")

    def _tab_light(self):
        self.t_lights = DictTable([("node", "Светильник", "ro"), ("class", "Тип", "ro"),
                                   ("room", "Комната", "room"), ("scenarios", "Сценарии 1 / 2 / 3", "scen")])
        self.t_glows = DictTable([("node", "Подсветка (светящаяся геометрия)", "ro"),
                                  ("room", "Комната", "room"), ("scenarios", "Сценарии 1 / 2 / 3", "scen")])
        self.t_lroom = DictTable([("room", "Комната", "ro"), ("kelvin", "Температура, K", "int"),
                                  ("brightness", "Яркость, %", "int")])
        self.t_day = DictTable([("name_ru", "Время суток RU", "text"), ("name_en", "EN", "text"),
                                ("hour", "Час (19.5 = 19:30)", "float")])
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.addWidget(_label("Сценарий 1 — основной (люстра, споты), 2 — дополнительный (бра, торшеры), "
                             "3 — декоративный (ленты). Выключатель листает: 1 → 2 → 3 → всё вкл → всё выкл."))
        sp = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        left = QtWidgets.QWidget()
        ll = QtWidgets.QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(self.t_lights, 2)
        ll.addWidget(self.t_glows, 1)
        ll.addLayout(_buttons([("Добавить выделенные как светильники", self.add_lights),
                               ("Добавить выделенные как подсветку", self.add_glows),
                               ("Убрать выбранные", self.remove_lights)]))
        right = QtWidgets.QWidget()
        rl = QtWidgets.QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(_label("<b>Цвет и яркость по комнатам.</b> Любая температура: 2000 K — тёплый, "
                            "4000 K — нейтральный, 6500 K — холодный. Яркость 100% — как в сцене."))
        rl.addWidget(self.t_lroom, 1)
        rl.addWidget(_label("<b>Время суток.</b> Любой час, сценариев сколько нужно. В VR они появятся "
                            "кнопками в меню."))
        rl.addWidget(self.t_day, 1)
        rl.addLayout(_buttons([("+ время суток", self.add_daytime),
                               ("− убрать", lambda: self.remove(self.t_day, None, self._daytimes))]))
        rl.addWidget(_label("<b>Предпросмотр</b> прямо в 3ds Max, без нового файла. Выберите строку комнаты "
                            "и/или времени суток."))
        rl.addLayout(_buttons([("Предпросмотр", self.preview_light),
                               ("Интерактивный рендер", self.preview_render),
                               ("Вернуть как было", self.preview_restore)]))
        sp.addWidget(left)
        sp.addWidget(right)
        lay.addWidget(sp, 1)
        self.tabs.addTab(w, "Свет")

    def _tab_switches(self):
        self.t_sw = DictTable([("node", "Выключатель", "ro"), ("room", "Комната", "room"),
                               ("keys", "Клавиш", "combo:keys"), ("dimmer", "Диммер", "check"),
                               ("k1", "Клавиша 1", "combo:act"), ("k2", "Клавиша 2", "combo:act"),
                               ("k3", "Клавиша 3", "combo:act"), ("k4", "Клавиша 4", "combo:act")])
        self.tabs.addTab(self._page(
            "Выключатели находятся по имени SWITCH_<КОМНАТА>_<№> (_K12 — две клавиши со сценариями 1 и 2, _DIM — диммер). "
            "Для каждой клавиши выберите, какой сценарий света она включает. В VR клиент подносит руку к "
            "выключателю и жмёт курок; диммер меняет яркость, если держать курок.",
            [(self.t_sw, 1)],
            [("Добавить выделенные как выключатели", self.add_switches),
             ("Убрать выбранные", lambda: self.remove(self.t_sw, "switches"))]), "Выключатели")

    def _tab_openings(self):
        self.t_open = DictTable([("node", "Объект", "ro"), ("room", "Комната", "room"),
                                 ("category", "Что это", "combo:category"), ("kind", "Как открывается", "combo:kind"),
                                 ("side", "Петли / сторона", "combo:side"), ("dir", "Куда", "combo:dir"),
                                 ("angle", "Угол, °", "int"), ("travel_cm", "Ход, см", "int"),
                                 ("enabled", "Открывается в VR", "check")])
        self.tabs.addTab(self._page(
            "Двери, окна, стеклянные перегородки, фасады и ящики мебели. Находятся по именам DOOR_, WIN_, PART_, "
            "FRONT_, DRAWER_. «Угол» — для распашных и складных, «Ход» — на сколько сантиметров едет раздвижная "
            "створка, ящик или подъёмная часть. Если полотно слито с коробкой — выделите объект и нажмите "
            "«Разделить на части»: каждая часть станет отдельной строкой со своим способом открывания.",
            [(self.t_open, 1)],
            [("Добавить выделенные", self.add_openings), ("Разделить выделенный на части", self.split_selected),
             ("Убрать выбранные", lambda: self.remove(self.t_open, "openings"))]), "Открывание")

    def _tab_appl(self):
        self.t_appl = DictTable([("node", "Объект", "ro"), ("room", "Комната", "room"),
                                 ("suggested", "Предложено автоматически", "ro")])
        self.tabs.addTab(self._page(
            "Техника и мебель, которые нельзя скрывать вместе со светом (духовка, микроволновка…). Имя APPL_…",
            [(self.t_appl, 1)],
            [("Добавить выделенные как технику", self.add_appl),
             ("Убрать выбранные", lambda: self.remove(self.t_appl, "appliances"))]), "Техника")

    def _tab_zones(self):
        self.t_zones = DictTable([("node", "Объект-зона", "ro"), ("room", "Комната", "room"),
                                  ("type", "Тип", "combo:zone")])
        self.tabs.addTab(self._page(
            "Ходить можно по полам всех комнат, у которых на вкладке «Комнаты» стоит галочка «Ходить». "
            "Здесь — дополнительные зоны: нарисуйте плоскость или бокс (например, над ковром, где можно ходить, "
            "или вокруг стола, куда нельзя), выделите и добавьте. Имена ZONE_WALK_… и ZONE_BLOCK_… "
            "находятся автоматически.",
            [(self.t_zones, 1)],
            [("Добавить выделенные: можно ходить", lambda: self.add_zones("walk")),
             ("Добавить выделенные: нельзя ходить", lambda: self.add_zones("block")),
             ("Убрать выбранные", lambda: self.remove(self.t_zones, "zones"))]), "Зоны ходьбы")

    def _tab_variants(self):
        self.t_var = DictTable([])
        self.tabs.addTab(self._page(
            "Варианты отделки: клиент переключает их в VR-меню. Объекты варианта называются VAR_A_…, VAR_B_…, "
            "VAR_C_… и находятся сами, или выделите объекты и добавьте в выбранный вариант. "
            "Двойной щелчок — выделить объекты варианта в сцене.",
            [(self.t_var, 1)],
            [("+ новый вариант", self.add_variant), ("Добавить выделенные в выбранный вариант", self.add_to_variant),
             ("Убрать вариант", lambda: self.remove(self.t_var, "variants"))]), "Отделка")
        self.t_var.itemDoubleClicked.disconnect()
        self.t_var.itemDoubleClicked.connect(self.select_variant)

    def _tab_viewer(self):
        w = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(w)
        self.eye = QtWidgets.QSpinBox()
        self.eye.setRange(100, 220)
        self.eye.setSuffix(" см")
        self.real_h = QtWidgets.QCheckBox("брать реальный рост из очков (рекомендуется)")
        self.real_h.toggled.connect(lambda on: self.eye.setEnabled(not on))
        self.start_room = QtWidgets.QComboBox()
        self.start_node = QtWidgets.QLineEdit()
        self.start_node.setPlaceholderText("пусто — центр комнаты входа")
        bsn = QtWidgets.QPushButton("Взять выделенный объект")
        bsn.clicked.connect(self.pick_start)
        hs = QtWidgets.QHBoxLayout()
        hs.addWidget(self.start_node, 1)
        hs.addWidget(bsn)
        self.yaw = QtWidgets.QSpinBox()
        self.yaw.setRange(-180, 180)
        self.yaw.setSuffix("°")
        f.addRow(_label("<b>Зритель.</b> Высота глаз нужна, когда клиент сидит или очки не знают рост."))
        f.addRow("Высота глаз:", self.eye)
        f.addRow("", self.real_h)
        f.addRow("Комната старта:", self.start_room)
        f.addRow("Точка старта (Dummy, Point…):", hs)
        f.addRow("Куда смотрит на старте:", self.yaw)
        self.wmode = QtWidgets.QComboBox()
        for v_, t_ in VIEW_MODES:
            self.wmode.addItem(t_, v_)
        self.wimg = QtWidgets.QLineEdit()
        bw = QtWidgets.QPushButton("…")
        bw.clicked.connect(self.pick_window_image)
        hw = QtWidgets.QHBoxLayout()
        hw.addWidget(self.wimg, 1)
        hw.addWidget(bw)
        self.wfloor = QtWidgets.QSpinBox()
        self.wfloor.setRange(1, 150)
        self.wrot = QtWidgets.QSpinBox()
        self.wrot.setRange(-180, 180)
        self.wrot.setSuffix("°")
        f.addRow(_label("<b>Вид из окна.</b> Панорама 360° (jpg, png, hdr), снятая или найденная для этого "
                        "этажа. По этажу считается высота горизонта (этаж × 3 м)."))
        f.addRow("Вид из окна:", self.wmode)
        f.addRow("Файл панорамы:", hw)
        f.addRow("Этаж:", self.wfloor)
        f.addRow("Поворот панорамы:", self.wrot)
        self.tabs.addTab(w, "Зритель и окно")

    def _tab_passport(self):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        self.pstatus = QtWidgets.QLabel()
        lay.addWidget(_label("Паспорт — проверенные факты о квартире. Гид говорит только то, что есть в паспорте. "
                             "Поля с «авто» заполняются из сцены, остальные впишите. Обязательные поля нужны для "
                             "экспорта. После любой правки паспорт нужно утвердить заново."))
        lay.addWidget(self.pstatus)
        self.t_pass = DictTable([("label_ru", "Поле", "ro"), ("value", "Значение", "text"),
                                 ("req", "Обязательное", "ro"), ("src", "Источник", "ro")])
        self.t_pass.edited.connect(self.unapprove)
        lay.addWidget(self.t_pass, 2)
        hl = QtWidgets.QHBoxLayout()
        hl.addWidget(QtWidgets.QLabel("Сильные стороны, язык:"))
        self.str_lang = QtWidgets.QComboBox()
        self.str_lang.currentIndexChanged.connect(self._switch_str_lang)
        hl.addWidget(self.str_lang)
        hl.addStretch(1)
        lay.addLayout(hl)
        self.strengths = QtWidgets.QPlainTextEdit()
        self.strengths.setPlaceholderText("По одной в строке: «Окна на две стороны — свет весь день» …")
        self.strengths.textChanged.connect(self.unapprove)
        lay.addWidget(self.strengths, 1)
        lay.addLayout(_buttons([("Пересчитать авто-поля", self.recalc_passport),
                                ("Утвердить паспорт", self.approve)]))
        self.tabs.addTab(w, "Паспорт")

    def _tab_guide(self):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        self.t_lang = DictTable([("code", "Код (ru, en, ky…)", "text"), ("name", "Язык", "text"),
                                 ("voice", "Голос Windows для озвучки", "text")])
        hl = QtWidgets.QHBoxLayout()
        hl.addWidget(QtWidgets.QLabel("Язык показа по умолчанию:"))
        self.lang = QtWidgets.QComboBox()
        hl.addWidget(self.lang)
        hl.addStretch(1)
        lay.addWidget(_label("<b>Языки.</b> Чтобы добавить язык, нажмите «+ язык» и впишите код и голос. "
                             "Колонки для нового языка появятся во всех таблицах после «Применить языки»."))
        lay.addWidget(self.t_lang, 1)
        lay.addLayout(_buttons([("+ язык", self.add_language),
                                ("− убрать язык", lambda: self.remove(self.t_lang, "languages")),
                                ("Применить языки", self.apply_languages)]))
        lay.addLayout(hl)
        self.t_greet = DictTable([("lang", "Язык", "ro"), ("text", "Приветствие гида (пусто — стандартное)", "text")])
        lay.addWidget(self.t_greet, 1)
        self.t_texts = DictTable([])
        lay.addWidget(_label("Тексты гида по комнатам (пусто — гид соберёт их из паспорта):"))
        lay.addWidget(self.t_texts, 2)
        self.tabs.addTab(w, "Гид и языки")

    def _tab_export(self):
        ew = QtWidgets.QWidget()
        ef = QtWidgets.QVBoxLayout(ew)
        f2 = QtWidgets.QFormLayout()
        self.out = QtWidgets.QLineEdit()
        bo = QtWidgets.QPushButton("…")
        bo.clicked.connect(self.pick_out)
        ho = QtWidgets.QHBoxLayout()
        ho.addWidget(self.out, 1)
        ho.addWidget(bo)
        f2.addRow("Папка результата:", ho)
        self.mode = QtWidgets.QComboBox()
        for v_, t_ in MODES:
            self.mode.addItem(t_, v_)
        f2.addRow("Что собрать:", self.mode)
        self.matdir = QtWidgets.QCheckBox("Сохранить материалы и текстуры отдельной папкой (Materials)")
        f2.addRow("", self.matdir)
        ef.addLayout(f2)
        ef.addWidget(QtWidgets.QLabel("Проверить перед экспортом:"))
        self.warns = QtWidgets.QListWidget()
        ef.addWidget(self.warns, 1)
        ef.addWidget(QtWidgets.QLabel("Ход сборки:"))
        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        ef.addWidget(self.log, 2)
        self.tabs.addTab(ew, "Экспорт")

    # ================================================= данные <-> панель
    def langs(self):
        return model.languages(self.data or {})

    def room_ids(self):
        return [r["id"] for r in (self.data or {}).get("rooms", [])]

    def _lang_cols(self):
        ls = self.langs()
        self.t_rooms.set_cols([("id", "Комната", "ro"), ("floor_node", "Пол (объект)", "ro")] +
                              [("name_" + c, "Название " + c.upper(), "text") for c in ls] +
                              [("area_m2", "Площадь, м²", "float"), ("ceiling_m", "Потолок, м", "float"),
                               ("walkable", "Ходить", "check"), ("entrance", "Вход", "check")])
        self.t_var.set_cols([("id", "Вариант", "ro")] + [("name_" + c, "Название " + c.upper(), "text") for c in ls] +
                            [("count", "Объектов", "ro")])
        self.t_texts.set_cols([("room", "Комната", "ro")] + [(c, "Текст гида " + c.upper(), "text") for c in ls])

    def refresh(self):
        d = self.data
        rooms = self.room_ids()
        ls = self.langs()
        self._lang_cols()
        self.name.setText(d.get("project_name", ""))
        for r in d["rooms"]:
            for c in ls:
                r.setdefault("name_" + c, r.get("name_en", r["id"].lower()))
        self.t_rooms.fill(d["rooms"], rooms)
        self.t_lights.fill(d["lights"], rooms)
        self.t_glows.fill(d["glows"], rooms)
        lr = d["lighting"]["rooms"]
        self.t_lroom.fill([{"room": rid, "kelvin": lr.get(rid, {}).get("kelvin", 3000),
                            "brightness": lr.get(rid, {}).get("brightness", 100)} for rid in rooms])
        self._daytimes = d["lighting"]["daytimes"]
        self.t_day.fill(self._daytimes)
        self.t_sw.fill(d["switches"], rooms)
        self.t_open.fill(d["openings"], rooms)
        self.t_appl.fill(d["appliances"], rooms)
        self.t_zones.fill(d["zones"], rooms)
        for v_ in d["variants"]:
            v_["count"] = len(v_.get("nodes", []))
        self.t_var.fill(d["variants"], rooms)
        # зритель и окно
        vw = d["viewer"]
        self.eye.setValue(int(vw.get("eye_height_cm", 165)))
        self.real_h.setChecked(bool(vw.get("use_real_height", True)))
        self.eye.setEnabled(not self.real_h.isChecked())
        self.start_room.clear()
        self.start_room.addItem("авто (комната с галочкой «Вход»)", "")
        for rid in rooms:
            self.start_room.addItem(rid, rid)
        self.start_room.setCurrentIndex(max(0, self.start_room.findData(vw.get("start_room", ""))))
        self.start_node.setText(vw.get("start_node", ""))
        self.yaw.setValue(int(vw.get("start_yaw", 0)))
        wv = d["window_view"]
        self.wmode.setCurrentIndex(max(0, self.wmode.findData(wv.get("mode", "none"))))
        self.wimg.setText(wv.get("image", ""))
        self.wfloor.setValue(int(wv.get("floor", 1)))
        self.wrot.setValue(int(wv.get("rotation", 0)))
        # паспорт
        p = d["passport"]
        self.t_pass.fill([dict(f, req="да" if f["required"] else "", src="авто" if f["auto"] else "вручную")
                          for f in p["fields"]])
        self.str_lang.blockSignals(True)
        self.str_lang.clear()
        for l in d["languages"]:
            self.str_lang.addItem(l["name"], l["code"])
        self.str_lang.blockSignals(False)
        self._str_lang = None
        self._switch_str_lang()
        self._show_status()
        # гид и языки
        self.t_lang.fill(d["languages"])
        self.lang.clear()
        for l in d["languages"]:
            self.lang.addItem(l["name"], l["code"])
        self.lang.setCurrentIndex(max(0, self.lang.findData(d.get("language", "ru"))))
        g = d["guide"]
        self.t_greet.fill([{"lang": c, "text": g.get("greeting", {}).get(c, "")} for c in ls])
        texts = g.get("texts", {})
        self.t_texts.fill([dict({"room": rid}, **{c: texts.get(rid, {}).get(c, "") for c in ls}) for rid in rooms])
        # экспорт
        b = d["build"]
        self.out.setText(b.get("output_dir") or export.default_output(d))
        self.mode.setCurrentIndex(max(0, self.mode.findData(b.get("mode", "both"))))
        self.matdir.setChecked(bool(b.get("materials_folder", True)))
        self.warns.clear()
        self.warns.addItems(d.get("warnings", []) + model.passport_problems(d))

    def collect(self):
        d = self.data
        d["project_name"] = self.name.text().strip() or d.get("project_name", "JK3D_Project")
        d["rooms"] = self.t_rooms.collect()
        d["lights"] = self.t_lights.collect()
        d["glows"] = self.t_glows.collect()
        d["lighting"]["rooms"] = {r["room"]: {"kelvin": r.get("kelvin") or 3000,
                                              "brightness": r.get("brightness") or 100}
                                  for r in self.t_lroom.collect()}
        d["lighting"]["daytimes"] = self._daytimes = self.t_day.collect()
        d["switches"] = self.t_sw.collect()
        d["openings"] = self.t_open.collect()
        d["appliances"] = self.t_appl.collect()
        d["zones"] = self.t_zones.collect()
        d["variants"] = [{k: v for k, v in r.items() if k != "count"} for r in self.t_var.collect()]
        d["viewer"] = {"eye_height_cm": self.eye.value(), "use_real_height": self.real_h.isChecked(),
                       "start_room": self.start_room.currentData() or "", "start_node": self.start_node.text().strip(),
                       "start_yaw": self.yaw.value()}
        d["window_view"] = {"mode": self.wmode.currentData(), "image": self.wimg.text().strip(),
                            "floor": self.wfloor.value(), "rotation": self.wrot.value()}
        p = d["passport"]
        vals = {f["key"]: f.get("value", "") for f in self.t_pass.collect()}
        for f in p["fields"]:
            f["value"] = vals.get(f["key"], f.get("value", ""))
        self._save_strengths()
        d["languages"] = [l for l in self.t_lang.collect() if l.get("code")]
        d["language"] = self.lang.currentData() or "ru"
        d["guide"]["greeting"] = {r["lang"]: r["text"] for r in self.t_greet.collect() if r.get("text")}
        ls = self.langs()
        d["guide"]["texts"] = {r["room"]: {c: r.get(c, "") for c in ls if r.get(c)} for r in self.t_texts.collect()
                               if any(r.get(c) for c in ls)}
        d["build"] = {"output_dir": self.out.text().strip(), "mode": self.mode.currentData(),
                      "materials_folder": self.matdir.isChecked()}
        return d

    # ================================================= паспорт
    def _save_strengths(self):
        if self._str_lang is not None and self.data:
            self.data["passport"]["strengths"][self._str_lang] = [
                s.strip() for s in self.strengths.toPlainText().splitlines() if s.strip()]

    def _switch_str_lang(self):
        approved = self.data["passport"].get("approved") if self.data else False
        self._save_strengths()
        self._str_lang = self.str_lang.currentData()
        self.strengths.blockSignals(True)
        self.strengths.setPlainText("\n".join(self.data["passport"]["strengths"].get(self._str_lang, []))
                                    if self.data else "")
        self.strengths.blockSignals(False)
        if self.data:
            self.data["passport"]["approved"] = approved

    def _show_status(self):
        p = self.data["passport"]
        if p.get("approved"):
            self.pstatus.setText("<b style='color:#6c6'>Паспорт утверждён %s</b>" % p.get("approved_at", ""))
        else:
            self.pstatus.setText("<b style='color:#e94'>Паспорт не утверждён</b>")

    def unapprove(self, *_):
        if self.data and self.data["passport"].get("approved"):
            self.data["passport"]["approved"] = False
            self._show_status()

    def recalc_passport(self):
        self.collect()
        for f in self.data["passport"]["fields"]:
            if f["auto"]:
                f["value"] = ""
        model.fill_passport_auto(self.data)
        self.data["passport"]["approved"] = False
        self.refresh()

    def approve(self):
        self.collect()
        p = self.data["passport"]
        p["approved"] = True
        probs = model.passport_problems(self.data)
        if probs:
            p["approved"] = False
            QtWidgets.QMessageBox.warning(self, "JK3DVR", "\n".join(probs))
            return
        p["approved_at"] = time.strftime("%d.%m.%Y %H:%M")
        self.refresh()

    # ================================================= действия
    def load_for_scene(self):
        mx = rt.maxFilePath + rt.maxFileName
        self.path = model.path_for_max(mx) if rt.maxFileName else None
        if self.path and os.path.exists(self.path):
            self.data = model.load(self.path)
        else:
            self.data = model.new_project(rt.maxFileName.replace(".max", "") or "JK3D_Project")
        self.refresh()

    def do_scan(self):
        if self.data:
            self.collect()
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            fresh = scan_max.scan(self.name.text().strip() or None)
            self.data = model.merge_scan(self.data, fresh)
            self.data["warnings"] = fresh["warnings"]
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.refresh()
        d = self.data
        QtWidgets.QMessageBox.information(
            self, "JK3DVR",
            "Найдено:\nкомнат %d, светильников %d, подсветки %d, выключателей %d,\n"
            "открывающихся объектов %d, техники %d, зон %d, вариантов отделки %d.\n\nПроверить: %d замечаний "
            "(вкладка «Экспорт»)." % (len(d["rooms"]), len(d["lights"]), len(d["glows"]), len(d["switches"]),
                                      len(d["openings"]), len(d["appliances"]), len(d["zones"]),
                                      len(d["variants"]), len(d["warnings"])))

    def do_save(self):
        if not rt.maxFileName:
            QtWidgets.QMessageBox.warning(self, "JK3DVR", "Сначала сохраните сцену 3ds Max (.max).")
            return None
        self.collect()
        self.path = model.path_for_max(rt.maxFilePath + rt.maxFileName)
        model.save(self.data, self.path)
        self.log.appendPlainText("Настройки сохранены: " + self.path)
        return self.path

    def _selected_names(self):
        return [n.name for n in rt.selection]

    def _add(self, key, make):
        self.collect()
        have = {it.get("node") for it in self.data[key]}
        for nm in self._selected_names():
            if nm not in have:
                self.data[key].append(dict(make(nm), manual=True))
        self.refresh()

    def add_lights(self):
        self._add("lights", lambda nm: {"node": nm, "room": "", "class": str(rt.classOf(rt.getNodeByName(nm))),
                                        "scenarios": [1]})

    def add_glows(self):
        self._add("glows", lambda nm: {"node": nm, "room": "", "scenarios": [3]})

    def add_switches(self):
        self._add("switches", lambda nm: {"node": nm, "room": "", "keys": 1, "dimmer": False, "k1": "cycle",
                                          "k2": "", "k3": "", "k4": ""})

    def _opening(self, nm, parent=""):
        n = rt.getNodeByName(nm)
        k = scan_max.unit_to_cm()
        dims = (0, 0, 0)
        if n is not None:
            dims = ((n.max.x - n.min.x) * k, (n.max.y - n.min.y) * k, (n.max.z - n.min.z) * k)
        p = scan_max._door_params(nm, dims)
        return dict({"node": nm, "room": "", "enabled": True, "parent": parent}, **p)

    def add_openings(self):
        self._add("openings", self._opening)

    def split_selected(self):
        sel = self._selected_names()
        if len(sel) != 1:
            QtWidgets.QMessageBox.warning(self, "JK3DVR", "Выделите один объект, который нужно разделить.")
            return
        self.collect()
        import pymxs
        with pymxs.undo(True, "JK3DVR: разделить на части"):      # отменяется Ctrl+Z в 3ds Max
            parts = scan_max.split_parts(sel[0])
        if len(parts) < 2:
            QtWidgets.QMessageBox.information(self, "JK3DVR", "Объект состоит из одной части — делить нечего. "
                                              "Отделите полотно вручную (Detach) и добавьте его.")
            return
        old = next((o for o in self.data["openings"] if o["node"] == sel[0]), None)
        self.data["openings"] = [o for o in self.data["openings"] if o["node"] != sel[0]]
        for nm in parts:
            o = self._opening(nm, parent=sel[0])
            if old:
                o.update({k: old[k] for k in ("room", "category", "side", "dir", "angle") if old.get(k)})
            o["manual"] = True
            self.data["openings"].append(o)
        self.refresh()
        QtWidgets.QMessageBox.information(self, "JK3DVR", "Получилось частей: %d (%s).\nДля коробки и ручки снимите "
                                          "галочку «Открывается в VR» или удалите строку; ручку лучше "
                                          "прикрепить к полотну (Link)." % (len(parts), ", ".join(parts)))

    def add_appl(self):
        self._add("appliances", lambda nm: {"node": nm, "room": ""})

    def add_zones(self, typ):
        self._add("zones", lambda nm: {"node": nm, "room": "", "type": typ})

    def add_variant(self):
        self.collect()
        used = {v_["id"] for v_ in self.data["variants"]}
        vid = next((c for c in "ABCDEFGH" if c not in used), None)
        if not vid:
            return
        v_ = {"id": vid, "nodes": [], "manual": True}
        for c in self.langs():
            v_["name_" + c] = ("Вариант " if c == "ru" else "Option ") + vid
        self.data["variants"].append(v_)
        self.refresh()

    def add_to_variant(self):
        idx = self.t_var.selected_index()
        if not idx:
            QtWidgets.QMessageBox.warning(self, "JK3DVR", "Выберите строку варианта в таблице.")
            return
        self.collect()
        v_ = self.data["variants"][idx[0]]
        v_["nodes"] = sorted(set(v_.get("nodes", [])) | set(self._selected_names()))
        v_["manual"] = True
        self.refresh()

    def select_variant(self, item):
        v_ = self.data["variants"][item.row()]
        nodes = [rt.getNodeByName(n) for n in v_.get("nodes", [])]
        nodes = [n for n in nodes if n is not None]
        if nodes:
            rt.select(nodes)
            rt.execute("max zoomext sel")

    def add_floor(self):
        sel = self._selected_names()
        if len(sel) != 1:
            QtWidgets.QMessageBox.warning(self, "JK3DVR", "Выделите в сцене ровно один объект — пол комнаты.")
            return
        rid, ok = QtWidgets.QInputDialog.getText(self, "JK3DVR", "Код комнаты латиницей (LIVING, BEDROOM, KITCHEN…):")
        if not ok or not rid.strip():
            return
        n = rt.getNodeByName(sel[0])
        n.name = "ROOM_%s_FLOOR" % rid.strip().upper()       # закрепляем правило имён в сцене
        self.collect()
        self.do_scan()

    def add_daytime(self):
        self.collect()
        self._daytimes.append({"id": "t%d" % int(time.time()), "name_ru": "Новое", "name_en": "New", "hour": 12.0})
        self.data["lighting"]["daytimes"] = self._daytimes
        self.refresh()

    def add_language(self):
        self.collect()
        self.data["languages"].append({"code": "", "name": "", "voice": ""})
        self.refresh()
        self.tabs.setCurrentIndex(self.tabs.count() - 2)

    def apply_languages(self):
        self.collect()
        self.refresh()

    def remove(self, table, key, lst=None):
        self.collect()
        idx = set(table.selected_index())
        if key:
            self.data[key] = [r for i, r in enumerate(self.data[key]) if i not in idx]
        elif lst is not None:
            lst[:] = [r for i, r in enumerate(lst) if i not in idx]
        self.refresh()

    def remove_lights(self):
        if self.t_glows.hasFocus():
            self.remove(self.t_glows, "glows")
        else:
            self.remove(self.t_lights, "lights")

    # ---------------- предпросмотр света
    def preview_light(self):
        self.collect()
        msg = []
        ri = self.t_lroom.selected_index()
        if ri:
            row = self.t_lroom.collect()[ri[0]]
            names = [l["node"] for l in self.data["lights"] if l["room"] == row["room"]]
            n = lighting_preview.apply_room(names, row.get("kelvin") or 3000, row.get("brightness") or 100)
            msg.append("Комната %s: изменено светильников %d из %d (%s K, %s%%)."
                       % (row["room"], n, len(names), row.get("kelvin"), row.get("brightness")))
        di = self.t_day.selected_index()
        if di:
            dt = self._daytimes[di[0]]
            ok = lighting_preview.apply_hour(dt.get("hour") or 12)
            msg.append("%s (%s ч): %s" % (dt.get("name_ru"), dt.get("hour"),
                                          "солнце переставлено" if ok else "в сцене нет Sun Positioner / Daylight"))
        if not msg:
            msg.append("Выберите строку комнаты и/или времени суток.")
        rt.redrawViews()
        self.log.appendPlainText("Предпросмотр: " + " ".join(msg))
        QtWidgets.QMessageBox.information(self, "JK3DVR", "\n".join(msg) +
                                          "\n\nНажмите «Интерактивный рендер», чтобы увидеть результат. "
                                          "«Вернуть как было» — откатить.")

    def preview_render(self):
        r = lighting_preview.start_interactive()
        if not r:
            QtWidgets.QMessageBox.information(self, "JK3DVR", "Запустите интерактивный рендер Corona вручную.")

    def preview_restore(self):
        n = lighting_preview.restore()
        self.log.appendPlainText("Предпросмотр отменён, восстановлено параметров: %d" % n)

    # ---------------- выбор файлов
    def pick_start(self):
        sel = self._selected_names()
        if sel:
            self.start_node.setText(sel[0])

    def pick_window_image(self):
        f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Панорама вида из окна", self.wimg.text(),
                                                     "Изображения (*.jpg *.jpeg *.png *.hdr *.exr)")
        if f:
            self.wimg.setText(f)
            self.wmode.setCurrentIndex(self.wmode.findData("panorama"))

    def pick_out(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Папка результата", self.out.text())
        if d:
            self.out.setText(d)

    # ---------------- экспорт
    def do_export(self):
        if not self.do_save():
            return
        errors = export.check(self.data)
        if errors:
            QtWidgets.QMessageBox.warning(self, "JK3DVR", "Экспорт невозможен:\n\n" + "\n".join(errors))
            return
        self.tabs.setCurrentIndex(self.tabs.count() - 1)
        self.log.clear()
        try:
            self.job = export.start(self.data, self.path, self.log.appendPlainText)
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "JK3DVR", "Ошибка экспорта: %s" % e)
            return
        self.timer.start(1500)

    def poll_log(self):
        if not self.job:
            self.timer.stop()
            return
        for line in export.read_new(self.job):
            self.log.appendPlainText(line)
        if export.finished(self.job):
            self.timer.stop()
            QtWidgets.QMessageBox.information(self, "JK3DVR", export.result(self.job))
            self.job = None


_panel = None


def show():
    global _panel
    main = GetQMaxMainWindow()
    if _panel is None and main is not None:
        for old in main.findChildren(QtWidgets.QDockWidget, "JK3D_VR_Panel"):
            old.close()
            old.deleteLater()
    if _panel is None:
        _panel = JK3DPanel(main)
        if main is not None:
            main.addDockWidget(QtCore.Qt.RightDockWidgetArea, _panel)
    else:
        _panel.load_for_scene()
    _panel.show()
    _panel.raise_()
    return _panel
