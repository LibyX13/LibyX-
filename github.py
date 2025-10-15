import platform
from io import BytesIO
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from PIL import ImageGrab
import threading
import tkinter as tk
import cv2
import asyncio
import psutil
import os
import logging
from telegram.ext import ApplicationBuilder, CommandHandler

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TOKEN = 'ВАШ_ТЕЛЕГАММ_ТОКЕН' #заменить на свои данные

INTERFACE_NAME = "Ethernet"

AUTHORIZED_USERNAME = "ВАШ_ЮЗЕРНЕЙМ" #заменить на свои данные

Version = "00.4.08" #заменить на свои данные

NEWS_LIST = [ #редактировать под себя
    "Новости компании:\n1. Новости один\n2. Новости два\n3. Новость 3",
    f"Версия: {Version}",
    "Ваша строка"
]

active_window = None
active_label = None

def minimize_all_windows():
    import pyautogui
    pyautogui.hotkey('winleft', 'd')
def show_text_window(text):
    global active_window, active_label

    def run():
        global active_window, active_label
        if active_window and active_window.winfo_exists():
            active_label.config(text=text)
            active_window.attributes("-topmost", True)
        else:
            active_window = tk.Tk()
            active_window.overrideredirect(True)
            active_window.geometry("+100+100")
            active_window.attributes("-topmost", True)

            def disable_event():
                pass
            active_window.protocol("WM_DELETE_WINDOW", disable_event)

            active_label = tk.Label(active_window, text=text, font=("Arial", 50))
            active_label.pack(padx=20, pady=20)
            active_window.resizable(False, False)

        active_window.mainloop()

    threading.Thread(target=run).start()

async def news(update, context):
    news_text = "\n\n".join(NEWS_LIST)
    await update.message.reply_text(news_text)
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.username != AUTHORIZED_USERNAME:
        return
    keyboard = [
        [
            InlineKeyboardButton("Выключение", callback_data='shutdown'),
            InlineKeyboardButton("Перезагрузка", callback_data='restart')
        ],
        [
            InlineKeyboardButton("Скриншот", callback_data='screenshot'),
            InlineKeyboardButton("Фото", callback_data='camera_photo')
        ],
        [
            InlineKeyboardButton("Краш ПК", callback_data='close_windows'),
            InlineKeyboardButton("Сообщение", callback_data='show_text')
        ],
        [
            InlineKeyboardButton("Win + D", callback_data='minimize_all'),
            InlineKeyboardButton("Отключиться", callback_data='exit')
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(f'Управление ПК {Version}:', reply_markup=reply_markup)

async def close_all_windows(os_type):
    try:
        if os_type == 'Windows':
            apps_to_close = [
                "notepad.exe", "chrome.exe", "firefox.exe", "edge.exe", "explorer.exe",
                "word.exe", "excel.exe", "powershell.exe", "cmd.exe"
            ]
            for app in apps_to_close:
                os.system(f'taskkill /f /im {app} >nul 2>&1')
        elif os_type == 'Linux':
            apps_to_close = ["firefox", "chrome", "gedit", "nautilus", "code"]
            for app in apps_to_close:
                os.system(f"killall {app} > /dev/null 2>&1")
        else:
            return "ОС не поддерживается для закрытия окон."
        return "Все окна (приложения) были закрыты (если запущены)."
    except Exception as e:
        return f"Ошибка при попытке закрыть окна: {e}"

async def take_screenshot():
    try:
        screenshot = ImageGrab.grab()
        byte_io = BytesIO()
        screenshot.save(byte_io, format='PNG')
        byte_io.seek(0)
        return byte_io
    except Exception as e:
        return None

async def send_camera_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    def capture_image():
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        if ret:
            _, buf = cv2.imencode('.jpg', frame)
            return buf.tobytes()
        return None

    image_bytes = await asyncio.get_event_loop().run_in_executor(None, capture_image)

    if image_bytes:
        await context.bot.send_photo(chat_id=update.effective_chat.id, photo=image_bytes)
    else:
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Не удалось получить изображение с камеры.")

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or user.username != AUTHORIZED_USERNAME:
        if update.callback_query:
            await update.callback_query.answer("Бот выключен или у вас нет доступа.", show_alert=True)
        return

    query = update.callback_query
    await query.answer()

    os_type = platform.system()

    if query.data == 'shutdown':
        try:
            if os_type == 'Windows':
                os.system('shutdown /s /t 0')
            elif os_type == 'Linux':
                os.system('sudo shutdown now')
            else:
                await query.edit_message_text(text="Операционная система не поддерживается.")
                return
        except Exception as e:
            await query.edit_message_text(text=f"Ошибка при выключении: {e}")

    elif query.data == 'exit':
        try:
            for proc in psutil.process_iter(['name']):
                if proc.info['name'] and proc.info['name'].lower() == 'github.exe': #ЗАМЕНИТЬ НА НАЗВАНИЕ EXE ФАЙЛА
                    proc.terminate()
            await query.edit_message_text(text="Программа отключена с ПК.")
        except Exception as e:
            await query.edit_message_text(text=f"Ошибка при закрытии: {e}")

    elif query.data == 'restart':
        try:
            if os_type == 'Windows':
                os.system('shutdown /r /t 0')
            elif os_type == 'Linux':
                os.system('sudo reboot')
            else:
                await query.edit_message_text(text="Операционная система не поддерживается.")
                return
        except Exception as e:
            await query.edit_message_text(text=f"Ошибка при перезагрузке: {e}")

    elif query.data == 'close_windows':
        result = await close_all_windows(os_type)
        await query.edit_message_text(text=result)

    elif query.data == 'screenshot':
        image_stream = await take_screenshot()
        if image_stream:
            await context.bot.send_photo(chat_id=update.effective_chat.id, photo=image_stream)
        else:
            await query.edit_message_text(text="Не удалось сделать скриншот.")

    elif query.data == 'show_text':
        await query.edit_message_text(text="Отправьте сообщение для ПК")

    elif query.data == 'camera_photo':
        await send_camera_photo(update, context)

    elif query.data == 'minimize_all':
        try:
            minimize_all_windows()
            await query.edit_message_text(text="Все окна свернуты.")
        except Exception as e:
            await query.edit_message_text(text=f"Ошибка: {e}")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    if not user or user.username != AUTHORIZED_USERNAME:
        return
    text = update.message.text
    show_text_window(text)
    await update.message.reply_text("Сообщение отправлено на ПК")

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(CommandHandler('news', news))

    app.run_polling()

if __name__ == '__main__':
    main()