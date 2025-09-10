import logging
import io
import asyncio
import os
import textwrap
from aiogram import Bot, Dispatcher, executor, types
from PIL import Image, ImageDraw, ImageFont

# === Логирование ===
logging.basicConfig(
    level=logging.INFO,
    filename="bot.log",
    filemode="a",
    format="%(asctime)s [%(levelname)s] %(message)s"
)

API_TOKEN = "8147425454:AAGXTFD3G_3hltlUo5HMLRH5Dt8nBSNb6N8"

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)

# === Проверка токена ===
async def test_token(token):
    try:
        bot_test = Bot(token=token)
        me = await bot_test.get_me()
        logging.info(f"Бот запущен: @{me.username}")
        await bot_test.session.close()
        return True
    except Exception:
        logging.error("Ошибка токена или подключения к Telegram API:", exc_info=True)
        return False


# === Основная функция генерации ценника ===
def make_price_tag_pdf(name: str, price: str, grams: str = "",
                       rect_width: int = 800, rect_height: int = 700,
                       title_size: int = 100, price_size: int = 300, rub_size: int = 150,
                       title_offset_x: int = 40, title_offset_y: int = 40,
                       price_offset_x: int = 40, price_offset_y: int = 60,
                       grams_size: int = 80) -> io.BytesIO:
    """Создание PDF с ценником"""
    # Размер A4 страницы при 300 dpi
    a4_width, a4_height = 2480, 3508
    img = Image.new("RGB", (a4_width, a4_height), "white")
    draw = ImageDraw.Draw(img)

    # === Подключение шрифта ===
    font_path = "fonts/MyFont.ttf"  # замените на ваш шрифт
    font_title = ImageFont.truetype(font_path, title_size)
    font_price = ImageFont.truetype(font_path, price_size)
    font_rub = ImageFont.truetype(font_path, rub_size)
    font_grams = ImageFont.truetype(font_path, grams_size)

    # === Черный прямоугольник ===
    rect_x = (a4_width - rect_width) / 2
    rect_y = 200
    draw.rectangle([rect_x, rect_y, rect_x + rect_width, rect_y + rect_height], fill="black")

    # === Название (сверху, перенос по словам) ===
    wrapped = textwrap.wrap(name.upper(), width=20)
    line_height = font_title.getbbox("Hg")[3] + 10
    y_line = rect_y + title_offset_y
    for line in wrapped:
        draw.text((rect_x + title_offset_x, y_line), line, font=font_title, fill="white")
        y_line += line_height

    # === Цена (внизу слева) ===
    bbox_price = draw.textbbox((0, 0), price, font=font_price)
    price_w, price_h = bbox_price[2] - bbox_price[0], bbox_price[3] - bbox_price[1]
    x_price = rect_x + price_offset_x
    y_price = rect_y + rect_height - price_h - price_offset_y
    draw.text((x_price, y_price), price, font=font_price, fill="white")

    # === Знак рубля справа от цены ===
    rub_symbol = "₽"
    bbox_rub = draw.textbbox((0, 0), rub_symbol, font=font_rub)
    rub_w, rub_h = bbox_rub[2] - bbox_rub[0], bbox_rub[3] - bbox_rub[1]
    x_rub = x_price + price_w + 20
    y_rub = y_price + price_h - rub_h
    draw.text((x_rub, y_rub), rub_symbol, font=font_rub, fill="white")

    # === Граммовка (правый нижний угол) ===
    if grams:
        bbox_grams = draw.textbbox((0, 0), grams, font=font_grams)
        grams_w, grams_h = bbox_grams[2] - bbox_grams[0], bbox_grams[3] - bbox_grams[1]
        x_grams = rect_x + rect_width - grams_w - price_offset_x
        y_grams = y_price + price_h - grams_h
        draw.text((x_grams, y_grams), grams, font=font_grams, fill="white")

    # === Сохраняем PDF ===
    pdf_io = io.BytesIO()
    img.save(pdf_io, format="PDF", resolution=150.0)
    pdf_io.seek(0)
    return pdf_io


# === Хендлеры ===
@dp.message_handler(commands=["start"])
async def send_welcome(message: types.Message):
    await message.answer(
        "Привет! Отправь сообщение в формате:\n\n"
        "`Название Цена Граммовка`\n\n"
        "Пример: `Рулет 55 250г`\n\n"
        "Я пришлю 2 PDF — один стандартный, второй широкий.",
        parse_mode="Markdown",
    )


@dp.message_handler()
async def handle_text(message: types.Message):
    try:
        parts = message.text.strip().split(" ")
        if len(parts) < 2:
            await message.answer("❌ Неверный формат. Пиши так: `Название Цена Граммовка`", parse_mode="Markdown")
            return

        name = " ".join(parts[:-2]) if len(parts) > 2 else parts[0]
        price_candidate = parts[-2] if len(parts) > 2 else parts[1]
        grams = parts[-1] if len(parts) > 2 else ""

        price_candidate = price_candidate.replace("₽", "").strip()
        if not price_candidate.replace(".", "", 1).isdigit():
            await message.answer("❌ Цена должна быть числом")
            return

        # === Генерация 2 PDF ===
        pdf_small = make_price_tag_pdf(
            name=name, price=price_candidate, grams=grams,
            rect_width=800, rect_height=700,
            title_size=100, price_size=300, rub_size=120
        )

        pdf_large = make_price_tag_pdf(
            name=name, price=price_candidate, grams=grams,
            rect_width=1600, rect_height=500,
            title_size=100, price_size=250, rub_size=120
        )

        await message.answer_document(types.InputFile(pdf_small, filename=f"{name}_{price_candidate}_small.pdf"))
        await message.answer_document(types.InputFile(pdf_large, filename=f"{name}_{price_candidate}_large.pdf"))

    except Exception:
        logging.error("Ошибка при генерации ценника:", exc_info=True)
        await message.answer("⚠ Ошибка при создании ценника.")


# === Запуск бота ===
if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    if loop.run_until_complete(test_token(API_TOKEN)):
        executor.start_polling(dp, skip_updates=True)
    else:
        logging.error("Бот не запущен из-за проблем с токеном или подключением.")
