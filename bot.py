import asyncio
import logging
import json
import os
from dotenv import load_dotenv 
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from keyboards import main_menu, room_menu, task_actions, cancel_keyboard

# Настройка логирования
logging.basicConfig(level=logging.INFO)
load_dotenv()
# Токен бота
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Состояния FSM
class Form(StatesGroup):
    waiting_for_room = State()
    waiting_for_task = State()

# Работа с данными комнат
class RoomManager:
    @staticmethod
    def get_room_file(room_id: str) -> str:
        """Получить путь к файлу комнаты"""
        os.makedirs("rooms", exist_ok=True)
        return f"rooms/room_{room_id}.json"
    
    @staticmethod
    def load_room(room_id: str) -> dict:
        """Загрузить данные комнаты"""
        file_path = RoomManager.get_room_file(room_id)
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"tasks": [], "users": [], "next_id": 1}
    
    @staticmethod
    def save_room(room_id: str, data: dict):
        """Сохранить данные комнаты"""
        file_path = RoomManager.get_room_file(room_id)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    @staticmethod
    def add_user_to_room(room_id: str, user_id: int, username: str):
        """Добавить пользователя в комнату"""
        data = RoomManager.load_room(room_id)
        user_info = {"id": user_id, "username": username}
        if user_info not in data["users"]:
            data["users"].append(user_info)
            RoomManager.save_room(room_id, data)

# Хранилище текущих комнат пользователей
USER_ROOMS_FILE = "user_rooms.json"

def load_user_rooms() -> dict:
    """Загрузить привязки пользователей к комнатам"""
    if os.path.exists(USER_ROOMS_FILE):
        try:
            with open(USER_ROOMS_FILE, 'r', encoding='utf-8') as f:
                # Конвертируем ключи обратно в int
                data = json.load(f)
                return {int(k): v for k, v in data.items()}
        except Exception as e:
            logging.error(f"Ошибка загрузки user_rooms: {e}")
            return {}
    return {}

def save_user_rooms():
    """Сохранить привязки пользователей к комнатам"""
    try:
        # Конвертируем ключи в строки для JSON
        data = {str(k): v for k, v in user_rooms.items()}
        with open(USER_ROOMS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.error(f"Ошибка сохранения user_rooms: {e}")

# Загружаем существующие привязки при запуске
user_rooms = load_user_rooms()

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())

# Хэндлеры
@dp.message(CommandStart())
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    
    # Проверяем, был ли пользователь уже в комнате
    if user_id in user_rooms:
        room_id = user_rooms[user_id]
        await message.answer(
            f"👋 С возвращением, {message.from_user.first_name}!\n\n"
            f"Вы находитесь в комнате: <b>{room_id}</b>",
            reply_markup=room_menu()
        )
        await show_tasks(message)
    else:
        await message.answer(
            f"👋 Привет, {message.from_user.first_name}!\n\n"
            "Это бот для управления общими задачами.\n"
            "Для начала работы введите ID комнаты или создайте новую.\n\n"
            "Используйте команду /room для входа в комнату.",
            reply_markup=main_menu()
        )

@dp.message(Command("room"))
@dp.message(F.text == "🚪 Комната")
@dp.message(F.text == "🔄 Сменить комнату")
async def cmd_room(message: Message, state: FSMContext):
    """Вход в комнату"""
    await state.set_state(Form.waiting_for_room)
    await message.answer(
        "Введите ID комнаты для входа.\n"
        "Можете использовать любое слово (например: work, home, family)\n\n"
        "Если комнаты не существует, она будет создана.",
        reply_markup=cancel_keyboard()
    )

@dp.message(Form.waiting_for_room, F.text == "❌ Отмена")
async def cancel_room(message: Message, state: FSMContext):
    """Отмена входа в комнату"""
    await state.clear()
    keyboard = room_menu() if message.from_user.id in user_rooms else main_menu()
    await message.answer("Действие отменено.", reply_markup=keyboard)

@dp.message(Form.waiting_for_room)
async def process_room(message: Message, state: FSMContext):
    """Обработка входа в комнату"""
    room_id = message.text.strip().lower()
    user_rooms[message.from_user.id] = room_id
    save_user_rooms() 
    
    RoomManager.add_user_to_room(room_id, message.from_user.id, message.from_user.username or "Unknown")
    
    await state.clear()
    await message.answer(
        f"✅ Вы вошли в комнату: <b>{room_id}</b>\n"
        "Теперь вы можете просматривать и управлять задачами.",
        reply_markup=room_menu()
    )
    await show_tasks(message)

@dp.message(F.text == "ℹ️ Инфо о комнате")
async def room_info(message: Message):
    """Информация о комнате"""
    if message.from_user.id not in user_rooms:
        await message.answer("Вы не находитесь в комнате. Используйте /room для входа.")
        return
    
    room_id = user_rooms[message.from_user.id]
    data = RoomManager.load_room(room_id)
    
    users_list = "\n".join([f"• @{u['username']}" if u['username'] != 'Unknown' else f"• User {u['id']}" 
                            for u in data['users']])
    
    await message.answer(
        f"📍 <b>Комната:</b> {room_id}\n"
        f"👥 <b>Участников:</b> {len(data['users'])}\n"
        f"📋 <b>Задач:</b> {len(data['tasks'])}\n\n"
        f"<b>Участники:</b>\n{users_list if users_list else 'Нет участников'}"
    )

@dp.message(F.text == "📋 Мои задачи")
async def show_tasks(message: Message):
    """Показать список задач"""
    if message.from_user.id not in user_rooms:
        await message.answer("Вы не находитесь в комнате. Используйте /room для входа.", 
                           reply_markup=main_menu())
        return
    
    room_id = user_rooms[message.from_user.id]
    data = RoomManager.load_room(room_id)
    
    if not data['tasks']:
        await message.answer("📝 Список задач пуст.\nДобавьте новую задачу!", 
                           reply_markup=room_menu())
        return
    
    # Отправляем заголовок
    completed = sum(1 for t in data['tasks'] if t['completed'])
    total = len(data['tasks'])
    await message.answer(
        f"📋 <b>Задачи комнаты {room_id}</b>\n"
        f"Выполнено: {completed}/{total}\n"
    )
    
    # Отправляем каждую задачу отдельным сообщением с кнопками
    for task in data['tasks']:
        status = "✅" if task['completed'] else "⭕️"
        text_style = "<s>" if task['completed'] else ""
        text_end = "</s>" if task['completed'] else ""
        
        await message.answer(
            f"{status} {text_style}{task['text']}{text_end}",
            reply_markup=task_actions(task['id'], task['completed'])
        )

@dp.message(F.text == "➕ Добавить задачу")
async def add_task_start(message: Message, state: FSMContext):
    """Начало добавления задачи"""
    if message.from_user.id not in user_rooms:
        await message.answer("Вы не находитесь в комнате. Используйте /room для входа.", 
                           reply_markup=main_menu())
        return
    
    await state.set_state(Form.waiting_for_task)
    await message.answer(
        "Введите текст новой задачи:",
        reply_markup=cancel_keyboard()
    )

@dp.message(Form.waiting_for_task, F.text == "❌ Отмена")
async def cancel_task(message: Message, state: FSMContext):
    """Отмена добавления задачи"""
    await state.clear()
    await message.answer("Добавление задачи отменено.", reply_markup=room_menu())

@dp.message(Form.waiting_for_task)
async def add_task_finish(message: Message, state: FSMContext):
    """Завершение добавления задачи"""
    room_id = user_rooms[message.from_user.id]
    data = RoomManager.load_room(room_id)
    
    new_task = {
        "id": data['next_id'],
        "text": message.text,
        "completed": False,
        "created_by": message.from_user.username or f"User_{message.from_user.id}"
    }
    
    data['tasks'].append(new_task)
    data['next_id'] += 1
    RoomManager.save_room(room_id, data)
    
    await state.clear()
    await message.answer("✅ Задача добавлена!", reply_markup=room_menu())
    await show_tasks(message)

async def send_tasks_to_chat(chat_id: int, room_id: str, data: dict):
    """Отправить список задач в чат"""
    if not data['tasks']:
        await bot.send_message(
            chat_id,
            "📝 Список задач пуст.\nДобавьте новую задачу!",
            reply_markup=room_menu()
        )
        return
    
    # Отправляем заголовок
    completed = sum(1 for t in data['tasks'] if t['completed'])
    total = len(data['tasks'])
    await bot.send_message(
        chat_id,
        f"📋 <b>Задачи комнаты {room_id}</b>\n"
        f"Выполнено: {completed}/{total}\n"
    )
    
    # Отправляем каждую задачу отдельным сообщением с кнопками
    for task in data['tasks']:
        status = "✅" if task['completed'] else "⭕️"
        text_style = "<s>" if task['completed'] else ""
        text_end = "</s>" if task['completed'] else ""
        
        await bot.send_message(
            chat_id,
            f"{status} {text_style}{task['text']}{text_end}",
            reply_markup=task_actions(task['id'], task['completed'])
        )

@dp.callback_query(F.data.startswith("toggle_"))
async def toggle_task(callback: CallbackQuery):
    """Переключение статуса задачи"""
    user_id = callback.from_user.id  # Используем ID пользователя из callback
    
    if user_id not in user_rooms:
        await callback.answer("Вы не находитесь в комнате!")
        return
    
    task_id = int(callback.data.split("_")[1])
    room_id = user_rooms[user_id]
    data = RoomManager.load_room(room_id)
    
    for task in data['tasks']:
        if task['id'] == task_id:
            task['completed'] = not task['completed']
            break
    
    RoomManager.save_room(room_id, data)
    
    await callback.answer("✅ Статус обновлен!")
    await callback.message.delete()
    
    # Отправляем обновленный список задач
    await send_tasks_to_chat(callback.message.chat.id, room_id, data)

@dp.callback_query(F.data.startswith("delete_"))
async def delete_task(callback: CallbackQuery):
    """Удаление задачи"""
    user_id = callback.from_user.id  # Используем ID пользователя из callback
    
    if user_id not in user_rooms:
        await callback.answer("Вы не находитесь в комнате!")
        return
    
    task_id = int(callback.data.split("_")[1])
    room_id = user_rooms[user_id]
    data = RoomManager.load_room(room_id)
    
    data['tasks'] = [t for t in data['tasks'] if t['id'] != task_id]
    RoomManager.save_room(room_id, data)
    
    await callback.answer("🗑 Задача удалена!")
    await callback.message.delete()
    
    # Отправляем обновленный список задач
    await send_tasks_to_chat(callback.message.chat.id, room_id, data)


async def main():
    """Запуск бота"""
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())