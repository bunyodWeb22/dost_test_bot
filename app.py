import asyncio, gzip, hashlib, hmac, json, logging, os, time, uuid
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from db import one, run
from extra import make_router as extra_router
from game import AVATARS, SECRET, make_router as game_router
from notify import send_result
from rooms import make_router as room_router
from trivia import make_router

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ["BOT_TOKEN"]
URL = os.environ["WEBAPP_URL"].rstrip("/")  # https manzil
bot, dp = Bot(TOKEN), Dispatcher()


@dp.message(CommandStart())
async def start(message: Message, command: CommandObject):
    quiz_id = command.args or ""
    url = f"{URL}/?quiz={quiz_id}" if quiz_id.isalnum() else URL
    button = "🎯 Testni yechish 🚀" if quiz_id else "📝 Test tuzish ✨"
    if quiz_id.startswith("room") and quiz_id[4:].isdigit():  # xonaga taklif
        url, button = f"{URL}/?room={quiz_id[4:]}", "🎮 Xonaga kirish"
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=button, style="success", web_app=WebAppInfo(url=url))]])
    text = ("👋 <b>Salom!</b>\n\n🤝 <b>Do‘stingiz sizni qanchalik biladi?</b>\n\n"
            "📝 Savollar tuzing\n📤 Do‘stlaringizga ulashing\n📊 Natijani foizda ko‘ring\n"
            "🏆 Eng yaqin do‘stingizni aniqlang\n\n👇 <b>Boshlash uchun tugmani bosing</b>")
    await message.answer(text, parse_mode="HTML", reply_markup=kb)


@dp.message(Command("id"))
async def my_id(message: Message):  # OWNER_ID ni bilish uchun
    await message.answer(f"Sizning ID: <code>{message.from_user.id}</code>", parse_mode="HTML")


@asynccontextmanager
async def lifespan(_):
    task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)  # sahifa tezroq yuklanadi


@app.get("/health")
def health():
    return {"status": "ok"}


def current_user(x_init_data: str = Header("")):
    """Telegram initData imzosini tekshiradi."""
    data = dict(parse_qsl(x_init_data))
    got = data.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    real = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(got.encode(), real.encode()):
        raise HTTPException(401, "Ilovani bot orqali oching")
    if time.time() - int(data.get("auth_date", 0)) > 86400:
        raise HTTPException(401, "Ilovani qaytadan oching")
    return json.loads(data["user"])


app.include_router(make_router(current_user))  # viktorina
app.include_router(game_router(current_user))  # profil va reyting
app.include_router(extra_router(current_user, bot))  # tabrik va archa bezaklari


async def bot_name():
    return (await bot.me()).username


app.include_router(room_router(current_user, bot_name))  # xonalar


# katta fayllar ishga tushishda bir marta siqiladi (har so‘rovda emas)
ASSETS = {"tree.glb": "model/gltf-binary", "vendor/three.min.js": "text/javascript",
          "vendor/GLTFLoader.js": "text/javascript",
          **{f"avatars/{n}.glb": "model/gltf-binary" for n in [*AVATARS, *SECRET]}}
PACKED = {}
for path in ASSETS:
    with open(f"webapp/{path}", "rb") as file:
        raw = file.read()
    PACKED[path] = (raw, gzip.compress(raw, 6))


def asset(path, request: Request):
    raw, small = PACKED[path]
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(small, media_type=ASSETS[path], headers={**headers, "Content-Encoding": "gzip"})
    return Response(raw, media_type=ASSETS[path], headers=headers)


@app.get("/avatars/{name}.glb")
def avatar_file(name: str, request: Request):
    if name not in AVATARS and name not in SECRET:
        raise HTTPException(404)
    return asset(f"avatars/{name}.glb", request)


@app.get("/vendor/{name}.js")
def vendor(name: str, request: Request):
    if f"vendor/{name}.js" not in ASSETS:
        raise HTTPException(404)
    return asset(f"vendor/{name}.js", request)


@app.get("/tree.glb")
def tree(request: Request):
    return asset("tree.glb", request)


class Question(BaseModel):
    q: str = Field(min_length=1, max_length=200)
    options: list[str] = Field(min_length=2, max_length=4)
    correct: int = Field(ge=0)


class Quiz(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=100)


class Answers(BaseModel):
    answers: list[int]


def load(quiz_id):
    row = one("SELECT owner, name, data FROM quiz WHERE id=?", (quiz_id,))
    if not row:
        raise HTTPException(404, "Test topilmadi")
    return row[0], row[1], json.loads(row[2])


@app.get("/")
def index():
    return FileResponse("webapp/index.html")


@app.get("/story.png")
def story():
    return FileResponse("webapp/story.png", headers={"Cache-Control": "public, max-age=86400"})


def review(questions, answers, show_correct):
    return [{"q": x["q"], "chosen": x["options"][a], "ok": a == x["correct"],
             "correct": x["options"][x["correct"]] if show_correct else None}
            for x, a in zip(questions, answers)]


@app.post("/api/quiz")
async def create(quiz: Quiz, user=Depends(current_user)):
    if any(x.correct >= len(x.options) for x in quiz.questions):
        raise HTTPException(422, "To‘g‘ri javob noto‘g‘ri tanlangan")
    quiz_id = uuid.uuid4().hex[:10]
    await asyncio.to_thread(run, "INSERT INTO quiz(id,owner,name,data,created) VALUES(?,?,?,?,?)", (quiz_id,
        user["id"], user["first_name"], json.dumps([x.model_dump() for x in quiz.questions]), time.time()))
    me = await bot.me()
    return {"link": f"https://t.me/{me.username}?start={quiz_id}"}


@app.get("/api/quiz/{quiz_id}")
def get_quiz(quiz_id: str, user=Depends(current_user)):
    owner, name, questions = load(quiz_id)
    done = one('SELECT percent FROM result WHERE quiz=? AND "user"=?', (quiz_id, user["id"]))
    return {"name": name, "own": owner == user["id"], "percent": done and done[0],
            # to‘g‘ri javoblar do‘stga yuborilmaydi
            "questions": [{"q": x["q"], "options": x["options"]} for x in questions]}


@app.post("/api/quiz/{quiz_id}/answer")
async def answer(quiz_id: str, body: Answers, user=Depends(current_user)):
    owner, _, questions = await asyncio.to_thread(load, quiz_id)
    if owner == user["id"]:
        raise HTTPException(400, "O‘z testingizni yecha olmaysiz")
    if len(body.answers) != len(questions):
        raise HTTPException(422, "Hamma savolga javob bering")
    if any(not 0 <= a < len(x["options"]) for a, x in zip(body.answers, questions)):
        raise HTTPException(422, "Javob noto‘g‘ri")
    right = sum(a == x["correct"] for a, x in zip(body.answers, questions))
    percent = round(right * 100 / len(questions))
    saved = (await asyncio.to_thread(run, 'INSERT INTO result(quiz,"user",name,percent,answers) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING',
        (quiz_id, user["id"], user["first_name"], percent, json.dumps(body.answers))))[1]
    if not saved:
        raise HTTPException(400, "Siz bu testni yechgansiz")
    try:
        total, better = await asyncio.to_thread(one, "SELECT COUNT(*), SUM(CASE WHEN percent > ? THEN 1 ELSE 0 END) "
                            "FROM result WHERE quiz=?", (percent, quiz_id))
        await send_result(bot, owner, user["first_name"], percent, quiz_id, total, better + 1, URL)
    except Exception:
        logging.exception("Bildirishnoma yuborilmadi")
    return {"percent": percent, "review": review(questions, body.answers, False)}


@app.get("/api/results")
async def results(user=Depends(current_user)):
    rows = (await asyncio.to_thread(run, """SELECT result.name, percent, answers, quiz.data FROM result
        JOIN quiz ON quiz.id=result.quiz WHERE owner=? ORDER BY percent DESC""",
        (user["id"],)))[0]
    last = await asyncio.to_thread(one, "SELECT id FROM quiz WHERE owner=? ORDER BY created DESC LIMIT 1", (user["id"],))
    link = f"https://t.me/{(await bot.me()).username}?start={last[0]}" if last else None
    return {"link": link, "friends": [
        {"name": n, "percent": p, "review": review(json.loads(d), json.loads(a or "[]"), True)}
        for n, p, a, d in rows]}
