import asyncio, hashlib, hmac, json, os, sqlite3, time, uuid
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

TOKEN = os.environ["BOT_TOKEN"]
URL = os.environ["WEBAPP_URL"].rstrip("/")  # https manzil
bot, dp = Bot(TOKEN), Dispatcher()
db = sqlite3.connect("quiz.db", check_same_thread=False)
db.executescript("""
CREATE TABLE IF NOT EXISTS quiz(id TEXT PRIMARY KEY, owner INTEGER, name TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS result(quiz TEXT, user INTEGER, name TEXT, percent INTEGER,
  PRIMARY KEY(quiz, user));
""")


@dp.message(CommandStart())
async def start(message: Message, command: CommandObject):
    quiz_id = command.args or ""
    url = f"{URL}/?quiz={quiz_id}" if quiz_id.isalnum() else URL
    button = "🎯 Testni yechish 🚀" if quiz_id else "📝 Test tuzish ✨"
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=button, style="success",
                             web_app=WebAppInfo(url=url))]])
    text = (
        f"👋 <b>Salom!</b>\n\n"
        "🤝 <b>Do‘stingiz sizni qanchalik biladi?</b>\n\n"
        "📝 Savollar tuzing\n"
        "📤 Do‘stlaringizga ulashing\n"
        "📊 Natijani foizda ko‘ring\n"
        "🏆 Eng yaqin do‘stingizni aniqlang\n\n"
        "👇 <b>Boshlash uchun tugmani bosing</b>"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=kb)


@asynccontextmanager
async def lifespan(_):
    task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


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


class Question(BaseModel):
    q: str = Field(min_length=1, max_length=200)
    options: list[str] = Field(min_length=2, max_length=4)
    correct: int = Field(ge=0)


class Quiz(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=20)


class Answers(BaseModel):
    answers: list[int]


def load(quiz_id):
    row = db.execute("SELECT owner, name, data FROM quiz WHERE id=?", (quiz_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Test topilmadi")
    return row[0], row[1], json.loads(row[2])


@app.get("/")
def index():
    return FileResponse("webapp/index.html")


@app.post("/api/quiz")
async def create(quiz: Quiz, user=Depends(current_user)):
    if any(x.correct >= len(x.options) for x in quiz.questions):
        raise HTTPException(422, "To‘g‘ri javob noto‘g‘ri tanlangan")
    quiz_id = uuid.uuid4().hex[:10]
    db.execute("INSERT INTO quiz VALUES(?,?,?,?)", (quiz_id, user["id"], user["first_name"],
               json.dumps([x.model_dump() for x in quiz.questions])))
    db.commit()
    me = await bot.me()
    return {"link": f"https://t.me/{me.username}?start={quiz_id}"}


@app.get("/api/quiz/{quiz_id}")
def get_quiz(quiz_id: str, user=Depends(current_user)):
    owner, name, questions = load(quiz_id)
    done = db.execute("SELECT percent FROM result WHERE quiz=? AND user=?",
                      (quiz_id, user["id"])).fetchone()
    return {"name": name, "own": owner == user["id"], "percent": done and done[0],
            # to‘g‘ri javoblar do‘stga yuborilmaydi
            "questions": [{"q": x["q"], "options": x["options"]} for x in questions]}


@app.post("/api/quiz/{quiz_id}/answer")
async def answer(quiz_id: str, body: Answers, user=Depends(current_user)):
    owner, _, questions = load(quiz_id)
    if owner == user["id"]:
        raise HTTPException(400, "O‘z testingizni yecha olmaysiz")
    if len(body.answers) != len(questions):
        raise HTTPException(422, "Hamma savolga javob bering")
    right = sum(a == x["correct"] for a, x in zip(body.answers, questions))
    percent = round(right * 100 / len(questions))
    try:
        db.execute("INSERT INTO result VALUES(?,?,?,?)",
                   (quiz_id, user["id"], user["first_name"], percent))
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(400, "Siz bu testni yechgansiz")
    try:
        await bot.send_message(owner, f"{user['first_name']} sizni {percent}% biladi")
    except Exception:
        pass
    return {"percent": percent}


@app.get("/api/results")
def results(user=Depends(current_user)):
    rows = db.execute("""SELECT result.name, percent FROM result JOIN quiz ON quiz.id=result.quiz
                         WHERE owner=? ORDER BY percent DESC""", (user["id"],)).fetchall()
    return [{"name": n, "percent": p} for n, p in rows]
