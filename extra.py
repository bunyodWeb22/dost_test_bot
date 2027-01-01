"""Taklif mukofoti va foydalanuvchi testlari."""
import asyncio, json

from fastapi import APIRouter, Depends, HTTPException

from trivia import make_router as _trivia  # trivia jadvali extra dan oldin yaratilsin
from db import one, run
from game import earn_lock, ensure, today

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


def make_router(current_user, bot):
    router = APIRouter(prefix="/api")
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
