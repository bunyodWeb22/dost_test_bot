"""Xonalar: do'stlar bir vaqtda bir xil savollarga javob beradi.
Xonalar xotirada turadi (server qayta ishga tushsa yopiladi)."""
import json, random, threading, time, uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from db import run
from game import reward
from questions import BANK

ASK, SHOW, LIMIT = 15, 3, 8  # javob vaqti, to'g'ri javobni ko'rsatish, o'yinchilar
rooms, lock = {}, threading.Lock()


class New(BaseModel):
    cat: str


class Pick(BaseModel):
    i: int
    k: int


def tick(r):
    """Vaqt yoki javoblarga qarab xonani keyingi bosqichga o'tkazadi."""
    now = time.time()
    if r["status"] != "play":
        return
    if r["phase"] == "ask" and (now >= r["until"] or all(r["i"] in p["picks"] for p in r["players"].values())):
        right = r["data"][r["i"]][2]
        for p in r["players"].values():
            p["score"] += p["picks"].get(r["i"]) == right
        r.update(phase="show", until=now + SHOW)
    elif r["phase"] == "show" and now >= r["until"]:
        if r["i"] + 1 < len(r["data"]):
            r.update(phase="ask", i=r["i"] + 1, until=now + ASK)
        else:
            r["status"] = "done"
            if len(r["players"]) > 1:  # yolg'iz o'yin coin bermaydi
                for uid, p in r["players"].items():
                    reward({"id": uid, "first_name": p["name"]}, p["score"])
                    run('INSERT INTO trivia(id,"user",name,cat,data,started,score) VALUES(?,?,?,?,?,?,?)',
                        (uuid.uuid4().hex[:12], uid, p["name"], r["cat"], json.dumps([]), now, p["score"]))


def make_router(current_user, bot_name):
    router = APIRouter(prefix="/api/room")

    def find(code, user=None):
        r = rooms.get(code)
        if not r or (user and user["id"] not in r["players"]):
            raise HTTPException(404, "Xona topilmadi")
        r["seen"] = time.time()
        return r

    def player(user):
        return {"name": user["first_name"], "score": 0, "picks": {}}

    def state(code, r, uid):
        tick(r)
        i, playing = r["i"], r["status"] == "play"
        q = r["data"][i] if playing else None
        return {"code": code, "status": r["status"], "host": r["host"] == uid, "i": i, "total": len(r["data"]),
                "phase": r["phase"], "left": max(0, r["until"] - time.time()),
                "q": q and q[0], "options": q and q[1],
                "right": q[2] if q and r["phase"] == "show" else None,
                "mine": r["players"][uid]["picks"].get(i),
                "players": [{"name": p["name"], "score": p["score"], "answered": i in p["picks"], "me": u == uid}
                            for u, p in sorted(r["players"].items(), key=lambda x: -x[1]["score"])]}

    @router.post("")
    def create(body: New, user=Depends(current_user)):
        if body.cat not in BANK:
            raise HTTPException(404, "Bo‘lim topilmadi")
        data = []
        for line in random.sample(BANK[body.cat], 10):
            q, right, *wrong = line.split("|")
            options = random.sample([right, *wrong], len(wrong) + 1)
            data.append([q, options, options.index(right)])
        with lock:
            for old in [c for c, r in rooms.items() if time.time() - r["seen"] > 3600]:
                del rooms[old]
            code = random.choice([str(n) for n in range(1000, 10000) if str(n) not in rooms])
            rooms[code] = {"host": user["id"], "cat": body.cat, "data": data, "status": "wait", "i": 0,
                           "phase": "ask", "until": 0, "seen": time.time(), "players": {user["id"]: player(user)}}
            return state(code, rooms[code], user["id"])

    @router.post("/{code}/join")
    def join(code: str, user=Depends(current_user)):
        with lock:
            r = find(code)
            if user["id"] not in r["players"]:
                if r["status"] != "wait":
                    raise HTTPException(400, "O‘yin boshlanib bo‘lgan")
                if len(r["players"]) >= LIMIT:
                    raise HTTPException(400, "Xona to‘lgan")
                r["players"][user["id"]] = player(user)
            return state(code, r, user["id"])

    @router.post("/{code}/start")
    def start(code: str, user=Depends(current_user)):
        with lock:
            r = find(code, user)
            if r["host"] != user["id"] or r["status"] != "wait":
                raise HTTPException(400, "Boshlab bo‘lmaydi")
            r.update(status="play", until=time.time() + ASK)
            return state(code, r, user["id"])

    @router.post("/{code}/answer")
    def answer(code: str, body: Pick, user=Depends(current_user)):
        with lock:
            r = find(code, user)
            tick(r)
            if r["status"] == "play" and r["phase"] == "ask" and body.i == r["i"] and 0 <= body.k < 4:
                r["players"][user["id"]]["picks"].setdefault(body.i, body.k)
            return state(code, r, user["id"])

    @router.get("/{code}")
    def get(code: str, user=Depends(current_user)):
        with lock:
            return state(code, find(code, user), user["id"])

    @router.get("/{code}/link")
    async def link(code: str, user=Depends(current_user)):
        return {"link": f"https://t.me/{await bot_name()}?start=room{code}"}

    return router
