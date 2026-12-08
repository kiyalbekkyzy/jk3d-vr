# -*- coding: utf-8 -*-
"""JK3D Ask Service — вопросы к ИИ-гиду голосом.

Запись микрофона -> распознавание (faster-whisper, офлайн) ->
ответ (Claude API онлайн -> Ollama офлайн -> ответ по паспорту) ->
озвучка (Windows SAPI) и воспроизведение.

Unreal общается с сервисом по HTTP на 127.0.0.1:8765:
  POST /start {"room": "LIVING", "lang": "ru"}   — начать запись
  POST /stop                                     — закончить запись и ответить
  POST /ask   {"text": "...", "room": "...", "lang": "ru"} — вопрос текстом (тест)
  GET  /state                                    — состояние и последний ответ
"""
import json, os, re, sys, threading, time, subprocess, tempfile, wave, traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "ask_log.txt")


def log(*a):
    line = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


CFG = load_json(os.path.join(HERE, "config.json"), {})
PORT = int(CFG.get("port", 8765))
API_KEY = (CFG.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY") or "").strip()
CLAUDE_MODEL = CFG.get("claude_model", "claude-haiku-5-5")
OLLAMA_MODEL = CFG.get("ollama_model", "qwen2.5:7b")
WHISPER_MODEL = CFG.get("whisper_model", "small")
GAIN = float(CFG.get("voice_gain", 1.8))
RATES = {"ru": int(CFG.get("rate_ru", 2)), "en": int(CFG.get("rate_en", 0))}
# Privacy: client questions are personal data. Off by default; only length and source are logged.
LOG_QUESTIONS = bool(CFG.get("log_questions", False))
VOICES = {"ru": CFG.get("voice_ru", "Microsoft Irina Desktop"),
          "en": CFG.get("voice_en", "Microsoft Zira Desktop")}

KNOWLEDGE = ""
try:
    with open(os.path.join(HERE, "knowledge.md"), encoding="utf-8") as f:
        KNOWLEDGE = f.read()
except Exception:
    pass
ROOM_TEXTS = load_json(CFG.get("room_texts", ""), {})

ROOM_NAMES = {
    "ru": {"LIVING": "гостиная", "KITCHENHALL": "кухня-прихожая", "BEDROOM": "спальня",
           "BATH": "санузел", "BALCONY": "балкон"},
    "en": {"LIVING": "living room", "KITCHENHALL": "kitchen and entrance hall", "BEDROOM": "bedroom",
           "BATH": "bathroom", "BALCONY": "balcony"},
}

REFUSAL = {
    "ru": "Прошу прощения, на этот вопрос я, к сожалению, ответить не могу. "
          "Но с удовольствием расскажу об интерьере, планировке, мебели и освещении этой квартиры.",
    "en": "I'm sorry, I'm afraid I can't answer that question. "
          "But I'd be happy to tell you about the interior, the layout, the furniture and the lighting of this apartment.",
}
NOT_HEARD = {
    "ru": "Простите, я не расслышала вопрос. Зажмите кнопку и спросите ещё раз, пожалуйста.",
    "en": "Sorry, I didn't catch that. Please hold the button and ask again.",
}

# Темы, на которые гид вежливо не отвечает (цены, рынок, финансы, право, политика и т. п.)
OFF_TOPIC = re.compile(
    r"(сколько\s+(сейчас\s+)?сто|стоимост|цен[аыуе]\b|цены|прайс|доллар|сом(ов|а)?\b|рубл|тенге|"
    r"ипотек|кредит|рассрочк|аренд|купить\s+квартир|продать|рынок|недвижимост.*(цен|рын)|"
    r"налог|юрист|закон|документ|прописк|политик|выбор|президент|погод|курс\s+валют|"
    r"\bprice|\bcost|how\s+much|mortgage|\bloan|\brent\b|\bdollars?\b|real\s+estate\s+market|"
    r"\btax|\blaw(yer)?\b|politic|election|president|weather|exchange\s+rate)",
    re.IGNORECASE)

STATE = {"status": "loading", "question": "", "answer": "", "lines": [], "seq": 0,
         "source": "", "room": "", "lang": "en", "error": ""}
LOCK = threading.Lock()


def set_state(**kw):
    with LOCK:
        STATE.update(kw)


# ---------------------------------------------------------------- распознавание речи
_whisper = None


def load_whisper():
    global _whisper
    try:
        from faster_whisper import WhisperModel
        _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        log("whisper ready", WHISPER_MODEL)
    except Exception as e:
        log("whisper load failed", e)
    set_state(status="idle")


def transcribe(audio, lang):
    if _whisper is None:
        return ""
    segs, _ = _whisper.transcribe(audio, language=lang, beam_size=1, vad_filter=True)
    return " ".join(s.text.strip() for s in segs).strip()


# ---------------------------------------------------------------- микрофон
_rec = {"stream": None, "chunks": [], "sr": 16000}


def _pick(kind):
    """Индекс устройства шлема PICO (вывод или микрофон), иначе None = по умолчанию."""
    try:
        import sounddevice as sd
        want = CFG.get("pico_speaker", "Pico Streaming Speaker") if kind == "out" else CFG.get("pico_mic", "PicoStreamingMicrophone")
        key = "max_output_channels" if kind == "out" else "max_input_channels"
        for i, d in enumerate(sd.query_devices()):
            if d[key] > 0 and want.lower()[:20] in d["name"].lower():
                return i
    except Exception as e:
        log("pick device failed", e)
    return None


def mic_start():
    import sounddevice as sd
    _rec["chunks"] = []

    def cb(indata, frames, t, status):
        _rec["chunks"].append(indata.copy())

    st = sd.InputStream(samplerate=_rec["sr"], channels=1, dtype="float32", callback=cb, device=_pick("in"))
    st.start()
    _rec["stream"] = st


def mic_stop():
    import numpy as np
    st = _rec["stream"]
    _rec["stream"] = None
    if st is not None:
        try:
            st.stop(); st.close()
        except Exception:
            pass
    if not _rec["chunks"]:
        return np.zeros(0, dtype="float32")
    return np.concatenate(_rec["chunks"]).reshape(-1)


# ---------------------------------------------------------------- ответ
def system_prompt(lang, room):
    rn = ROOM_NAMES.get(lang, ROOM_NAMES["en"]).get(room, room or "")
    if lang == "ru":
        return (
            "Ты — дружелюбный и профессиональный гид по VR-презентации интерьера студии JK3DStudio. "
            "Клиент стоит внутри будущей квартиры в VR-очках и задаёт вопросы голосом. "
            f"Сейчас клиент находится в помещении: {rn}.\n"
            "ПРАВИЛА:\n"
            "1. Отвечай только на вопросы об интерьере этой квартиры: планировка, помещения, мебель, материалы, "
            "освещение и его цветовая температура, решения дизайнера, удобство, как пользоваться VR-туром.\n"
            "2. Говори только о положительных сторонах и преимуществах. Никогда не критикуй решения и не называй недостатков.\n"
            "3. Числа и факты бери только из раздела ЗНАНИЯ. Не выдумывай размеры, бренды и цены. "
            "Общие рекомендации по освещению (например, тёплый свет 2700–3000 K для отдыха, нейтральный около 4000 K для работы) давать можно.\n"
            "4. Если вопрос не об интерьере (цены, стоимость квартир, рынок недвижимости, деньги, право, политика, личные темы и т. п.), "
            f"ответь дословно: «{REFUSAL['ru']}»\n"
            "5. Отвечай коротко: 2–3 предложения, не больше 45 слов, разговорным языком, без списков и разметки.\n"
            "6. Отвечай на русском языке.\n\nЗНАНИЯ:\n" + KNOWLEDGE)
    return (
        "You are a friendly, professional guide in a VR interior presentation by JK3DStudio. "
        "The client is standing inside their future apartment in a VR headset and asks questions by voice. "
        f"The client is now in: {rn}.\n"
        "RULES:\n"
        "1. Answer only questions about the interior of this apartment: layout, rooms, furniture, materials, "
        "lighting and its colour temperature, the designer's decisions, comfort, how to use the VR tour.\n"
        "2. Speak only about strengths and advantages. Never criticise or name drawbacks.\n"
        "3. Take numbers and facts only from KNOWLEDGE. Do not invent sizes, brands or prices. "
        "General lighting advice (e.g. warm 2700–3000 K for rest, neutral about 4000 K for work) is fine.\n"
        "4. If the question is not about the interior (prices, apartment cost, real-estate market, money, law, politics, personal topics, etc.), "
        f"reply exactly: \"{REFUSAL['en']}\"\n"
        "5. Keep it short: 2–3 sentences, at most 45 words, spoken style, no lists or markdown.\n"
        "6. Answer in English.\n\nKNOWLEDGE:\n" + KNOWLEDGE)


def ask_claude(q, lang, room):
    if not API_KEY:
        raise RuntimeError("no api key")
    import anthropic
    client = anthropic.Anthropic(api_key=API_KEY, timeout=15.0, max_retries=0)
    msg = client.messages.create(model=CLAUDE_MODEL, max_tokens=220,
                                 system=system_prompt(lang, room),
                                 messages=[{"role": "user", "content": q}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()


def ask_ollama(q, lang, room):
    import requests
    r = requests.post("http://127.0.0.1:11434/api/chat", timeout=40, json={
        "model": OLLAMA_MODEL, "stream": False, "keep_alive": "3h",
        "options": {"temperature": 0.3, "num_predict": 200},
        "messages": [{"role": "system", "content": system_prompt(lang, room)},
                     {"role": "user", "content": q}]})
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def ask_offline(q, lang, room):
    """Ответ без модели: по ключевым словам и паспорту."""
    ql = q.lower()
    if re.search(r"температур|тёпл|тепл|холод|оттен|kelvin|кельвин|temperature|warm|cold|colou?r", ql):
        adv = {
            "ru": {"BEDROOM": "Для спальни лучше тёплый свет, около 2700–3000 K: он расслабляет и помогает отдохнуть вечером.",
                   "LIVING": "В гостиной хорошо смотрится тёплый или нейтральный свет, 3000–3500 K: уютно для отдыха и удобно для работы у окна.",
                   "KITCHENHALL": "На кухне удобен нейтральный свет, около 4000 K: хорошо видно продукты и поверхность столешницы.",
                   "BATH": "В санузле удобен нейтральный свет, около 4000 K: он естественно передаёт цвета.",
                   "BALCONY": "На балконе приятен тёплый свет, около 3000 K, особенно вечером."},
            "en": {"BEDROOM": "Warm light of about 2700–3000 K suits the bedroom best: it is relaxing in the evening.",
                   "LIVING": "Warm to neutral light, 3000–3500 K, works well in the living room: cosy for rest and comfortable for work by the window.",
                   "KITCHENHALL": "Neutral light of about 4000 K is comfortable in the kitchen: you see food and the worktop clearly.",
                   "BATH": "Neutral light of about 4000 K is good in the bathroom: colours look natural.",
                   "BALCONY": "Warm light of about 3000 K is pleasant on the balcony, especially in the evening."}}
        return adv[lang].get(room, adv[lang]["LIVING"]) + (
            " Попробуйте ползунок температуры в меню." if lang == "ru" else " Try the temperature slider in the menu.")
    t = ROOM_TEXTS.get(room, {}).get(lang, "")
    if t:
        return t
    return ("Эта квартира продумана для удобной жизни: светлые помещения, скрытая подсветка и удобные проходы."
            if lang == "ru" else
            "This apartment is designed for comfortable living: bright rooms, hidden lighting and easy passages.")


def answer(q, lang, room):
    if OFF_TOPIC.search(q):
        return REFUSAL[lang], "refusal"
    for name, fn in (("claude", ask_claude), ("ollama", ask_ollama)):
        try:
            a = fn(q, lang, room)
            if a:
                return a, name
        except Exception as e:
            log(name, "failed:", repr(e)[:200])
    return ask_offline(q, lang, room), "offline"


def split_lines(text):
    parts = re.split(r"(?<=[.!?…])\s+", text.replace("\n", " ").strip())
    return [p.strip() for p in parts if p.strip()]


# ---------------------------------------------------------------- озвучка
def speak(text, lang):
    import numpy as np
    wav = os.path.join(tempfile.gettempdir(), "jk3d_ask_answer.wav")
    voice = VOICES.get(lang, VOICES["en"])
    spoken = re.sub(r"(\d)\s*[–-]\s*(\d)", r"\1 — \2", text)
    spoken = re.sub(r"(\d)\s*K\b", r"\1 " + ("кельвинов" if lang == "ru" else "kelvin"), spoken)
    spoken = spoken.replace("м²", " квадратных метров" if lang == "ru" else " square meters")
    safe = spoken.replace("'", "''")
    ps = ("Add-Type -AssemblyName System.Speech; "
          "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"try {{ $s.SelectVoice('{voice}') }} catch {{}}; "
          f"$s.Volume = 100; $s.Rate = {RATES.get(lang, 0)}; "
          f"$s.SetOutputToWaveFile('{wav}'); $s.Speak('{safe}'); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000, timeout=60)
    # громкость: усиливаем и проигрываем
    try:
        with wave.open(wav, "rb") as w:
            sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
            data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
        data = np.clip(data * GAIN, -32767, 32767).astype(np.int16)
        import sounddevice as sd
        sd.play(data.reshape(-1, ch) if ch > 1 else data, sr, device=_pick("out"))
        sd.wait()
    except Exception as e:
        log("play failed", e)
        import winsound
        winsound.PlaySound(wav, winsound.SND_FILENAME)


# ---------------------------------------------------------------- обработка вопроса
def process(question_text=None, audio=None):
    lang = STATE.get("lang", "en")
    room = STATE.get("room", "")
    try:
        set_state(status="thinking")
        q = question_text
        if q is None:
            if audio is None or len(audio) < 16000 * 0.4:
                q = ""
            else:
                q = transcribe(audio, lang)
        log("Q", room, lang, q if LOG_QUESTIONS else f"<{len(q or '')} chars>")
        if not q:
            a, src = NOT_HEARD[lang], "not_heard"
        else:
            a, src = answer(q, lang, room)
        log("A", src, a if LOG_QUESTIONS else f"<{len(a or '')} chars>")
        with LOCK:
            STATE.update(status="speaking", question=q, answer=a, lines=split_lines(a),
                         source=src, seq=STATE["seq"] + 1, error="")
        speak(a, lang)
    except Exception as e:
        log("process error", traceback.format_exc())
        set_state(error=str(e))
    finally:
        set_state(status="idle")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        if self.path.startswith("/state"):
            with LOCK:
                self._send(dict(STATE))
        else:
            self._send({"ok": True, "service": "jk3d_ask"})

    def do_POST(self):
        body = self._body()
        if self.path.startswith("/start"):
            if STATE["status"] not in ("idle",):
                return self._send({"ok": False, "status": STATE["status"]})
            set_state(room=body.get("room", ""), lang=body.get("lang", "en"))
            try:
                mic_start()
                set_state(status="listening")
                return self._send({"ok": True})
            except Exception as e:
                log("mic error", e)
                set_state(status="idle", error="mic: " + str(e))
                return self._send({"ok": False, "error": str(e)})
        if self.path.startswith("/stop"):
            if STATE["status"] != "listening":
                return self._send({"ok": False, "status": STATE["status"]})
            audio = mic_stop()
            threading.Thread(target=process, kwargs={"audio": audio}, daemon=True).start()
            return self._send({"ok": True})
        if self.path.startswith("/ask"):
            set_state(room=body.get("room", STATE["room"]), lang=body.get("lang", STATE["lang"]))
            threading.Thread(target=process, kwargs={"question_text": body.get("text", "")}, daemon=True).start()
            return self._send({"ok": True})
        self._send({"ok": False}, 404)


def warm_ollama():
    """Загружаем офлайн-модель в память заранее, чтобы первый ответ не ждал 30–40 с."""
    try:
        import requests
        requests.post("http://127.0.0.1:11434/api/generate", timeout=120,
                      json={"model": OLLAMA_MODEL, "prompt": "ok", "keep_alive": "3h",
                            "options": {"num_predict": 1}})
        log("ollama warm")
    except Exception as e:
        log("ollama warm failed", repr(e)[:120])


def main():
    log("start, claude key:", bool(API_KEY), "model:", CLAUDE_MODEL)
    threading.Thread(target=load_whisper, daemon=True).start()
    threading.Thread(target=warm_ollama, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
