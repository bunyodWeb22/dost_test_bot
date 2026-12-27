"""Baza: DATABASE_URL bo'lsa PostgreSQL, bo'lmasa quiz.db (faqat kompyuterda sinash uchun)."""
import logging, os, sqlite3, threading

PG = os.environ.get("DATABASE_URL", "").strip()
if PG:
    from psycopg_pool import ConnectionPool
    # check: uxlab qolgan ulanish (Neon/Supabase) avtomatik yangilanadi
    pool = ConnectionPool(PG, min_size=1, max_size=5, check=ConnectionPool.check_connection,
                          kwargs={"autocommit": True, "prepare_threshold": None})
else:
    logging.warning("DATABASE_URL yo'q: ma'lumotlar quiz.db da, deploy paytida o'chishi mumkin")
    lite = sqlite3.connect("quiz.db", check_same_thread=False, isolation_level=None)


lite_lock = threading.Lock()  # bitta SQLite ulanishini bir nechta oqim ishlatadi


def run(sql, args=()):
    """So'rovni bajaradi: (qatorlar, o'zgargan qatorlar soni)."""
    if PG:
        with pool.connection() as con:
            cur = con.execute(sql.replace("?", "%s"), args)
            return (cur.fetchall() if cur.description else []), cur.rowcount
    with lite_lock:
        cur = lite.execute(sql, args)
        return cur.fetchall(), cur.rowcount


def one(sql, args=()):
    rows = run(sql, args)[0]
    return rows[0] if rows else None


run("CREATE TABLE IF NOT EXISTS quiz(id TEXT PRIMARY KEY, owner BIGINT, name TEXT, data TEXT, "
    "created DOUBLE PRECISION)")
run('CREATE TABLE IF NOT EXISTS result(quiz TEXT, "user" BIGINT, name TEXT, percent INTEGER, '
    'answers TEXT, PRIMARY KEY(quiz, "user"))')
if not PG:  # eski quiz.db uchun yetishmayotgan ustunlar
    for column in ("quiz ADD COLUMN created DOUBLE PRECISION", "result ADD COLUMN answers TEXT"):
        try:
            run("ALTER TABLE " + column)
        except sqlite3.OperationalError:
            pass
