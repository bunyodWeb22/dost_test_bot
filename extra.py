"""Yangi yil: tabrik otkritkasi va archa bezaklari."""
import asyncio, base64, html, io, json, logging, random, time

from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from fastapi import APIRouter, Depends, HTTPException
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field

from db import one, run
from game import earn_lock, ensure, today
from notify import FONT

DECOR = {"candy": 50, "baubles": 80, "bow": 100, "stocking": 120, "santa": 200, "snowman": 200, "star": 300}
WISHES = ["Yangi yilingiz baxtli kelsin!", "Orzularingiz ushalsin!", "Sog‘lik va omad tilayman!",
          "Do‘stligimiz abadiy bo‘lsin!", "Uyingizga fayz va baraka tilayman!"]
run('CREATE TABLE IF NOT EXISTS decor("user" BIGINT, item TEXT, PRIMARY KEY("user", item))')


INVITER, INVITED, PER_DAY = 100, 50, 5  # taklif mukofoti va bir kunlik limit
run('CREATE TABLE IF NOT EXISTS referral("user" BIGINT PRIMARY KEY, inviter BIGINT, day INTEGER)')


def refer(user: dict, inviter: int) -> bool:
    """Faqat botga birinchi marta kirgan odam uchun mukofot beradi."""
    uid = user["id"]
    with earn_lock:
        if uid == inviter or not one('SELECT 1 FROM player WHERE "user"=?', (inviter,)):
            return False
        if any(one(sql, (uid,)) for sql in ('SELECT 1 FROM player WHERE "user"=?', "SELECT 1 FROM quiz WHERE owner=?",
                                            'SELECT 1 FROM result WHERE "user"=?', 'SELECT 1 FROM referral WHERE "user"=?')):
            return False
        if one("SELECT COUNT(*) FROM referral WHERE inviter=? AND day=?", (inviter, today()))[0] >= PER_DAY:
            return False
        run("INSERT INTO referral VALUES(?,?,?)", (uid, inviter, today()))
        ensure(user)
        run('UPDATE player SET coins=coins+? WHERE "user"=?', (INVITED, uid))
        run('UPDATE player SET coins=coins+? WHERE "user"=?', (INVITER, inviter))
        return True


# tez qidiruv uchun indekslar
for index in ('trivia_user ON trivia("user")', "trivia_started ON trivia(started)", 'result_user ON result("user")',
              "quiz_owner ON quiz(owner)", "referral_inviter ON referral(inviter, day)"):
    run("CREATE INDEX IF NOT EXISTS " + index)


class Greeting(BaseModel):
    to: str = Field(min_length=1, max_length=30)
    wish: int = Field(ge=0, lt=len(WISHES))


def clean(value):  # shriftda emoji yo‘q
    return "".join(c for c in value if ord(c) < 0x2000 or c in "‘’").strip()


def card(to: str, sender: str, wish: str) -> bytes:
    w, h = 1080, 1350
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(15 + 75 * t), int(20 + 5 * t), int(75 + 55 * t)))
    for _ in range(220):
        x, y, r = random.randrange(w), random.randrange(h), random.choice([2, 3, 4])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(225, 238, 255))
    d.rounded_rectangle([30, 30, w - 30, h - 30], 48, outline=(255, 212, 81), width=6)

    def text(y, value, size, color="white"):
        font = ImageFont.truetype(FONT, size)
        while d.textlength(value, font=font) > w - 140 and size > 24:
            size -= 4
            font = ImageFont.truetype(FONT, size)
        d.text((w / 2, y), value, font=font, fill=color, anchor="mm")

    text(130, "YANGI YIL MUBORAK!", 72, (255, 212, 81))
    d.rectangle([505, 760, 575, 850], fill=(125, 78, 45))  # tana
    for top, bottom, half in ((300, 500, 160), (400, 640, 220), (520, 780, 290)):  # archa
        d.polygon([(540, top), (540 - half, bottom), (540 + half, bottom)], fill=(35, 135, 80))
    for x, y, c in ((500, 430, 0), (590, 470, 1), (450, 590, 1), (560, 570, 0), (650, 610, 2),
                    (370, 740, 2), (480, 700, 0), (600, 730, 1), (720, 750, 0)):
        color = ((235, 60, 80), (255, 196, 61), (56, 189, 248))[c]
        d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=color)
    text(285, "★", 110, (255, 212, 81))
    text(940, (clean(to) or "Do‘stim") + "!", 84)
    text(1055, wish, 54, (220, 232, 255))
    text(1210, f"Sizga {clean(sender) or 'do‘stingiz'}dan", 46, (255, 212, 81))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def make_router(current_user, bot):
    router = APIRouter(prefix="/api")
    last_sent = {}

    def decor(user):
        ensure(user)
        owned = [r[0] for r in run('SELECT item FROM decor WHERE "user"=?', (user["id"],))[0]]
        coins = one('SELECT coins FROM player WHERE "user"=?', (user["id"],))[0]
        return {"owned": owned, "coins": coins, "prices": DECOR}

    @router.get("/decor")
    def get_decor(user=Depends(current_user)):
        return decor(user)

    @router.post("/decor/{item}")
    def buy(item: str, user=Depends(current_user)):
        if item not in DECOR:
            raise HTTPException(404, "Bezak topilmadi")
        ensure(user)
        with earn_lock:
            if not run('INSERT INTO decor VALUES(?,?) ON CONFLICT DO NOTHING', (user["id"], item))[1]:
                raise HTTPException(400, "Bu bezak sizda bor")
            if not run('UPDATE player SET coins=coins-? WHERE "user"=? AND coins>=?',
                       (DECOR[item], user["id"], DECOR[item]))[1]:
                run('DELETE FROM decor WHERE "user"=? AND item=?', (user["id"], item))
                raise HTTPException(400, "Coin yetarli emas")
        return decor(user)

    @router.post("/greeting")
    async def greeting(body: Greeting, user=Depends(current_user)):
        if time.time() - last_sent.get(user["id"], 0) < 20:
            raise HTTPException(429, "Biroz kuting va qayta urinib ko‘ring")
        last_sent[user["id"]] = time.time()
        photo = await asyncio.to_thread(card, body.to, user["first_name"], WISHES[body.wish])
        try:
            link = f"https://t.me/{(await bot.me()).username}"
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎄 Men ham yuboraman", url=link)]])
            await bot.send_photo(user["id"], BufferedInputFile(photo, "tabrik.jpg"), reply_markup=kb,
                                 caption=f"🎁 <b>{html.escape(body.to)}</b> uchun tabrik\n\n🎄 {link}", parse_mode="HTML")
        except Exception:
            logging.exception("Tabrik yuborilmadi")
            last_sent.pop(user["id"], None)
            raise HTTPException(502, "Yuborilmadi. Botga /start bosib, qayta urinib ko‘ring")
        return {"image": "data:image/jpeg;base64," + base64.b64encode(photo).decode()}

    @router.get("/invite")
    async def invite(user=Depends(current_user)):
        count = (await asyncio.to_thread(one, "SELECT COUNT(*) FROM referral WHERE inviter=?", (user["id"],)))[0]
        return {"link": f"https://t.me/{(await bot.me()).username}?start=ref{user['id']}",
                "count": count, "reward": INVITER, "friend": INVITED, "limit": PER_DAY}

    def own(quiz_id, user):
        row = one("SELECT data FROM quiz WHERE id=? AND owner=?", (quiz_id, user["id"]))
        if not row:
            raise HTTPException(404, "Test topilmadi")
        return json.loads(row[0])

    @router.get("/quizzes")
    def quizzes(user=Depends(current_user)):
        rows = run("SELECT quiz.id, quiz.data, quiz.created, COUNT(result.quiz) FROM quiz LEFT JOIN result "
                   "ON result.quiz=quiz.id WHERE quiz.owner=? GROUP BY quiz.id, quiz.data, quiz.created "
                   "ORDER BY quiz.created DESC LIMIT 30", (user["id"],))[0]
        out = []
        for quiz_id, data, created, solved in rows:
            questions = json.loads(data)
            out.append({"id": quiz_id, "first": questions[0]["q"], "count": len(questions),
                        "solved": solved, "created": created or 0})
        return {"quizzes": out}

    @router.get("/quizzes/{quiz_id}")
    async def one_quiz(quiz_id: str, user=Depends(current_user)):
        questions = await asyncio.to_thread(own, quiz_id, user)
        rows = (await asyncio.to_thread(
            run, "SELECT name, percent, answers FROM result WHERE quiz=? ORDER BY percent DESC", (quiz_id,)))[0]
        friends = [{"name": n, "percent": p, "review": [
            {"q": x["q"], "chosen": x["options"][a], "ok": a == x["correct"], "correct": x["options"][x["correct"]]}
            for x, a in zip(questions, json.loads(answers or "[]"))]} for n, p, answers in rows]
        return {"link": f"https://t.me/{(await bot.me()).username}?start={quiz_id}", "friends": friends}

    @router.post("/quizzes/{quiz_id}/delete")
    def delete(quiz_id: str, user=Depends(current_user)):
        own(quiz_id, user)
        run("DELETE FROM result WHERE quiz=?", (quiz_id,))
        run("DELETE FROM quiz WHERE id=? AND owner=?", (quiz_id, user["id"]))
        return {"ok": True}

    return router
