import telebot
import json
import os
from datetime import datetime, timedelta

# =========================
# Настройки
# =========================
BOT_TOKEN = "8793477879:AAEQsEUzEE2xST_m2S493XvzviJbTjF7yM4"
SUPPORT = "@imperiaVPN_support"
ADMIN_USERNAME = "Ilya_Alokhin"  # без @

bot = telebot.TeleBot(BOT_TOKEN)
USERS_FILE = "users.json"


# =========================
# Работа с JSON
# =========================
def load_users():
    if not os.path.exists(USERS_FILE):
        return {}

    try:
        with open(USERS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as file:
        json.dump(users, file, ensure_ascii=False, indent=4)


def get_user_key(user):
    if user.username:
        return user.username.lower()
    return f"id_{user.id}"


def is_admin(message):
    return message.from_user.username and message.from_user.username.lower() == ADMIN_USERNAME.lower()


def ensure_user_exists(user):
    users = load_users()
    user_key = get_user_key(user)

    if user_key not in users:
        users[user_key] = {
            "id": user.id,
            "username": user.username if user.username else None,
            "first_name": user.first_name if user.first_name else "",
            "balance": 0,
            "bonuses": 50,
            "keys": []
        }
    else:
        users[user_key]["id"] = user.id
        users[user_key]["username"] = user.username if user.username else users[user_key].get("username")
        users[user_key]["first_name"] = user.first_name if user.first_name else users[user_key].get("first_name", "")
        users[user_key].setdefault("balance", 0)
        users[user_key].setdefault("bonuses", 50)
        users[user_key].setdefault("keys", [])

    remove_expired_keys_from_data(users)
    save_users(users)
    return users[user_key]


# =========================
# Работа с ключами
# =========================
def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def parse_datetime(dt_string):
    return datetime.strptime(dt_string, "%Y-%m-%d %H:%M:%S")


def remove_expired_keys_from_data(users):
    current_time = datetime.now()

    for username, user_data in users.items():
        keys = user_data.get("keys", [])
        active_keys = []

        for key_data in keys:
            expires_at = key_data.get("expires_at")
            if not expires_at:
                continue

            try:
                expire_time = parse_datetime(expires_at)
                if current_time < expire_time:
                    active_keys.append(key_data)
            except Exception:
                continue

        user_data["keys"] = active_keys


def cleanup_expired_keys():
    users = load_users()
    remove_expired_keys_from_data(users)
    save_users(users)


def build_profile_text(user_data):
    username = user_data.get("username")
    display_username = f"@{username}" if username else f"id_{user_data.get('id')}"

    return (
        f"Профиль👤:\n\n"
        f"Пользователь: {display_username}\n"
        f"Баланс💲: {user_data.get('balance', 0)}\n"
        f"Бонусов🪙: {user_data.get('bonuses', 50)}\n\n"
        f"Ключи🔑:"
    )


def build_profile_markup(user_data):
    markup = telebot.types.InlineKeyboardMarkup()
    keys = user_data.get("keys", [])

    for index, key_data in enumerate(keys, start=1):
        markup.add(
            telebot.types.InlineKeyboardButton(
                text=str(index),
                callback_data=f"key_{index - 1}"
            )
        )

    markup.add(telebot.types.InlineKeyboardButton("Меню🛠️", callback_data="menu"))
    return markup


def format_duration_text(days):
    if days == 1:
        return "1 день"
    elif 2 <= days <= 4:
        return f"{days} дня"
    return f"{days} дней"


# =========================
# Команды
# =========================
@bot.message_handler(commands=['start'])
def start(message):
    cleanup_expired_keys()
    ensure_user_exists(message.from_user)

    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton("Бесплатный пробный период!🚀", callback_data="trial"))
    markup.add(telebot.types.InlineKeyboardButton("Купить VPN сервис!💳", callback_data="buy_vpn"))
    markup.add(telebot.types.InlineKeyboardButton("👤Мой профиль", callback_data="profile"))
    markup.add(telebot.types.InlineKeyboardButton("🆘Не работает VPN?", callback_data="sup"))

    bot.send_message(
        message.chat.id,
        "Привет! Я бот для покупки VPN сервиса Imperia VPN\nВыбери действие👇",
        reply_markup=markup
    )


@bot.message_handler(commands=['support'])
def support(message):
    cleanup_expired_keys()
    bot.send_message(
        message.chat.id,
        f"Для связи с поддержкой🛠️, пожалуйста,\nнапишите нам в Телеграм: {SUPPORT}"
    )


@bot.message_handler(commands=['addmoney'])
def addmoney(message):
    cleanup_expired_keys()

    if not is_admin(message):
        bot.reply_to(message, "❌ У тебя нет доступа к этой команде.")
        return

    args = message.text.split()
    if len(args) != 3:
        bot.reply_to(message, "Использование: /addmoney username количество")
        return

    username = args[1].replace("@", "").lower()

    try:
        amount = float(args[2])
    except ValueError:
        bot.reply_to(message, "❌ Количество должно быть числом.")
        return

    if amount < 0:
        bot.reply_to(message, "❌ Нельзя добавить отрицательную сумму.")
        return

    users = load_users()

    if username not in users:
        bot.reply_to(message, f"❌ Пользователь @{username} не найден в базе.")
        return

    users[username]["balance"] += amount
    save_users(users)

    bot.reply_to(
        message,
        f"✅ Пользователю @{username} начислено {amount}\n💲 Новый баланс: {users[username]['balance']}"
    )


@bot.message_handler(commands=['remmoney'])
def remmoney(message):
    cleanup_expired_keys()

    if not is_admin(message):
        bot.reply_to(message, "❌ У тебя нет доступа к этой команде.")
        return

    args = message.text.split()
    if len(args) != 3:
        bot.reply_to(message, "Использование: /remmoney username количество")
        return

    username = args[1].replace("@", "").lower()

    try:
        amount = float(args[2])
    except ValueError:
        bot.reply_to(message, "❌ Количество должно быть числом.")
        return

    if amount < 0:
        bot.reply_to(message, "❌ Нельзя снять отрицательную сумму.")
        return

    users = load_users()

    if username not in users:
        bot.reply_to(message, f"❌ Пользователь @{username} не найден в базе.")
        return

    current_balance = users[username].get("balance", 0)

    if current_balance < amount:
        bot.reply_to(message, f"❌ Недостаточно средств у @{username}\nТекущий баланс: {current_balance}")
        return

    users[username]["balance"] -= amount
    save_users(users)

    bot.reply_to(
        message,
        f"✅ У пользователя @{username} снято {amount}\n💲 Новый баланс: {users[username]['balance']}"
    )


@bot.message_handler(commands=['give_key'])
def give_key(message):
    cleanup_expired_keys()

    if not is_admin(message):
        bot.reply_to(message, "❌ У тебя нет доступа к этой команде.")
        return

    args = message.text.split(maxsplit=3)
    if len(args) != 4:
        bot.reply_to(message, "Использование: /give_key username ссылка длительность_в_днях")
        return

    username = args[1].replace("@", "").lower()
    subscription_link = args[2].strip()

    try:
        duration_days = int(args[3])
    except ValueError:
        bot.reply_to(message, "❌ Длительность должна быть целым числом в днях.")
        return

    if duration_days <= 0:
        bot.reply_to(message, "❌ Длительность должна быть больше 0.")
        return

    users = load_users()

    if username not in users:
        bot.reply_to(message, f"❌ Пользователь @{username} не найден в базе.")
        return

    issued_at = datetime.now()
    expires_at = issued_at + timedelta(days=duration_days)

    key_data = {
        "link": subscription_link,
        "duration_days": duration_days,
        "issued_at": issued_at.strftime("%Y-%m-%d %H:%M:%S"),
        "expires_at": expires_at.strftime("%Y-%m-%d %H:%M:%S")
    }

    users[username].setdefault("keys", [])
    users[username]["keys"].append(key_data)
    save_users(users)

    bot.reply_to(
        message,
        f"✅ Пользователю @{username} выдан ключ\n"
        f"🔗 Ссылка: {subscription_link}\n"
        f"⏳ Длительность: {format_duration_text(duration_days)}\n"
        f"🗓 Действует до: {key_data['expires_at']}"
    )

    try:
        user_id = users[username]["id"]
        bot.send_message(
            user_id,
            f"🔑 Вам выдан новый ключ VPN\n"
            f"⏳ Длительность: {format_duration_text(duration_days)}\n"
            f"🗓 Действует до: {key_data['expires_at']}\n"
            f"Откройте профиль, чтобы посмотреть ключ."
        )
    except Exception:
        pass


# =========================
# Callback-кнопки
# =========================
@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    cleanup_expired_keys()
    ensure_user_exists(call.from_user)

    users = load_users()
    user_key = get_user_key(call.from_user)
    user_data = users.get(user_key, {})

    if call.data == "trial":
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("Меню🛠️", callback_data="menu"))

        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "Информация о бесплатном пробном периоде 🚀\n\n"
                "1. Длительность: 3 дня\n"
                "2. Доступ к серверам: Все\n"
                "3. Ограничение трафика: 10 ГБ\n"
                "4. Поддержка: 24/7\n\n"
                "Для активации бесплатного пробного периода, пожалуйста, "
                "свяжитесь с нашей поддержкой через команду /support"
            ),
            reply_markup=markup
        )

    elif call.data == "buy_vpn":
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("Меню🛠️", callback_data="menu"))

        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "Информация о подписке💳\n\n"
                "1. Длительность: 30 дней\n"
                "2. Доступ к серверам: Все\n"
                "3. Ограничение трафика: 100 ГБ\n"
                "4. Поддержка: 24/7\n"
                "5. Стоимость: 100р\n\n"
                "Для активации подписки, пожалуйста, свяжитесь с нашей поддержкой через команду /support"
            ),
            reply_markup=markup
        )

    elif call.data == "menu":
        start(call.message)

    elif call.data == "sup":
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("Меню🛠️", callback_data="menu"))

        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=f"Для связи с поддержкой🛠️, пожалуйста, напишите нам в Телеграм: {SUPPORT}",
            reply_markup=markup
        )

    elif call.data == "profile":
        users = load_users()
        user_data = users.get(user_key, {})

        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=build_profile_text(user_data),
            reply_markup=build_profile_markup(user_data)
        )

    elif call.data.startswith("key_"):
        users = load_users()
        user_data = users.get(user_key, {})
        keys = user_data.get("keys", [])

        try:
            key_index = int(call.data.split("_")[1])
        except ValueError:
            bot.answer_callback_query(call.id, "Ошибка ключа")
            return

        if key_index < 0 or key_index >= len(keys):
            bot.answer_callback_query(call.id, "Ключ не найден или уже истёк")
            return

        key_data = keys[key_index]

        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("Меню🛠️", callback_data="menu"))
        markup.add(telebot.types.InlineKeyboardButton("Назад в профиль👤", callback_data="profile"))

        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                f"Ключ #{key_index + 1}🔑\n\n"
                f"Длительность: {format_duration_text(key_data['duration_days'])}\n"
                f"Ссылка на активацию:\n{key_data['link']}\n\n"
                f"Действует до: {key_data['expires_at']}"
            ),
            reply_markup=markup
        )


# =========================
# Запуск
# =========================
print("Бот запущен...")
bot.polling(non_stop=True)