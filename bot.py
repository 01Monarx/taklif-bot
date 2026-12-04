import asyncio, sqlite3, secrets, base64, json, html, os
from datetime import datetime, timedelta, timezone
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, CommandObject, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (Message, CallbackQuery, InlineKeyboardMarkup,
    InlineKeyboardButton, WebAppInfo)

TOKEN = os.getenv("TOKEN", "")
CARD = os.getenv("CARD", "")
ADMIN_ID = 5759668316
ADMIN_USER = "@karimovich_n01"
SITE = "https://01monarx.github.io/taklif/"
FREE_LIMIT = 3
JOKE_PRICE = 2000
SNOWMAN_FREE_TOTAL = 50
SNOWMAN_PRICE = 5000

if not TOKEN:
    raise RuntimeError("TOKEN topilmadi! Koyeb da Environment Variables ga TOKEN qo'y")
bot = Bot(TOKEN)
dp = Dispatcher()

db = sqlite3.connect("orders2.db")
db.execute("""create table if not exists orders(
    id text primary key, uid int, uname text, typ text, tarif text,
    to_name text, from_name text, text text, design int, receipt text,
    status text default 'draft', created text default current_timestamp)""")
try:
    db.execute("alter table orders add column opened int default 0")
except sqlite3.OperationalError:
    pass
try:
    db.execute("alter table orders add column joke int default 0")
except sqlite3.OperationalError:
    pass
try:
    db.execute("alter table orders add column notified int default 0")
    db.execute("update orders set notified=1")
    db.commit()
except sqlite3.OperationalError:
    pass
db.execute("""create table if not exists users(
    uid int primary key, uname text,
    first_seen text default current_timestamp,
    last_seen text default current_timestamp)""")
db.commit()

TYPE_NAME = {"meet": "Uchrashuv", "know": "Tanishuv", "sorry": "Kechirim",
             "bday": "Tug'ilgan kun", "snowman": "Snowman dance"}
TARIF_NAME = {"free": "Tekin", "std": "Standart", "prem": "Premium",
              "vip": "VIP", "snowman": "Snowman"}
ICON = {"done": "🆓", "approved": "✅", "pending": "⏳",
        "awaiting": "💬", "rejected": "❌"}

def fmt_time(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M")
    except Exception:
        return s or "?"

def who(uid, uname):
    return f'<a href="tg://user?id={uid}">{html.escape(uname or str(uid))}</a>'

def line_info(typ, tarif, design, joke=0):
    s = f"{TYPE_NAME.get(typ, typ)} · {TARIF_NAME.get(tarif, tarif)} · №{design or '-'}"
    return s + (" · 😜 hazil" if joke else "")

def names(fr, to):
    return f"✉️ Kimdan: {html.escape(fr or '?')} ➜ Kimga: {html.escape(to or '?')}"

async def notify_loop():
    while True:
        try:
            rows = db.execute(
                "select id,uid,uname,typ,tarif,design,from_name,to_name,"
                "datetime(created,'+5 hours') "
                "from orders where status='done' and notified=0 order by created"
            ).fetchall()
            for oid, uid, uname, typ, tarif, design, fr, to, cr in rows:
                await bot.send_message(
                    ADMIN_ID,
                    f"🆓 Yangi tekin taklif\n👤 {who(uid, uname)} (ID {uid})\n"
                    f"{names(fr, to)}\n"
                    f"📂 {line_info(typ, tarif, design)}\n🕒 {fmt_time(cr)}",
                    parse_mode="HTML")
                db.execute("update orders set notified=1 where id=?", (oid,))
                db.commit()
        except Exception as e:
            print("notify xato:", e)
        await asyncio.sleep(10)

_notify_started = False

@dp.startup()
async def _on_start():
    global _notify_started
    if not _notify_started:
        _notify_started = True
        asyncio.create_task(notify_loop())

@dp.message(Command("orders"))
async def orders_cmd(m: Message, command: CommandObject):
    if m.from_user.id != ADMIN_ID:
        return
    a = (command.args or "").strip()
    page = max(int(a), 1) if a.isdigit() else 1
    q = db.execute
    total = q("select count(*) from orders where status in ('done','approved')").fetchone()[0]
    free = q("select count(*) from orders where status='done'").fetchone()[0]
    today = q("select count(*) from orders where status in ('done','approved') "
              "and date(datetime(created,'+5 hours'))=date('now','+5 hours')").fetchone()[0]
    rows = q("select uid,uname,typ,tarif,design,status,from_name,to_name,joke,"
             "datetime(created,'+5 hours') "
             "from orders where status!='draft' order by created desc limit 16 offset ?",
             ((page - 1) * 15,)).fetchall()
    out = [f"📊 Tayyor takliflar: {total} (tekin {free}, pullik {total - free}), bugun: {today}", ""]
    for uid, uname, typ, tarif, design, status, fr, to, joke, cr in rows[:15]:
        out.append(f"{ICON.get(status, '•')} {fmt_time(cr)} — {who(uid, uname)}\n"
                   f"   {names(fr, to)}\n"
                   f"   {line_info(typ, tarif, design, joke)}")
    if not rows:
        out.append("Hozircha buyurtma yo'q.")
    if len(rows) > 15:
        out.append(f"\nKeyingi sahifa: /orders {page + 1}")
    out.append("\n🆓 tekin · ✅ pullik tasdiqlangan · ⏳ chek kutilmoqda · 💬 to'lov kutilmoqda · ❌ rad")
    await m.answer("\n".join(out), parse_mode="HTML")

@dp.message(Command("users"))
async def users_count(m: Message):
    if m.from_user.id != ADMIN_ID:
        return
    n = db.execute("select count(*) from (select uid from users union select distinct uid from orders)").fetchone()[0]
    await m.answer(f"Botda jami start bosgan: {n} ta")

@dp.message(Command("send"))
async def broadcast(m: Message):
    if m.from_user.id != ADMIN_ID:
        return
    text = m.text.replace("/send", "", 1).strip()
    if not text:
        return await m.answer("Foydalanish: /send matn\nMisol: /send 🆕 YANGI: Snowman dance qo'shildi!")
    rows = db.execute("select uid from users union select distinct uid from orders").fetchall()
    total = len(rows)
    await m.answer(f"Yuborish boshlandi... Jami: {total} ta")
    ok = 0
    fail = 0
    for (uid,) in rows:
        try:
            await bot.send_message(uid, text)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await m.answer(f"✅ Hisobot:\n📤 Jami: {total} ta\n✅ Yetib bordi: {ok} ta\n❌ Yetib bormadi (bloklagan): {fail} ta")

TYPES = {"meet": "💌 Uchrashuvga taklif", "know": "🤝 Tanishuvga taklif",
         "sorry": "🙏 Kechirim so'rash", "bday": "🎂 Tug'ilgan kun tabrigi",
         "snowman": "⛄ Snowman dance"}

TARIFS = {"free": ("Tekin", 0), "std": ("Standart", 7000),
          "prem": ("Premium", 12000), "vip": ("VIP", 15000)}
COUNT = {"free": 1, "std": 3, "prem": 5, "vip": 10}

TARIF_INFO = """Tarifni tanlang:

Tekin - 0 so'm
1 ta oddiy dizayn, tayyor matn

Standart - 7 000 so'm
3 ta dizayn, chiroyli matn, ism yoziladi

Premium - 12 000 so'm
5 ta dizayn, link ochilganda "Ko'rildi" deb xabar keladi

VIP - 15 000 so'm
10 ta dizayn, animatsiya, o'z matningni yozsa bo'ladi (250 belgigacha), link ochilganda sana va vaqt ko'rsatiladi"""

TEXTS = {
 "meet": {
  "free": "Salom {to}! Men {fr}man. Bir marta uchrashib kofe ichsakmi?",
  "std": "{to}, salom! Men {fr}man. Seni ko'rib gaplashgim keldi. Bir marta uchrashib suhbat qursakmi? Joyini sen tanla.",
  "prem": "{to}, senga taklifim bor. Men {fr}man. Seni ko'rib bir marta uchrashgim keldi. Rozi bo'lsang Ha ni bos.",
  "vip": "{to}, senga buni yozish uchun uzoq o'yladim. Men {fr}man. Sening kulging menga yoqadi. Bir marta uchrashib yonma-yon gaplashsakmi?"},
 "know": {
  "free": "Salom {to}! Men {fr}man. Tanishsak bo'ladimi?",
  "std": "{to}, salom! Men {fr}man. Seni ko'rib tanishgim keldi. Gaplashsak bo'ladimi?",
  "prem": "{to}, men {fr}man. Sen bilan tanishmoqchiman. Rozi bo'lsang Ha ni bos, men senga yozaman.",
  "vip": "{to}, men {fr}man. Seni tanimayman, sen ham meni. Lekin tanishmasam afsuslanaman. Shu yo'lni tanladim. Javobing ijobiy bo'lsa tanishamiz."},
 "sorry": {
  "free": "{to}, kechirasanmi? Men {fr}man. Xafa qilmoqchi emasdim.",
  "std": "{to}, xafa qilganimni bilaman. Men {fr}man. Kechirasanmi? Gapni joyiga qo'yaylik.",
  "prem": "{to}, men {fr}man. Xafa bo'lganingni bilaman. Kechirasanmi? Ha ni bossang, men senga yozaman.",
  "vip": "{to}, men {fr}man. Xato qildim, tan olaman. Sening xafa bo'lganingni bilib jim turish qiyin. Bir marta gaplashaylik, hammasi avvalgidek bo'lsin."},
 "bday": {
  "free": "{to}, tug'ilgan kuning bilan! Men {fr}man. Omad tilayman.",
  "std": "{to}, tug'ilgan kuning bilan! Men {fr}man. Senga eng chiroyli kunlarni tilayman.",
  "prem": "{to}, bugun sening kuning. Tug'ilgan kuning bilan! Men {fr}man. Senga kulgu va omad tilayman.",
  "vip": "{to}, tug'ilgan kuning bilan! Men {fr}man. Bugun sening kuning, senga eng chiroyli tilaklarimni yozdim. Senga kulgu, omad va chiroyli kunlar tilayman."},
 "snowman": {
  "snowman": "{to}, qalesan? Men {fr}man. Bugun qor yog'ibdi. Kel, sen bilan Snowman danceni birga olamiz! ❄️⛄"},
}

YES_TEXT = {"meet": "🎉 {to} rozi bo'ldi!", "know": "🎉 {to} rozi bo'ldi!",
            "sorry": "💖 {to} seni kechirdi!",
            "bday": "💖 {to} tabrigingga rahmat dedi!",
            "snowman": "🎉 {to} rozi bo'ldi! Snowman dance ni olishga ketdik! ⛄"}

def make_text(typ, tarif, to, fr):
    return TEXTS[typ][tarif].format(to=to, fr=fr)

def price(p):
    return f"{p:,}".replace(",", " ") + " so'm"

def pack(d):
    return base64.urlsafe_b64encode(
        json.dumps(d, ensure_ascii=False).encode()).decode().rstrip("=")

async def link(oid):
    me = await bot.me()
    return f"https://t.me/{me.username}?start=inv_{oid}"

async def open_invite(m, oid):
    r = db.execute("select uid,typ,tarif,to_name,text,design,status,opened,joke "
                   "from orders where id=?", (oid,)).fetchone()
    if not r or r[6] not in ("done", "approved"):
        return await m.answer("Taklifnoma topilmadi 😕")
    uid, typ, tarif, to, text, design, status, opened, joke = r
    if m.from_user.id != uid and not opened:
        db.execute("update orders set opened=1 where id=?", (oid,))
        db.commit()
        if tarif == "prem":
            await bot.send_message(uid, f"Siz yuborgan taklifni {to} ko'rdi!")
        elif tarif == "snowman":
            await bot.send_message(uid, f"Siz yuborgan Snowman dance taklifni {to} ko'rdi! ⛄")
        elif tarif == "vip":
            now = datetime.now(timezone(timedelta(hours=5)))
            await bot.send_message(uid, f"Siz yuborgan taklifni {to} ko'rdi!\n"
                                   f"Sana: {now:%d.%m.%Y}\nVaqt: {now:%H:%M}")
    me = await bot.me()
    img_name = "snowman_1" if typ == "snowman" else f"{typ}_{tarif}_{design}"
    url = (SITE + "?v=" + str(int(datetime.now().timestamp())) + "&d="
           + pack({"t": text, "i": img_name, "k": tarif, "y": typ,
                   "id": oid, "b": me.username, "j": joke or 0}))
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text="💌 Taklifnomani ochish", web_app=WebAppInfo(url=url))]])
    await m.answer("Senga taklifnoma bor 💌", reply_markup=kb)

async def got_yes(m, oid):
    r = db.execute("select uid,to_name,tarif,typ from orders where id=?",
                   (oid,)).fetchone()
    if r and r[2] in ("prem", "vip", "snowman"):
        await bot.send_message(r[0], YES_TEXT[r[3]].format(to=r[1]))
        await m.answer("Javobingiz yuborildi 💖")

async def got_think(m, oid):
    r = db.execute("select uid,to_name,tarif from orders where id=?",
                   (oid,)).fetchone()
    if r and r[2] in ("prem", "vip", "snowman"):
        await bot.send_message(r[0], f"🤔 {r[1]} o'ylab ko'raman dedi.")
        await m.answer("Javobingiz yuborildi 😊")

class Form(StatesGroup):
    to = State()
    fr = State()
    choice = State()
    custom = State()

@dp.message(CommandStart())
async def start(m: Message, command: CommandObject, state: FSMContext):
    try:
        uname = f"@{m.from_user.username}" if m.from_user.username else m.from_user.full_name
        db.execute("insert into users(uid,uname,last_seen) values(?,?,current_timestamp) "
                   "on conflict(uid) do update set uname=excluded.uname, last_seen=current_timestamp",
                   (m.from_user.id, uname))
        db.commit()
    except Exception as e:
        print("users saqlash xato:", e)
    await state.clear()
    arg = command.args or ""
    if arg.startswith("inv_"):
        return await open_invite(m, arg[4:])
    if arg.startswith("yes_"):
        return await got_yes(m, arg[4:])
    if arg.startswith("think_"):
        return await got_think(m, arg[6:])
    rows = [[InlineKeyboardButton(text=n, callback_data=f"t:{k}")]
            for k, n in TYPES.items()]
    await m.answer("Qanday taklif yuboramiz?",
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data.startswith("t:"))
async def pick_type(c: CallbackQuery, state: FSMContext):
    typ = c.data[2:]
    await state.update_data(typ=typ)
    if typ == "snowman":
        await state.update_data(tarif="snowman")
        await state.set_state(Form.to)
        await c.message.answer("Kimga yuborasan? Ismini yoz. ⛄")
        await c.answer()
        return
    rows = [[InlineKeyboardButton(text=f"{n} — {price(p)}", callback_data=f"p:{k}")]
            for k, (n, p) in TARIFS.items()]
    await c.message.answer(TARIF_INFO,
                           reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await c.answer()

@dp.callback_query(F.data.startswith("p:"))
async def pick_tarif(c: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    if "typ" not in d:
        await c.answer("Qaytadan /start bosing", show_alert=True)
        return
    await state.update_data(tarif=c.data[2:])
    await state.set_state(Form.to)
    await c.message.answer("Kimga yuborasan? Ismini yoz.")
    await c.answer()

@dp.message(Form.to, F.text)
async def f_to(m: Message, state: FSMContext):
    await state.update_data(to=m.text.strip()[:40])
    await state.set_state(Form.fr)
    await m.answer("Kimni nomidan ketayapti? Ismini yoz.")

async def show_designs(msg, oid, typ, tarif):
    await msg.answer("Dizaynni tanlang 👇")
    try:
        for k in range(1, COUNT[tarif] + 1):
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                text=f"✅ {k}-dizaynni tanlash", callback_data=f"d:{oid}:{k}")]])
            await msg.answer_photo(f"{SITE}{typ}_{tarif}_{k}.jpg",
                                   caption=f"{k}-dizayn", reply_markup=kb)
    except Exception:
        await msg.answer("Bu tur uchun rasmlar hali yuklanmagan 😕")

async def snowman_finish(msg, user, state, text):
    d = await state.get_data()
    await state.clear()
    i = secrets.token_hex(4)
    uname = f"@{user.username}" if user.username else user.full_name
    cnt = db.execute("select count(*) from orders where typ='snowman' and status in ('done','approved')").fetchone()[0]
    if cnt < SNOWMAN_FREE_TOTAL:
        db.execute("insert into orders(id,uid,uname,typ,tarif,to_name,from_name,text,design,status) "
                   "values(?,?,?,?,?,?,?,?,1,'done')",
                   (i, user.id, uname, "snowman", "snowman", d["to"], d["fr"], text))
        db.commit()
        left = SNOWMAN_FREE_TOTAL - cnt - 1
        await msg.answer(f"✅ Matning tayyor:\n\n{text}")
        await msg.answer(f"🎉 Taklifing tayyor! (Bepul, yana {left} ta bepul qoldi) Mana link:\n\n" + await link(i))
    else:
        db.execute("insert into orders(id,uid,uname,typ,tarif,to_name,from_name,text,design,status) "
                   "values(?,?,?,?,?,?,?,?,1,'awaiting')",
                   (i, user.id, uname, "snowman", "snowman", d["to"], d["fr"], text))
        db.commit()
        await msg.answer(f"✅ Matning tayyor:\n\n{text}")
        await msg.answer(f"Bepul {SNOWMAN_FREE_TOTAL} ta tugadi.\nSnowman dance - {price(SNOWMAN_PRICE)}\n\nTo'lov uchun karta: {CARD}\n\nTo'lab bo'lgach, chek rasmini shu yerga yubor.")

async def finish(msg, user, state, text):
    d = await state.get_data()
    await state.clear()
    i = secrets.token_hex(4)
    uname = f"@{user.username}" if user.username else user.full_name
    db.execute("insert into orders(id,uid,uname,typ,tarif,to_name,from_name,text) "
               "values(?,?,?,?,?,?,?,?)",
               (i, user.id, uname, d["typ"], d["tarif"], d["to"], d["fr"], text))
    db.commit()
    await msg.answer(f"✅ Matning tayyor:\n\n{text}")
    if d["typ"] == "meet" and d["tarif"] in ("prem", "vip"):
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"😜 Ha (+{price(JOKE_PRICE)})", callback_data=f"j:{i}:1"),
            InlineKeyboardButton(text="Yo'q, oddiy", callback_data=f"j:{i}:0")]])
        return await msg.answer(
            "😜 Hazil rejimi: «O'ylab ko'ray» tugmasi qochib yursinmi?\n"
            "Tugmani tutolmay kuladi, lekin 4-urinishda bosiladi va javob senga keladi.\n"
            f"Qo'shimcha: +{price(JOKE_PRICE)}", reply_markup=kb)
    await show_designs(msg, i, d["typ"], d["tarif"])

@dp.callback_query(F.data.startswith("j:"))
async def pick_joke(c: CallbackQuery):
    _, oid, v = c.data.split(":")
    r = db.execute("select uid,typ,tarif,status from orders where id=?", (oid,)).fetchone()
    if not r or r[0] != c.from_user.id:
        return await c.answer("Topilmadi", show_alert=True)
    if r[3] != "draft":
        return await c.answer("Allaqachon tanlangan", show_alert=True)
    db.execute("update orders set joke=? where id=?", (1 if v == "1" else 0, oid))
    db.commit()
    await c.message.edit_text("😜 Hazil rejimi yoqildi" if v == "1" else "Oddiy tugma tanlandi")
    await show_designs(c.message, oid, r[1], r[2])
    await c.answer()

@dp.message(Form.fr, F.text)
async def f_from(m: Message, state: FSMContext):
    await state.update_data(fr=m.text.strip()[:40])
    d = await state.get_data()
    if d.get("typ") == "snowman":
        return await snowman_finish(m, m.from_user, state,
                 make_text("snowman", "snowman", d["to"], d["fr"]))
    if d["tarif"] == "vip":
        await state.set_state(Form.choice)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✍️ O'z matnimni yozaman", callback_data="c:own")],
            [InlineKeyboardButton(text="✨ Tayyor VIP matn", callback_data="c:ready")]])
        return await m.answer("O'z matningni yozasanmi yoki tayyor VIP matn ketsinmi?",
                              reply_markup=kb)
    await finish(m, m.from_user, state,
                 make_text(d["typ"], d["tarif"], d["to"], d["fr"]))

@dp.callback_query(F.data == "c:ready")
async def c_ready(c: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    if "to" not in d or "fr" not in d:
        await c.answer("Qaytadan /start bosing", show_alert=True)
        return
    await finish(c.message, c.from_user, state,
                 make_text(d["typ"], "vip", d["to"], d["fr"]))
    await c.answer()

@dp.callback_query(F.data == "c:own")
async def c_own(c: CallbackQuery, state: FSMContext):
    await state.set_state(Form.custom)
    await c.message.answer("Matningni yoz (250 belgigacha):")
    await c.answer()

@dp.message(Form.custom, F.text)
async def f_custom(m: Message, state: FSMContext):
    t = m.text.strip()
    if len(t) > 250:
        return await m.answer(f"Juda uzun ({len(t)} belgi). 250 tagacha yozing.")
    await finish(m, m.from_user, state, t)

@dp.callback_query(F.data.startswith("d:"))
async def pick_design(c: CallbackQuery):
    _, oid, k = c.data.split(":")
    r = db.execute("select uid,tarif,status,joke from orders where id=?", (oid,)).fetchone()
    if not r or r[0] != c.from_user.id:
        return await c.answer("Topilmadi", show_alert=True)
    uid, tarif, status, joke = r
    if status not in ("draft", "awaiting"):
        return await c.answer("Bu buyurtma allaqachon yuborilgan", show_alert=True)
    db.execute("update orders set design=? where id=?", (int(k), oid))
    if tarif == "free":
        n = db.execute("select count(*) from orders where uid=? and tarif='free' "
                       "and status='done' and date(created)=date('now')",
                       (uid,)).fetchone()[0]
        if n >= FREE_LIMIT:
            db.commit()
            return await c.answer(f"Tekin tarifda kuniga {FREE_LIMIT} ta. "
                                  "Ertaga urinib ko'ring yoki pullik tarifni tanlang.",
                                  show_alert=True)
        db.execute("update orders set status='done' where id=?", (oid,))
        db.commit()
        await c.message.answer("🎉 Taklifing tayyor! Mana link:\n\n" + await link(oid))
    else:
        db.execute("update orders set status='awaiting' where id=?", (oid,))
        db.commit()
        amount = TARIFS[tarif][1] + (JOKE_PRICE if joke else 0)
        extra = "\n(😜 Hazil rejimi bilan)" if joke else ""
        await c.message.answer(f"To'lov uchun karta: {CARD}\n"
                               f"Summa: {price(amount)}{extra}\n\n"
                               "To'lab bo'lgach, chek rasmini shu yerga yubor.")
    await c.answer()

@dp.message(F.photo)
async def receipt(m: Message):
    r = db.execute("select id,tarif,uname,joke from orders where uid=? and status='awaiting' "
                   "order by created desc limit 1", (m.from_user.id,)).fetchone()
    if not r:
        return await m.answer("Avval /start bosib, taklif tayyorlang.")
    oid, tarif, uname, joke = r
    fid = m.photo[-1].file_id
    db.execute("update orders set status='pending', receipt=? where id=?", (fid, oid))
    db.commit()
    if tarif == "snowman":
        name, p = "Snowman dance", SNOWMAN_PRICE
    else:
        name, p = TARIFS[tarif]
        if joke:
            p += JOKE_PRICE
    extra = f"\n😜 Hazil rejimi: +{price(JOKE_PRICE)}" if joke else ""
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"a:ok:{oid}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"a:no:{oid}")]])
    await bot.send_photo(ADMIN_ID, fid, reply_markup=kb,
        caption=f"Yangi to'lov!\nKim: {uname} (ID {m.from_user.id})\n"
                f"Tarif: {name} — {price(p)}{extra}\nBuyurtma: {oid}")
    await m.answer("Chek adminga yuborildi ✅ Tasdiqlanishini kuting.")

@dp.callback_query(F.data.startswith("a:"))
async def admin(c: CallbackQuery):
    if c.from_user.id != ADMIN_ID:
        return await c.answer("Ruxsat yo'q", show_alert=True)
    _, act, oid = c.data.split(":")
    r = db.execute("select uid,status from orders where id=?", (oid,)).fetchone()
    if not r or r[1] != "pending":
        return await c.answer("Allaqachon ko'rib chiqilgan", show_alert=True)
    cap = c.message.caption or ""
    if act == "ok":
        db.execute("update orders set status='approved' where id=?", (oid,))
        db.commit()
        await bot.send_message(r[0], "To'loving tasdiqlandi! Mana sening taklif linking:\n\n"
                               + await link(oid))
        await c.message.edit_caption(caption=cap + "\n\n✅ Tasdiqlandi")
    else:
        db.execute("update orders set status='rejected' where id=?", (oid,))
        db.commit()
        await bot.send_message(r[0], f"To'loving tasdiqlanmadi, adminga yoz: {ADMIN_USER}")
        await c.message.edit_caption(caption=cap + "\n\n❌ Rad etildi")
    await c.answer()

@dp.message.outer_middleware()
async def late_notice(handler, event: Message, data):
    try:
        if (event.text or "").startswith("/start") and event.date:
            age = (datetime.now(timezone.utc) - event.date).total_seconds()
            if age > 180:
                u = event.from_user
                await bot.send_message(
                    event.chat.id,
                    "⏰ Kechirasiz, bot bir necha vaqt ishlamadi. "
                    "Hozir hammasi tayyor ✅ Davom etamiz 👇")
                await bot.send_message(
                    ADMIN_ID,
                    f"⏰ Kechikkan /start ({int(age // 60)} daqiqa kutgan)\n"
                    f"{u.full_name} (@{u.username or '-'}) ID {u.id}")
    except Exception as e:
        print("late xato:", e)
    return await handler(event, data)

async def main():
    while True:
        try:
            await dp.start_polling(bot, close_bot_session=False)
        except Exception as e:
            print("Xato, 5 soniyadan keyin qayta uriniladi:", e)
            await asyncio.sleep(5)

asyncio.run(main())

