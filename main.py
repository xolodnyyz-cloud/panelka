import asyncio
import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- НАСТРОЙКИ (ЗАМЕНИ НА СВОИ) ---
USER_BOT_TOKEN = "9129793347:AAF3vR777kdnm4hkpTi8_zdlRZz6pV7njdA"
ADMIN_BOT_TOKEN = "9158167406:AAGk5Ju2BlNOeKmtteVuSVAaLDwgSW7s9Ro"
ADMIN_ID = 8487243203  # Твой Telegram ID (число)
TEAM_LINK = "https://t.me/+jxeQdEr9QBw3NzIy"

# --- ИНИЦИАЛИЗАЦИЯ ---
logging.basicConfig(level=logging.INFO)
user_bot = Bot(token=USER_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
admin_bot = Bot(token=ADMIN_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

user_router = Router()
admin_router = Router()

# --- БАЗА ДАННЫХ (В ПАМЯТИ ДЛЯ ПРОСТОТЫ) ---
# В реальном проекте используй SQLite/PostgreSQL
users_db = {}  # {user_id: {"username":..., "name":..., "answers":..., "status": "pending/accepted/rejected"}}
applications_db = {}  # {app_id: user_id}

# --- СОСТОЯНИЯ ДЛЯ АНКЕТЫ ---
class Form(StatesGroup):
    source = State()
    experience = State()
    understanding = State()
    expectations = State()

# ==========================================
#               БОТ ДЛЯ ЮЗЕРОВ
# ==========================================

@user_router.message(CommandStart())
async def user_start(message: Message, state: FSMContext):
    await state.clear()
    name = message.from_user.first_name
    text = (
        f"Привет, <b>{name}</b>! 👋\n"
        f"Это бот для набора в команду <b>Markov</b>.\n"
        f"Мы ищем заряженных ребят, готовых развиваться в сфере $cama NFT.\n"
        f"Чтобы начать, нажми кнопку ниже и заполни короткую анкету. Это займет не более 2 минут."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Подать заявку", callback_data="start_form")]
    ])
    await message.answer(text, reply_markup=kb)

@user_router.callback_query(F.data == "start_form")
async def start_form(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "1/4 📍 Откуда вы узнали о нас?\n\n"
        "Пожалуйста, напиши конкретно откуда нас узнал: TikTok, Друг, пост в тг или другое"
    )
    await state.set_state(Form.source)
    await callback.answer()

@user_router.message(Form.source)
async def process_source(message: Message, state: FSMContext):
    await state.update_data(source=message.text)
    await message.answer(
        "2/4 📊 Что можете рассказать о себе?\n\n"
        "Напиши свой опыт: в каких прошлых тимах/проектах состоял, чем занимался (скам нфт через отс, доверие, фейк офф@ры т.д.). Почему мы должны взять именно тебя?"
    )
    await state.set_state(Form.experience)

@user_router.message(Form.experience)
async def process_experience(message: Message, state: FSMContext):
    await state.update_data(experience=message.text)
    await message.answer(
        "3/4 🧠 Как вы понимаете, что такое $cam и NFT?\n\n"
        "Опиши своими словами. Нам важно понять, шаришь ли ты в теме или просто хочешь залететь ради хайпа."
    )
    await state.set_state(Form.understanding)

@user_router.message(Form.understanding)
async def process_understanding(message: Message, state: FSMContext):
    await state.update_data(understanding=message.text)
    await message.answer(
        "4/4 💰 Чего вы ждете от работы в команде?\n\n"
        "Какие у тебя цели? (Заработок, опыт). Что готов делать и сколько времени уделять в день?"
    )
    await state.set_state(Form.expectations)

@user_router.message(Form.expectations)
async def process_expectations(message: Message, state: FSMContext):
    await state.update_data(expectations=message.text)
    data = await state.get_data()
    await state.clear()
    
    user_id = message.from_user.id
    username = message.from_user.username or "нет_юзернейма"
    name = message.from_user.full_name
    
    # Сохраняем в "БД"
    users_db[user_id] = {
        "username": username,
        "name": name,
        "answers": data,
        "status": "pending"
    }
    
    # Отправляем финальное сообщение юзеру
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отменить/Закрыть", callback_data="close")]
    ])
    await message.answer(
        "✅ <b>Заявка отправлена!</b>\n\n"
        "Мы внимательно изучим твой профиль. Ответ придет сюда (в этот бот) в течение 24 часов.",
        reply_markup=kb
    )
    
    # Отправляем заявку тебе в админ-бот
    app_id = str(user_id)  # Используем user_id как ID заявки для простоты
    applications_db[app_id] = user_id
    
    admin_text = (
        f"🔔 <b>НОВАЯ ЗАЯВКА!</b>\n\n"
        f"👤 <b>Юзер:</b> @{username} ({name})\n"
        f"🆔 <b>ID:</b> <code>{user_id}</code>\n\n"
        f"📍 <b>Источник:</b> {data['source']}\n\n"
        f"📊 <b>Опыт:</b> {data['experience']}\n\n"
        f"🧠 <b>Понимание $cam/NFT:</b> {data['understanding']}\n\n"
        f"💰 <b>Ожидания:</b> {data['expectations']}"
    )
    
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ ПРИНЯТЬ", callback_data=f"accept_{app_id}"),
            InlineKeyboardButton(text="❌ ОТКЛОНИТЬ", callback_data=f"reject_{app_id}")
        ]
    ])
    
    try:
        await admin_bot.send_message(ADMIN_ID, admin_text, reply_markup=admin_kb)
    except Exception as e:
        logging.error(f"Не удалось отправить сообщение админу: {e}")

@user_router.callback_query(F.data == "close")
async def close_msg(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer("Анкета закрыта.")

# ==========================================
#               АДМИН-БОТ
# ==========================================

@admin_router.message(Command("start"))
async def admin_start(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Сделать рассылку", callback_data="broadcast")]
    ])
    await message.answer("Админ-панель Markov.\nВыбери действие:", reply_markup=kb)

@admin_router.callback_query(F.data.startswith("accept_"))
async def accept_user(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    app_id = callback.data.split("_")[1]
    user_id = applications_db.get(app_id)
    
    if not user_id: return await callback.answer("Ошибка: заявка не найдена", show_alert=True)
    
    # Меняем статус
    users_db[user_id]["status"] = "accepted"
    
    # Пишем юзеру
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Вступить в тиму", url=TEAM_LINK)]
    ])
    try:
        await user_bot.send_message(
            user_id, 
            "🎉 <b>Поздравляем!</b> Вы приняты в команду <b>Markov</b>.\nСкорее залетай к нам!",
            reply_markup=kb
        )
        await callback.message.edit_text(callback.message.text + "\n\n✅ <b>СТАТУС: ПРИНЯТ</b>")
        await callback.answer("Пользователь принят!")
    except Exception as e:
        await callback.answer(f"Ошибка отправки: {e}", show_alert=True)

@admin_router.callback_query(F.data.startswith("reject_"))
async def reject_user(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    app_id = callback.data.split("_")[1]
    user_id = applications_db.get(app_id)
    
    if not user_id: return await callback.answer("Ошибка: заявка не найдена", show_alert=True)
    
    users_db[user_id]["status"] = "rejected"
    
    try:
        await user_bot.send_message(
            user_id, 
            "К сожалению, мы не можем взять вас в команду на данный момент. Возможно, в будущем у нас появятся новые вакансии. Удачи!"
        )
        await callback.message.edit_text(callback.message.text + "\n\n❌ <b>СТАТУС: ОТКЛОНЕН</b>")
        await callback.answer("Пользователь отклонен.")
    except Exception as e:
        await callback.answer(f"Ошибка отправки: {e}", show_alert=True)

# --- РАССЫЛКА ---
@admin_router.callback_query(F.data == "broadcast")
async def broadcast_start(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    await callback.message.answer("Отправь мне сообщение (текст/фото), которое нужно разослать всем пользователям, которые нажимали /start:")
    await state.set_state("waiting_for_broadcast")
    await callback.answer()

@admin_router.message(F.text, State("waiting_for_broadcast")) # Ловим текст
async def broadcast_send(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    count = 0
    fail = 0
    await message.answer("Начинаю рассылку...")
    
    for user_id in users_db.keys():
        try:
            await message.copy_to(chat_id=user_id) # Копирует сообщение как есть
            count += 1
            await asyncio.sleep(0.05) # Задержка против спам-бана
        except Exception:
            fail += 1
            
    await message.answer(f"✅ Рассылка завершена.\nУспешно: {count}\nОшибок: {fail}")

# ==========================================
#               ЗАПУСК
# ==========================================

async def main():
    dp_user = Dispatcher()
    dp_admin = Dispatcher()
    
    dp_user.include_router(user_router)
    dp_admin.include_router(admin_router)
    
    print("Боты запущены...")
    await asyncio.gather(
        dp_user.start_polling(user_bot),
        dp_admin.start_polling(admin_bot)
    )

if __name__ == "__main__":
    asyncio.run(main())