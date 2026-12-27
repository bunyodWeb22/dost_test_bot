"""Coin, XP, profil, avatarlar, kunlik bonus, sandiq va reyting."""
import json, random, time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from db import one, run

AVATARS = {"Knight": 0, "Rogue": 300, "Mage": 600, "Barbarian": 1000}  # narxi (coin)
CHEST, BONUS = 100, 50
run('CREATE TABLE IF NOT EXISTS player("user" BIGINT PRIMARY KEY, name TEXT, coins INTEGER, xp INTEGER, '
    "avatar TEXT, owned TEXT, look TEXT, bonus_day INTEGER)")


def today():  # Toshkent vaqti (UTC+5) bo'yicha kun raqami
    return int((time.time() + 5 * 3600) // 86400)


def ensure(user):
    run('INSERT INTO player VALUES(?,?,0,0,?,?,?,0) ON CONFLICT DO NOTHING',
        (user["id"], user["first_name"], "Knight", "Knight", "{}"))


def reward(user, score):
    ensure(user)
    run('UPDATE player SET coins=coins+?, xp=xp+? WHERE "user"=?', (score * 10, score * 10, user["id"]))


class Look(BaseModel):
    items: list[str] = Field(max_length=20)


def make_router(current_user):
    router = APIRouter(prefix="/api")

    def profile(user):
        ensure(user)
        coins, xp, avatar, owned, look, bonus_day = one(
            'SELECT coins,xp,avatar,owned,look,bonus_day FROM player WHERE "user"=?', (user["id"],))
        games, correct, best = one('SELECT COUNT(score), COALESCE(SUM(score),0), COALESCE(MAX(score),0) '
                                   'FROM trivia WHERE "user"=?', (user["id"],))
        solved = one('SELECT COUNT(*) FROM result WHERE "user"=?', (user["id"],))[0]
        return {"name": user["first_name"], "coins": coins, "xp": xp % 100, "level": xp // 100 + 1,
                "avatar": avatar, "owned": owned.split(","), "look": json.loads(look), "prices": AVATARS,
                "bonus": bonus_day < today(), "chest": CHEST,
                "stats": {"games": games, "correct": int(correct), "best": best, "solved": solved}}

    @router.get("/me")
    def me(user=Depends(current_user)):
        return profile(user)

    @router.post("/bonus")
    def bonus(user=Depends(current_user)):
        ensure(user)
        if not run('UPDATE player SET coins=coins+?, bonus_day=? WHERE "user"=? AND bonus_day<?',
                   (BONUS, today(), user["id"], today()))[1]:
            raise HTTPException(400, "Bugungi bonus olingan")
        return {**profile(user), "won": BONUS}

    @router.post("/chest")
    def chest(user=Depends(current_user)):
        ensure(user)
        won = random.choices([20, 60, 120, 300], [45, 35, 16, 4])[0]
        if not run('UPDATE player SET coins=coins-?+? WHERE "user"=? AND coins>=?',
                   (CHEST, won, user["id"], CHEST))[1]:
            raise HTTPException(400, f"Sandiq uchun {CHEST} coin kerak")
        return {**profile(user), "won": won}

    @router.post("/avatar/{name}")
    def avatar(name: str, user=Depends(current_user)):
        if name not in AVATARS:
            raise HTTPException(404, "Avatar topilmadi")
        ensure(user)
        owned = one('SELECT owned FROM player WHERE "user"=?', (user["id"],))[0]
        if name not in owned.split(","):
            # owned=? sharti: ikki marta bosilsa, pul ikki marta yechilmaydi
            if not run('UPDATE player SET coins=coins-?, owned=? WHERE "user"=? AND coins>=? AND owned=?',
                       (AVATARS[name], f"{owned},{name}", user["id"], AVATARS[name], owned))[1]:
                raise HTTPException(400, "Coin yetarli emas")
        run('UPDATE player SET avatar=? WHERE "user"=?', (name, user["id"]))
        return profile(user)

    @router.post("/look/{name}")
    def look(name: str, body: Look, user=Depends(current_user)):
        if name not in AVATARS or any(len(x) > 40 for x in body.items):
            raise HTTPException(422, "Noto‘g‘ri ma’lumot")
        ensure(user)
        saved = json.loads(one('SELECT look FROM player WHERE "user"=?', (user["id"],))[0])
        saved[name] = body.items
        run('UPDATE player SET look=? WHERE "user"=?', (json.dumps(saved), user["id"]))
        return {"ok": True}

    @router.get("/rating/{period}")
    def rating(period: str, user=Depends(current_user)):
        day = today()
        if period == "week":
            day -= (day + 3) % 7  # dushanbadan
        rows = run('SELECT "user", MAX(name), SUM(score) AS s FROM trivia WHERE started>=? AND score IS NOT NULL '
                   'GROUP BY "user" ORDER BY s DESC LIMIT 10', (day * 86400 - 5 * 3600,))[0]
        return {"top": [{"name": n, "score": int(s), "me": u == user["id"]} for u, n, s in rows]}

    return router
