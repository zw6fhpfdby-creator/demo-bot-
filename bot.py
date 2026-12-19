import asyncio
import json
import os
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

BUSINESS_NAME = "Салон «Форма»"
WELCOME = f"Привет! Это {BUSINESS_NAME}. Запишись за 30 секунд — выбери услугу ниже."
THANKS = "Спасибо! Заявка принята. Администратор свяжется с тобой в ближайшее время."

SERVICES = [
    ("Стрижка мужская", "1 500 ₽"),
    ("Стрижка + борода", "2 500 ₽"),
    ("Оформление бороды", "1 000 ₽"),
]

ORDERS_FILE = "orders.jsonl"

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


class Form(StatesGroup):
    service = State()
    name = State()
    phone = State()
    comment = State()


@dp.message(Command("start"))
async def start(m: Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{name} — {price}", callback_data=f"srv:{i}")]
        for i, (name, price) in enumerate(SERVICES)
    ])
    await m.answer(f"{WELCOME}\n\nВыбери услугу:", reply_markup=kb)


@dp.callback_query(F.data.startswith("srv:"))
async def pick_service(c: CallbackQuery, state: FSMContext):
    idx = int(c.data.split(":")[1])
    name, price = SERVICES[idx]
    await state.update_data(service=name, price=price)
    await state.set_state(Form.name)
    await c.message.edit_text(f"Выбрано: {name} ({price})\n\nКак тебя зовут?")
    await c.answer()


@dp.message(Form.name)
async def get_name(m: Message, state: FSMContext):
    await state.update_data(name=m.text.strip())
    await state.set_state(Form.phone)
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Отправить телефон", request_contact=True)]],
        resize_keyboard=True,
    )
    await m.answer("Оставь телефон для связи:", reply_markup=kb)


@dp.message(Form.phone)
async def get_phone(m: Message, state: FSMContext):
    phone = m.contact.phone_number if m.contact else m.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(Form.comment)
    await m.answer("Комментарий (или напиши «-»):", reply_markup=ReplyKeyboardRemove())


@dp.message(Form.comment)
async def get_comment(m: Message, state: FSMContext):
    data = await state.get_data()
    comment = m.text.strip()
    order = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "user_id": m.from_user.id,
        "username": m.from_user.username or "",
        "service": data.get("service"),
        "price": data.get("price"),
        "name": data.get("name"),
        "phone": data.get("phone"),
        "comment": "" if comment == "-" else comment,
    }
    with open(ORDERS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(order, ensure_ascii=False) + "\n")

    if ADMIN_ID:
        await bot.send_message(
            ADMIN_ID,
            "🆕 Новая запись\n"
            f"Услуга: {order['service']} ({order['price']})\n"
            f"Имя: {order['name']}\n"
            f"Телефон: {order['phone']}\n"
            f"Комментарий: {order['comment'] or '—'}\n"
            f"От: @{order['username'] or order['user_id']}",
        )

    await state.clear()
    await m.answer(THANKS)


@dp.message(Command("orders"))
async def show_orders(m: Message):
    if m.from_user.id != ADMIN_ID:
        return
    if not os.path.exists(ORDERS_FILE):
        await m.answer("Заявок пока нет.")
        return
    lines = open(ORDERS_FILE, encoding="utf-8").read().strip().split("\n")[-10:]
    out = []
    for line in lines:
        o = json.loads(line)
        out.append(f"{o['ts']} | {o['service']} | {o['name']} | {o['phone']}")
    await m.answer("Последние 10 заявок:\n" + "\n".join(out))


async def main():
    print("Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())