from flask import Flask, request
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import os
from datetime import datetime, timedelta
from supabase import create_client, Client
import logging

# --- НАСТРОЙКА ЛОГИРОВАНИЯ ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- НАСТРОЙКИ SUPABASE ---
SUPABASE_URL = "https://qbykbcpecshkveedvswy.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFieWtiY3BlY3Noa3ZlZWR2c3d5Iiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc4OTIyNzU3MywiZXhwIjoyMTA0ODAzNTczfQ.O38QK3bkzG9WWrURjsTsdI9S6IV_5hLkSQT0rG2JdtA"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# --- НАСТРОЙКИ БОТА ---
TOKEN = "8893691800:AAH3dIYh9TDqPFZV4TKSjOzEB1n5XcIA-zM"
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# Название твоего автосервиса (можешь поменять)
SERVICE_NAME = "АвтоПлюс"

# --- ПРОВЕРКА ПОДПИСКИ ---
def check_subscription(user_id):
    try:
        response = supabase.table('reminders').select('start_date').eq('user_id', user_id).limit(1).execute()
        data = response.data
        
        if not data:
            start_date = datetime.now().isoformat()
            supabase.table('reminders').insert({
                'user_id': user_id,
                'text': 'Привет!',
                'start_date': start_date
            }).execute()
            return True
        else:
            start_date = datetime.fromisoformat(data[0]['start_date'])
            if datetime.now() - start_date > timedelta(days=365): # Демо-режим на год
                return False
            return True
    except Exception as e:
        logging.error(f"Ошибка в check_subscription: {e}")
        return True

# --- ГЛАВНОЕ МЕНЮ (КНОПКИ) ---
def get_main_menu():
    markup = InlineKeyboardMarkup()
    btn1 = InlineKeyboardButton("📅 Записаться на ТО", callback_data="book_to")
    btn2 = InlineKeyboardButton("🔔 Мои напоминания", callback_data="my_reminders")
    btn3 = InlineKeyboardButton("💳 Оплатить", callback_data="pay")
    markup.add(btn1)
    markup.add(btn2, btn3)
    return markup

# --- КОМАНДА START ---
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.chat.id
    check_subscription(user_id)
    
    text = (f"Привет! Я бот для автосервиса {SERVICE_NAME}. "
            f"Я умею записывать на ТО, напоминать о визите и принимать оплату.\n\n"
            f"Выберите действие:")
    
    bot.send_message(user_id, text, reply_markup=get_main_menu())

# --- ОБРАБОТКА НАЖАТИЙ НА КНОПКИ ---
@bot.callback_query_handler(func=lambda call: True)
def callback_inline(call):
    try:
        if call.message:
            if call.data == "book_to":
                bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                      text="📅 Отлично! Напишите, на какое число и время вам удобно записаться (например: 'Завтра в 15:00').",
                                      reply_markup=None)
                bot.register_next_step_handler(call.message, process_booking)
                
            elif call.data == "my_reminders":
                user_id = call.message.chat.id
                response = supabase.table('reminders').select('text').eq('user_id', user_id).neq('text', 'Привет!').execute()
                rows = response.data
                if rows:
                    answer = "🔔 Ваши записи:\n" + "\n".join([f"• {row['text']}" for row in rows])
                else:
                    answer = "У вас пока нет записей."
                bot.send_message(call.message.chat.id, answer, reply_markup=get_main_menu())
                
            elif call.data == "pay":
                bot.send_message(call.message.chat.id, "💳 Для оплаты переведите сумму на карту: 0000 0000 0000 0000 (Сбер) и отправьте скриншот администратору.", reply_markup=get_main_menu())
    except Exception as e:
        logging.error(f"Ошибка в callback: {e}")

# --- ФУНКЦИЯ ЗАПИСИ ---
def process_booking(message):
    user_id = message.chat.id
    text = message.text
    try:
        supabase.table('reminders').insert({
            'user_id': user_id,
            'text': f"Запись: {text}",
            'start_date': datetime.now().isoformat()
        }).execute()
        bot.reply_to(message, "✅ Вы записаны! Мы напомним вам за день до визита.", reply_markup=get_main_menu())
    except Exception as e:
        bot.reply_to(message, "❌ Произошла ошибка. Попробуйте позже.", reply_markup=get_main_menu())

# --- ВЕБХУК ---
@app.route('/webhook', methods=['POST'])
def webhook():
    json_data = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_data)
    bot.process_new_updates([update])
    return 'OK', 200

@app.route('/')
def index():
    return "Бот для автосервиса работает!"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))