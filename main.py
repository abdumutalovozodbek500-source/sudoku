# Railway uchun: main.py + index.html. TOKEN - Variables bo'limida.
import os, random, secrets, sqlite3, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import json, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

TOKEN = os.environ.get("TOKEN", "")            # Railway > Variables
DOMEN = os.environ.get("RAILWAY_PUBLIC_DOMAIN")
OYIN = f"https://{DOMEN}/" if DOMEN else ""


class types:                   # Telegram tugmalari
    class InlineKeyboardButton:
        def __init__(self, text, callback_data):
            self.d = {"text": text, "callback_data": callback_data}

    class InlineKeyboardMarkup:
        def __init__(self):
            self.keyboard = []

        def add(self, *tugmalar):
            self.keyboard.append(list(tugmalar))


def obyekt(x):                 # JSON -> m.chat.id ko'rinishi
    if isinstance(x, dict):
        o = SimpleNamespace(text=None, data=None)
        for k, v in x.items():
            setattr(o, "from_user" if k == "from" else k, obyekt(v))
        return o
    return [obyekt(v) for v in x] if isinstance(x, list) else x


class Bot:
    def __init__(self, token):
        self.url = f"https://api.telegram.org/bot{token}/"
        self.xabarlar, self.tugmalar, self.tinglovchi = [], [], []

    def api(self, usul, **p):
        so_rov = urllib.request.Request(self.url + usul, json.dumps(p).encode(),
                                        {"Content-Type": "application/json"})
        with urllib.request.urlopen(so_rov, timeout=40) as j:
            return json.load(j)["result"]

    def send_message(self, chat, text, parse_mode=None, reply_markup=None):
        p = {"chat_id": chat, "text": text}
        if parse_mode:
            p["parse_mode"] = parse_mode
        if reply_markup:
            p["reply_markup"] = {"inline_keyboard": [[t.d for t in q] for q in reply_markup.keyboard]}
        self.api("sendMessage", **p)

    def reply_to(self, m, text):
        self.send_message(m.chat.id, text)

    def get_me(self):
        return obyekt(self.api("getMe"))

    def answer_callback_query(self, i, text=""):
        self.api("answerCallbackQuery", callback_query_id=i, text=text)

    def set_update_listener(self, f):
        self.tinglovchi.append(f)

    def message_handler(self, commands=None, regexp=None, func=None):
        def qosh(f):
            self.xabarlar.append((commands, regexp, func, f))
            return f
        return qosh

    def callback_query_handler(self, func):
        def qosh(f):
            self.tugmalar.append((func, f))
            return f
        return qosh

    def ishla(self, u):
        try:
            if "callback_query" in u:
                c = obyekt(u["callback_query"])
                for func, f in self.tugmalar:
                    if func(c):
                        return f(c)
            elif "message" in u:
                m = obyekt(u["message"])
                for t in self.tinglovchi:
                    t([m])
                matn = m.text or ""
                bosh = matn.split()[0] if matn.split() else ""
                buyruq = bosh[1:].split("@")[0] if bosh.startswith("/") else None
                for commands, regexp, func, f in self.xabarlar:
                    if commands and buyruq not in commands:
                        continue
                    if regexp and not re.search(regexp, matn):
                        continue
                    if func and not func(m):
                        continue
                    return f(m)
        except Exception as e:
            print("Xato:", e)

    def infinity_polling(self):
        keyingi, hovuz = 0, ThreadPoolExecutor(8)
        while True:
            try:
                for u in self.api("getUpdates", offset=keyingi, timeout=25):
                    keyingi = u["update_id"] + 1
                    hovuz.submit(self.ishla, u)
            except Exception as e:
                print("Ulanish xatosi:", e)
                time.sleep(3)


YUTUQ, JARIMA, BOSH = 5, -3, 40   # BOSH = bo'sh kataklar soni (qiyinlik)
QULF = threading.RLock()
db = sqlite3.connect(os.path.join(os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", "."), "sudoku.db"), check_same_thread=False)
db.execute("""CREATE TABLE IF NOT EXISTS oyin(
    id INTEGER PRIMARY KEY, user_id INTEGER, masala TEXT UNIQUE,
    javob TEXT, holat TEXT, status TEXT DEFAULT 'faol')""")
db.execute("CREATE TABLE IF NOT EXISTS tanga(user_id INTEGER PRIMARY KEY, soni INTEGER)")
db.execute("CREATE TABLE IF NOT EXISTS ism(user_id INTEGER PRIMARY KEY, nom TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS duel(kod TEXT PRIMARY KEY, egasi INTEGER, ochiq INTEGER DEFAULT 1)")
db.execute("CREATE TABLE IF NOT EXISTS duel_oyin(oyin_id INTEGER PRIMARY KEY, kod TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS yashirin(user_id INTEGER PRIMARY KEY)")
db.commit()


def tanga_qosh(uid, n):
    with QULF, db:
        db.execute("INSERT OR IGNORE INTO tanga VALUES(?,0)", (uid,))
        db.execute("UPDATE tanga SET soni=soni+? WHERE user_id=?", (n, uid))


def yechimlar(g, limit=2):
    """Yechimlar sonini sanaydi (limitgacha)."""
    eng = None
    for i in range(81):
        if g[i] == 0:
            r, c = divmod(i, 9)
            band = set(g[r*9:r*9+9]) | set(g[c::9])
            for x in range(r//3*3, r//3*3+3):
                band |= set(g[x*9+c//3*3:x*9+c//3*3+3])
            mumkin = [d for d in range(1, 10) if d not in band]
            if eng is None or len(mumkin) < len(eng[1]):
                eng = (i, mumkin)
                if len(mumkin) < 2:
                    break
    if eng is None:
        return 1
    i, mumkin = eng
    soni = 0
    for d in mumkin:
        g[i] = d
        soni += yechimlar(g, limit - soni)
        g[i] = 0
        if soni >= limit:
            break
    return soni


def yarat():
    def tartib():
        return [g*3+i for g in random.sample(range(3), 3) for i in random.sample(range(3), 3)]
    q, u, r = tartib(), tartib(), random.sample(range(1, 10), 9)
    javob = [r[(3*(a % 3) + a//3 + b) % 9] for a in q for b in u]
    g, bosh = javob[:], 0
    for i in random.sample(range(81), 81):
        eski, g[i] = g[i], 0
        if yechimlar(g[:]) == 1:      # yechim yagona bo'lib qolsin
            bosh += 1
            if bosh == BOSH:
                break
        else:
            g[i] = eski
    return "".join(map(str, g)), "".join(map(str, javob))


def faol(uid):
    with QULF:
        return db.execute("SELECT id,masala,javob,holat FROM oyin "
                          "WHERE user_id=? AND status='faol'", (uid,)).fetchone()


def yangi(uid):
    with QULF:
        if faol(uid):
            return
        while True:
            masala, javob = yarat()
            try:                      # UNIQUE: bir xil masala ikki marta berilmaydi
                with db:
                    db.execute("INSERT INTO oyin(user_id,masala,javob,holat) VALUES(?,?,?,?)",
                               (uid, masala, javob, masala))
                return
            except sqlite3.IntegrityError:
                pass


def duel_och(uid):
    kod = secrets.token_hex(6)
    with QULF, db:
        db.execute("UPDATE duel SET ochiq=0 WHERE egasi=?", (uid,))   # eski taklif bekor
        db.execute("INSERT INTO duel(kod,egasi) VALUES(?,?)", (kod, uid))
    return kod


def duel_qoshil(kod, uid):
    """(egasi, xato) qaytaradi. Ikkala o'yinchiga bir xil masala beriladi."""
    with QULF:
        d = db.execute("SELECT egasi FROM duel WHERE kod=? AND ochiq=1", (kod,)).fetchone()
        if not d:
            return None, "Bu taklif eskirgan yoki band."
        egasi = d[0]
        if egasi == uid:
            return None, "Havolani o'zingiz emas, do'stingiz ochishi kerak."
        if faol(uid):
            return None, "Avval joriy o'yinni tugating (/tekshir yoki /taslim), keyin havolani qayta oching."
        if faol(egasi):
            return None, "Do'stingiz hozir boshqa o'yinda. Birozdan keyin urinib ko'ring."
        masala, javob = yarat()
        with db:
            for u, m in ((egasi, masala), (uid, masala + "#" + kod)):   # #kod: UNIQUE uchun
                oid = db.execute("INSERT INTO oyin(user_id,masala,javob,holat) VALUES(?,?,?,?)",
                                 (u, m, javob, masala)).lastrowid
                db.execute("INSERT INTO duel_oyin VALUES(?,?)", (oid, kod))
            db.execute("UPDATE duel SET ochiq=0 WHERE kod=?", (kod,))
        return egasi, None


def raqib(oyin_id):
    """Duel bo'lsa, raqibning (oyin_id, user_id) juftligi."""
    return db.execute("""SELECT o.id, o.user_id FROM duel_oyin a
        JOIN duel_oyin b ON b.kod=a.kod AND b.oyin_id!=a.oyin_id
        JOIN oyin o ON o.id=b.oyin_id
        WHERE a.oyin_id=? AND o.status='faol'""", (oyin_id,)).fetchone()


ONLINE_VAQT = 300     # oxirgi 5 daqiqada botga yozganlar "online"
korindi, chaqiruv = {}, {}


def online_royxat(uid, qidiruv=""):
    chegara = time.time() - ONLINE_VAQT
    with QULF:
        qator = db.execute("SELECT user_id,nom FROM ism WHERE user_id NOT IN "
                           "(SELECT user_id FROM yashirin)").fetchall()
    r = [(u, n) for u, n in qator if u != uid and korindi.get(u, 0) > chegara
         and qidiruv.casefold() in n.casefold()]
    return sorted(r, key=lambda x: -korindi[x[0]])


def chiz(holat):
    s = "    1 2 3   4 5 6   7 8 9\n"
    for r in range(9):
        if r in (3, 6):
            s += "    ------+-------+------\n"
        q = [x if x != "0" else "." for x in holat[r*9:r*9+9]]
        s += f"{r+1}   " + " | ".join(" ".join(q[i:i+3]) for i in (0, 3, 6)) + "\n"
    return "<pre>" + s + "</pre>"


def reyting(uid):
    """Top 10 va foydalanuvchining o'rni (sudokudan yig'ilgan tanga bo'yicha)."""
    with QULF:
        qator = db.execute("""
            SELECT o.user_id, COALESCE(i.nom,'O''yinchi'),
                   SUM(CASE o.status WHEN 'yutdi' THEN ? ELSE ? END) AS ball,
                   SUM(o.status='yutdi') AS galaba
            FROM oyin o LEFT JOIN ism i ON i.user_id=o.user_id
            WHERE o.status!='faol'
            GROUP BY o.user_id ORDER BY ball DESC, galaba DESC, o.user_id""",
            (YUTUQ, JARIMA)).fetchall()
    if not qator:
        return "Reyting hali bo'sh. /sudoku"
    matn = "🏆 Sudoku reytingi\n\n"
    for n, (u, nom, ball, galaba) in enumerate(qator, 1):
        if n <= 10 or u == uid:
            if n > 11:
                matn += "...\n"
            matn += f"{n}. {nom}{' (siz)' if u == uid else ''}: {ball} tanga, {galaba} g'alaba\n"
    return matn


def sudoku_ulash(bot, tanga_funksiya=tanga_qosh):
    def yubor(chat, holat, matn=""):
        oyin = faol(chat)
        if OYIN and oyin and holat != oyin[2]:        # faol o'yin: o'yin oynasi tugmasi
            return bot.api("sendMessage", chat_id=chat,
                text=("⚔️ Duel! " if matn.startswith("⚔️") else "") + "Pastdagi tugmani bosing. 3 ta xato - yutqazasiz.",
                reply_markup={"resize_keyboard": True, "keyboard": [[{"text": "🎮 Sudokuni ochish",
                              "web_app": {"url": OYIN + "?p=" + oyin[1][:81]}}]]})
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("🟢 Online o'yinchilar", callback_data="sd:o:0"))
        bot.send_message(chat, chiz(holat) + matn, parse_mode="HTML", reply_markup=kb)

    def tugat(oyin_id, status):
        with QULF, db:                # tanga ikki marta berilmasligi uchun
            return db.execute("UPDATE oyin SET status=? WHERE id=? AND status='faol'",
                              (status, oyin_id)).rowcount == 1

    @bot.message_handler(commands=["sudoku"])
    def boshla(m):
        uid = m.from_user.id
        with QULF, db:
            db.execute("INSERT OR REPLACE INTO ism VALUES(?,?)", (uid, m.from_user.first_name))
        yangi(uid)
        yubor(m.chat.id, faol(uid)[3],
              "Kiritish: qator, ustun, raqam. Masalan: 135 (1-qator, 3-ustunga 5).\n"
              "Bir nechtasini birga yozish mumkin: 135 247. O'chirish: 130\n"
              f"/tekshir - javobni topshirish (to'g'ri +{YUTUQ}, xato {JARIMA})\n"
              f"/taslim - taslim bo'lish ({JARIMA})\n"
              "/duel - do'st bilan bellashish\n"
              "/online - online o'yinchilar, /yashirin - ro'yxatdan yashirinish\n"
              "/sudoku_reyting - eng yaxshi o'yinchilar")

    @bot.message_handler(regexp=r"^\s*([1-9][1-9][0-9]\s*)+$",
                         func=lambda m: faol(m.from_user.id) is not None)
    def yoz(m):
        with QULF:
            oyin = faol(m.from_user.id)
            if not oyin:
                return
            oid, masala, _, holat = oyin
            h, xato = list(holat), []
            for t in m.text.split():
                if len(t) != 3:
                    xato.append(t)
                    continue
                i = (int(t[0])-1)*9 + int(t[1])-1
                if masala[i] != "0":
                    xato.append(t)
                else:
                    h[i] = t[2]
            holat = "".join(h)
            with db:
                db.execute("UPDATE oyin SET holat=? WHERE id=?", (holat, oid))
        yubor(m.chat.id, holat, f"Qabul qilinmadi: {' '.join(xato)}" if xato else "")

    def xabar(chat, matn):
        try:
            bot.send_message(chat, matn)
        except Exception:
            pass                      # raqib botni bloklagan bo'lishi mumkin

    def yakunla(uid, oid, yutdi, status):
        """O'yinni yopadi, duelda raqibga teskari natija beradi."""
        with QULF:
            r = raqib(oid)
            if not tugat(oid, status):
                return False
            tanga_funksiya(uid, YUTUQ if yutdi else JARIMA)
            if r and tugat(r[0], "yutqazdi" if yutdi else "yutdi"):
                tanga_funksiya(r[1], JARIMA if yutdi else YUTUQ)
            else:
                r = None
        if r:
            xabar(r[1], f"Duel tugadi. " + (f"Do'stingiz birinchi yechdi: {JARIMA} tanga" if yutdi
                  else f"Do'stingiz yutqazdi, siz yutdingiz: {YUTUQ:+d} tanga"))
        return True

    @bot.message_handler(commands=["tekshir"])
    def tekshir(m):
        oyin = faol(m.from_user.id)
        if not oyin:
            return bot.reply_to(m, "Faol o'yin yo'q. /sudoku")
        oid, _, javob, holat = oyin
        if "0" in holat:
            return bot.reply_to(m, f"Hali {holat.count('0')} ta katak bo'sh.")
        yutdi = holat == javob
        if yakunla(m.from_user.id, oid, yutdi, "yutdi" if yutdi else "yutqazdi"):
            bot.reply_to(m, f"{'🎉 Yutdingiz!' if yutdi else '❌ Xato.'} {YUTUQ if yutdi else JARIMA:+d} tanga")

    @bot.message_handler(commands=["taslim"])
    def taslim(m):
        oyin = faol(m.from_user.id)
        if oyin and yakunla(m.from_user.id, oyin[0], False, "taslim"):
            yubor(m.chat.id, oyin[2], f"To'g'ri javob shu. {JARIMA} tanga")

    def ism_saqla(user):
        with QULF, db:
            db.execute("INSERT OR REPLACE INTO ism VALUES(?,?)", (user.id, user.first_name))

    @bot.message_handler(commands=["duel"])
    def duel(m):
        uid = m.from_user.id
        if faol(uid):
            return bot.reply_to(m, "Avval joriy o'yinni tugating (/tekshir yoki /taslim).")
        ism_saqla(m.from_user)
        havola = f"https://t.me/{bot.get_me().username}?start=duel_{duel_och(uid)}"
        bot.send_message(m.chat.id, f"Bu havolani do'stingizga yuboring:\n{havola}")

    @bot.message_handler(func=lambda m: (m.text or "").startswith("/start duel_"))
    def qoshil(m):
        uid = m.from_user.id
        ism_saqla(m.from_user)
        egasi, xato = duel_qoshil(m.text.split("duel_", 1)[1], uid)
        if xato:
            return bot.reply_to(m, xato)
        boshlandi(egasi, uid)

    def boshlandi(egasi, mehmon):
        for u in (egasi, mehmon):
            try:
                yubor(u, faol(u)[3], "⚔️ Duel boshlandi! Birinchi to'g'ri yechgan yutadi. "
                      "Raqam kiritish: 135, topshirish: /tekshir")
            except Exception:
                pass

    @bot.message_handler(commands=["sudoku_reyting"])
    def korsat(m):
        bot.send_message(m.chat.id, reyting(m.from_user.id))

    def eshit(xabarlar):              # botga yozilgan har bir xabar
        for m in xabarlar:
            if m.from_user:
                korindi[m.from_user.id] = time.time()
    bot.set_update_listener(eshit)

    def royxat(chat, uid, qidiruv=""):
        r = online_royxat(uid, qidiruv)
        if not r:
            return bot.send_message(chat, "Hozir mos online o'yinchi topilmadi.")
        kb = types.InlineKeyboardMarkup()
        for u, nom in r[:20]:
            belgi = "🎮" if faol(u) else "🟢"
            kb.add(types.InlineKeyboardButton(f"{belgi} {nom}", callback_data=f"sd:t:{u}"))
        bot.send_message(chat, f"Online: {len(r)} kishi. Chaqirish uchun ismni bosing.\n"
                         "Qidirish: /qidir Ali", reply_markup=kb)

    @bot.message_handler(commands=["online", "qidir"])
    def online(m):
        ism_saqla(m.from_user)
        korindi[m.from_user.id] = time.time()
        qism = m.text.split(maxsplit=1)
        royxat(m.chat.id, m.from_user.id, qism[1].strip() if len(qism) > 1 else "")

    @bot.message_handler(commands=["yashirin"])
    def yashirin(m):
        uid = m.from_user.id
        with QULF, db:
            if db.execute("DELETE FROM yashirin WHERE user_id=?", (uid,)).rowcount:
                matn = "Endi online ro'yxatda ko'rinasiz."
            else:
                db.execute("INSERT INTO yashirin VALUES(?)", (uid,))
                matn = "Endi online ro'yxatda ko'rinmaysiz."
        bot.reply_to(m, matn)

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("sd:"))
    def bosildi(c):
        uid = c.from_user.id
        korindi[uid] = time.time()
        ism_saqla(c.from_user)
        _, amal, qiymat = c.data.split(":")
        javob = ""
        if amal == "o":
            royxat(uid, uid)
        elif amal == "t":
            u = int(qiymat)
            if faol(uid):
                javob = "Avval joriy o'yinni tugating."
            elif faol(u):
                javob = "U hozir o'ynayapti."
            elif time.time() - chaqiruv.get((uid, u), 0) < 60:
                javob = "Chaqiruv yuborilgan, biroz kuting."
            else:
                chaqiruv[(uid, u)] = time.time()
                kod = duel_och(uid)
                kb = types.InlineKeyboardMarkup()
                kb.add(types.InlineKeyboardButton("✅ Qabul", callback_data=f"sd:q:{kod}"),
                       types.InlineKeyboardButton("❌ Rad", callback_data=f"sd:r:{kod}"))
                try:
                    bot.send_message(u, f"⚔️ {c.from_user.first_name} sizni sudoku dueliga chaqiryapti!",
                                     reply_markup=kb)
                    javob = "Chaqiruv yuborildi."
                except Exception:
                    javob = "Yuborib bo'lmadi."
        elif amal == "q":
            egasi, xato = duel_qoshil(qiymat, uid)
            javob = xato or "Duel boshlandi!"
            if not xato:
                boshlandi(egasi, uid)
        elif amal == "r":
            with QULF, db:
                d = db.execute("SELECT egasi FROM duel WHERE kod=? AND ochiq=1", (qiymat,)).fetchone()
                db.execute("UPDATE duel SET ochiq=0 WHERE kod=?", (qiymat,))
            if d:
                xabar(d[0], f"{c.from_user.first_name} chaqiruvni rad etdi.")
            javob = "Rad etildi."
        bot.answer_callback_query(c.id, javob)


class Sahifa(BaseHTTPRequestHandler):
    def do_GET(self):                     # faqat o'yin sahifasi beriladi
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"), "rb") as f:
            html = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, *a):
        pass


bot = Bot(TOKEN)
sudoku_ulash(bot)


@bot.message_handler(func=lambda m: getattr(m, "web_app_data", None) is not None)
def natija(m):
    uid = m.from_user.id
    x = json.loads(m.web_app_data.data)
    with QULF:
        oyin = faol(uid)
        if not oyin or x.get("m") != oyin[1][:81]:
            return
        with db:
            db.execute("UPDATE oyin SET holat=? WHERE id=?",
                       (oyin[2] if x.get("h") == oyin[2] else "x" * 81, oyin[0]))
    for commands, _, _, f in bot.xabarlar:
        if commands and "tekshir" in commands:
            return f(m)


@bot.message_handler(commands=["start"])
def start(m):
    bot.send_message(m.chat.id, "Salom! O'ynash: /sudoku\nDo'stlar: /online yoki /duel")


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("TOKEN o'zgaruvchisi yo'q")
    server = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8080))), Sahifa)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Bot ishga tushdi:", bot.get_me().username)
    bot.infinity_polling()
