from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

def main_menu():
    """Главное меню"""
    kb = ReplyKeyboardBuilder()
    kb.button(text="📋 Мои задачи")
    kb.button(text="➕ Добавить задачу")
    kb.button(text="🚪 Комната")
    kb.adjust(2, 1)
    return kb.as_markup(resize_keyboard=True)

def room_menu():
    """Меню управления комнатой"""
    kb = ReplyKeyboardBuilder()
    kb.button(text="📋 Мои задачи")
    kb.button(text="➕ Добавить задачу")
    kb.button(text="🔄 Сменить комнату")
    kb.button(text="ℹ️ Инфо о комнате")
    kb.adjust(2, 2)
    return kb.as_markup(resize_keyboard=True)

def task_actions(task_id: int, is_completed: bool):
    """Кнопки действий для задачи"""
    kb = InlineKeyboardBuilder()
    
    status_text = "✅" if not is_completed else "❌"
    kb.button(text=status_text, callback_data=f"toggle_{task_id}")
    kb.button(text="🗑 Удалить", callback_data=f"delete_{task_id}")
    
    kb.adjust(1)
    return kb.as_markup()

def cancel_keyboard():
    """Клавиатура отмены"""
    kb = ReplyKeyboardBuilder()
    kb.button(text="❌ Отмена")
    return kb.as_markup(resize_keyboard=True)
