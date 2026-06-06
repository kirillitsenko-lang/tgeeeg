import asyncio
import os
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

# ======================= ЗАГРУЗКА ПЕРЕМЕННЫХ =======================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
MANAGER_GROUP_ID = int(os.getenv("MANAGER_GROUP_ID"))

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не задан в переменных окружения")
if not MANAGER_GROUP_ID:
    raise ValueError("MANAGER_GROUP_ID не задан в переменных окружения")

# ======================= НАСТРОЙКА ЛОГИРОВАНИЯ =======================
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ======================= ИНИЦИАЛИЗАЦИЯ БОТА =======================
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ======================= МАШИНА СОСТОЯНИЙ =======================
class ShiftForm(StatesGroup):
    city = State()
    full_name = State()
    date = State()
    start_time = State()
    duration = State()
    phone = State()

class ComplexForm(StatesGroup):
    waiting_for_text = State()
    waiting_for_phone = State()

# ======================= ОБРАБОТЧИКИ =======================

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    welcome_text = (
        "👋 Добро пожаловать!\n\n"
        "Для начала работы используйте кнопки ниже.\n"
        "Если бот не отвечает – просто отправьте /start"
    )
    await message.answer(welcome_text)

    info_text = (
        "📌 **Внимание!**\n"
        "Заявки на смены обрабатываются менеджерами в течение 30 минут\n"
        "с 8:00 до 22:00 по МСК.\n"
        "Планируйте и подавайте заявку заранее!\n\n"
        "⬇️ **Выберите действие:**"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Открыть смену", callback_data="open_shift")],
        [InlineKeyboardButton(text="📞 Связь с менеджером", callback_data="complex_question")]
    ])
    await message.answer(info_text, reply_markup=keyboard, parse_mode="Markdown")

@dp.message(Command("test"))
async def cmd_test(message: Message):
    try:
        await bot.send_message(chat_id=MANAGER_GROUP_ID, text="✅ Тестовое сообщение от бота.")
        await message.answer("Тестовое сообщение отправлено в группу.")
    except Exception as e:
        await message.answer(f"Ошибка отправки: {e}")

# ---- Ветка "Открыть смену" ----
@dp.callback_query(F.data == "open_shift")
async def start_shift_form(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите ваш город:")
    await state.set_state(ShiftForm.city)
    await callback.answer()

@dp.message(ShiftForm.city)
async def process_city(message: Message, state: FSMContext):
    await state.update_data(city=message.text)
    await message.answer("Введите ваши ФИО полностью:")
    await state.set_state(ShiftForm.full_name)

@dp.message(ShiftForm.full_name)
async def process_full_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text)
    # ИЗМЕНЁННЫЙ ПРИМЕР ДАТЫ
    await message.answer("Введите дату смены в формате ГГГГ-ММ-ДД (например, 1984-01-01):")
    await state.set_state(ShiftForm.date)

@dp.message(ShiftForm.date)
async def process_date(message: Message, state: FSMContext):
    await state.update_data(date=message.text)
    await message.answer("Введите время начала смены в формате ЧЧ:ММ (например, 09:00):")
    await state.set_state(ShiftForm.start_time)

@dp.message(ShiftForm.start_time)
async def process_start_time(message: Message, state: FSMContext):
    await state.update_data(start_time=message.text)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="12 часов", callback_data="duration_12"),
         InlineKeyboardButton(text="24 часа", callback_data="duration_24")]
    ])
    await message.answer("Выберите длительность смены:", reply_markup=keyboard)
    await state.set_state(ShiftForm.duration)

@dp.callback_query(ShiftForm.duration)
async def process_duration(callback: CallbackQuery, state: FSMContext):
    duration = "12" if callback.data == "duration_12" else "24"
    await state.update_data(duration=duration)
    await callback.message.answer("Введите ваш контактный номер телефона (с +7):")
    await state.set_state(ShiftForm.phone)
    await callback.answer()

@dp.message(ShiftForm.phone)
async def process_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text)
    data = await state.get_data()

    report = (
        f"📋 **НОВАЯ ЗАЯВКА НА СМЕНУ**\n\n"
        f"👤 ФИО: {data['full_name']}\n"
        f"🌆 Город: {data['city']}\n"
        f"📅 Дата: {data['date']}\n"
        f"⏰ Начало: {data['start_time']}\n"
        f"🕒 Длительность: {data['duration']} часов\n"
        f"📞 Телефон: {data['phone']}\n"
        f"🆔 Chat ID: `{message.from_user.id}`\n"
        f"👤 Username: @{message.from_user.username or 'нет'}"
    )

    try:
        await bot.send_message(chat_id=MANAGER_GROUP_ID, text=report, parse_mode="Markdown")
        logger.info(f"Заявка от {message.from_user.id} отправлена в группу {MANAGER_GROUP_ID}.")
    except Exception as e:
        logger.error(f"Ошибка отправки в группу: {e}")
        await message.answer("❌ Произошла ошибка при отправке заявки. Попробуйте позже.")
        await state.clear()
        return

    user_answer = (
        "✅ **Ваша заявка принята!**\n\n"
        "Менеджер подключит вам смену в ближайшее время.\n\n"
        "Если вдруг возникла какая-нибудь ошибка или появились вопросы – "
        "пишите по номеру **+79995444346** (Макс, Telegram).\n\n"
        "Для подачи новой заявки введите команду **/start**."
    )
    await message.answer(user_answer, parse_mode="Markdown")
    await state.clear()

# ---- Ветка "Связь с менеджером" (ранее "Сложный вопрос") ----
@dp.callback_query(F.data == "complex_question")
async def start_complex_form(callback: CallbackQuery, state: FSMContext):
    await state.update_data(question_text=None, phone=None)
    await state.set_state(ComplexForm.waiting_for_text)
    await callback.message.answer("Опишите, что именно нужно решить (повышение года аккаунта, восстановление доступа, скрестить возраст и т.п.). После этого укажите номер телефона для связи.")
    await callback.answer()

@dp.message(ComplexForm.waiting_for_text)
async def process_complex_text(message: Message, state: FSMContext):
    await state.update_data(question_text=message.text)
    await message.answer("Укажите ваш контактный номер телефона (с +7) – менеджер свяжется с вами по этому номеру.")
    await state.set_state(ComplexForm.waiting_for_phone)

@dp.message(ComplexForm.waiting_for_phone)
async def process_complex_phone(message: Message, state: FSMContext):
    user_phone = message.text
    data = await state.get_data()
    question_text = data.get('question_text', 'не указан')

    report = (
        f"📞 **ЗАПРОС НА СВЯЗЬ С МЕНЕДЖЕРОМ**\n\n"
        f"👤 Username: @{message.from_user.username or 'нет'}\n"
        f"🆔 User ID: `{message.from_user.id}`\n"
        f"📞 Телефон: {user_phone}\n"
        f"📝 Текст запроса:\n{question_text}"
    )

    try:
        await bot.send_message(chat_id=MANAGER_GROUP_ID, text=report, parse_mode="Markdown")
        logger.info(f"Запрос на связь от {message.from_user.id} отправлен в группу {MANAGER_GROUP_ID}.")
    except Exception as e:
        logger.error(f"Ошибка отправки запроса в группу: {e}")
        await message.answer("❌ Произошла ошибка. Попробуйте позже.")
        await state.clear()
        return

    user_answer = (
        "✅ **Ваш запрос передан менеджеру!**\n\n"
        "Ожидайте звонка или сообщения в Telegram по указанному номеру телефона.\n\n"
        "Если хотите открыть смену, отправьте **/start** и выберите соответствующую кнопку."
    )
    await message.answer(user_answer, parse_mode="Markdown")
    await state.clear()

# ---- Команда отмены ----
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Нет активного действия для отмены.")
        return
    await state.clear()
    await message.answer("Действие отменено. Напишите /start для начала.")

# ======================= ЗАПУСК БОТА =======================
async def main():
    logger.info("Запуск бота...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())