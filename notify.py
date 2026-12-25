"""Test yechilganda egasiga chiroyli bildirishnoma: rasm-karta + ko'k tugmalar."""
import asyncio, html, io, logging, os, random
from urllib.parse import quote

from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from PIL import Image, ImageDraw, ImageFont

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "font.ttf")


def card(name: str, percent: int) -> bytes:
    w, h = 1080, 720
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):  # ko'k gradient
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(14 + 16 * t), int(116 - 62 * t), int(214 - 70 * t)))
    for _ in range(130):  # qor
        x, y, r = random.randrange(w), random.randrange(h), random.choice([2, 3, 4])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(205, 232, 255))

    def text(y, value, size, color="white"):
        font = ImageFont.truetype(FONT, size)
        while d.textlength(value, font=font) > w - 100 and size > 24:
            size -= 4
            font = ImageFont.truetype(FONT, size)
        d.text((w / 2, y), value, font=font, fill=color, anchor="mm")

    text(70, "TESTINGIZNI YECHISHDI!", 48, (255, 212, 81))
    # ismdagi emoji shriftda yo'q, shuning uchun olib tashlanadi
    clean = "".join(c for c in name if ord(c) < 0x2000 or c in "‘’").strip()[:24]
    text(150, clean or "Do‘stingiz", 76)
    box = [390, 220, 690, 520]
    d.ellipse([360, 190, 720, 550], fill="white")
    d.arc(box, 0, 360, fill=(215, 230, 250), width=34)
    if percent:
        d.arc(box, -90, -90 + 3.6 * percent, fill=(255, 160, 30), width=34)
    text(370, f"{percent}%", 84, (20, 33, 61))
    text(610, "sizni shuncha biladi", 52)
    stars = max(1, round(percent / 20))
    text(675, "★" * stars + "☆" * (5 - stars), 52, (255, 212, 81))
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


async def send_result(bot, owner: int, name: str, percent: int, quiz_id: str, total: int, place: int, url: str):
    link = f"https://t.me/{(await bot.me()).username}?start={quiz_id}"
    share = f"{name} meni {percent}% biladi! Sen-chi? 🤔"
    verdict = ("🔥 Zo‘r natija — haqiqiy do‘st!" if percent >= 80 else
               "😎 Yomon emas, sizni ancha biladi." if percent >= 50 else
               "🙈 Ko‘proq gaplashishingiz kerak ekan!")
    caption = (f"🎉 <b>Yangi natija!</b>\n\n👤 <b>{html.escape(name)}</b> sizni <b>{percent}%</b> biladi\n"
               f"{verdict}\n\n🏆 Reytingda: <b>{place}-o‘rin</b>\n👥 Testingizni yechganlar: <b>{total}</b>\n\n"
               "👇 <b>Boshqa do‘stlaringiz ham sinab ko‘rsin:</b>")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Do‘stlarga ulashish", style="primary",
                              url=f"https://t.me/share/url?url={quote(link)}&text={quote(share)}")],
        [InlineKeyboardButton(text="📊 Natijalarni ko‘rish", style="primary",
                              web_app=WebAppInfo(url=f"{url}/?tab=results"))],
    ])
    try:
        photo = BufferedInputFile(await asyncio.to_thread(card, name, percent), "natija.png")
        await bot.send_photo(owner, photo, caption=caption, parse_mode="HTML", reply_markup=kb)
    except Exception:
        logging.exception("Rasmli bildirishnoma yuborilmadi")
        await bot.send_message(owner, caption, parse_mode="HTML", reply_markup=kb)
