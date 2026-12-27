"""Viktorina: bo'limlar, vaqt chegarasi. Javoblar faqat serverda tekshiriladi."""
import json, random, time, uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from db import one, run
from game import reward
from questions import BANK

SECONDS = 15  # bitta savolga
run('CREATE TABLE IF NOT EXISTS trivia(id TEXT PRIMARY KEY, "user" BIGINT, name TEXT, cat TEXT, '
    "data TEXT, started DOUBLE PRECISION, score INTEGER)")


class Picks(BaseModel):
    answers: list[int]


def make_router(current_user):
    router = APIRouter(prefix="/api/trivia")

    @router.post("/{cat}")
    def start(cat: str, user=Depends(current_user)):
        if cat not in BANK:
            raise HTTPException(404, "Bo‘lim topilmadi")
        data = []
        for line in random.sample(BANK[cat], 10):
            q, right, *wrong = line.split("|")
            options = random.sample([right, *wrong], len(wrong) + 1)
            data.append([q, options, options.index(right)])
        rid = uuid.uuid4().hex[:12]
        run('INSERT INTO trivia(id,"user",name,cat,data,started) VALUES(?,?,?,?,?,?)',
            (rid, user["id"], user["first_name"], cat, json.dumps(data), time.time()))
        return {"id": rid, "seconds": SECONDS, "questions": [{"q": q, "options": o} for q, o, _ in data]}

    @router.post("/{rid}/finish")
    def finish(rid: str, body: Picks, user=Depends(current_user)):
        row = one('SELECT data, started FROM trivia WHERE id=? AND "user"=?', (rid, user["id"]))
        if not row:
            raise HTTPException(404, "O‘yin topilmadi")
        data, started = json.loads(row[0]), row[1]
        if len(body.answers) != len(data):
            raise HTTPException(422, "Javoblar to‘liq emas")
        if time.time() - started > len(data) * (SECONDS + 2) + 30:
            raise HTTPException(400, "Vaqt tugagan, qaytadan boshlang")
        score = sum(a == right for a, (_, _, right) in zip(body.answers, data))
        if not run("UPDATE trivia SET score=? WHERE id=? AND score IS NULL", (score, rid))[1]:
            raise HTTPException(400, "Bu o‘yin yakunlangan")
        coins = reward(user, score)
        return {"score": score, "total": len(data), "coins": coins,
                "review": [{"q": q, "ok": a == r, "correct": o[r]} for a, (q, o, r) in zip(body.answers, data)]}

    return router
