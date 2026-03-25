import time
import telebot
from config import TELEGRAM_TOKEN, ADMIN_CHAT_ID
from database import (
    init_db,
    add_account, list_accounts, delete_account,
    add_user, assign_account, revoke_account, remove_user,
    get_user_services, get_user_account_by_service,
    list_users, switch_user_account,
    add_admin, remove_admin, list_admins, is_admin_in_db,
    get_user_subscription_details
)
from email_reader import fetch_otp
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

def get_admin_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(KeyboardButton('/getotp'), KeyboardButton('/mysub'))
    markup.row(KeyboardButton('/listusers'), KeyboardButton('/listaccounts'), KeyboardButton('/listadmins'))
    markup.row(KeyboardButton('/adduser'), KeyboardButton('/addaccount'), KeyboardButton('/addadmin'))
    return markup

def get_user_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(KeyboardButton('/getotp'), KeyboardButton('/mysub'), KeyboardButton('/myid'))
    return markup

bot = telebot.TeleBot(TELEGRAM_TOKEN)
init_db()

SUPPORTED_SERVICES = ["netflix", "disney", "crunchyroll", "primevideo"]


def is_super_admin(chat_id):
    return chat_id == ADMIN_CHAT_ID


def is_admin(chat_id):
    return chat_id == ADMIN_CHAT_ID or is_admin_in_db(chat_id)


def handle_otp_fetch(message, chat_id, service):
    account = get_user_account_by_service(chat_id, service)

    if not account:
        return bot.reply_to(
            message,
            f"You do not have access to {service.title()} or your subscription has expired."
        )

    email_addr, app_password, imap_server, service, label = account

    bot.send_message(
        ADMIN_CHAT_ID,
        f"OTP requested by:\nName: {message.from_user.first_name}\n"
        f"Username: @{message.from_user.username}\nChat ID: `{chat_id}`\nService: {service}",
        parse_mode="Markdown"
    )

    bot.reply_to(message, f"Fetching your {service.title()} OTP, please wait...")

    for _ in range(6):
        otp = fetch_otp(email_addr, app_password, imap_server, service)
        if otp:
            return bot.reply_to(
                message,
                f"Your {service.title()} OTP:\n\n`{otp}`\n\nThis code expires soon.",
                parse_mode="Markdown"
            )
        time.sleep(5)

    bot.reply_to(
        message,
        f"No OTP found. Trigger the {service.title()} login first, then try again."
    )


@bot.message_handler(commands=['start'])
def start(message):
    chat_id = message.chat.id
    markup = get_admin_keyboard() if is_admin(chat_id) else get_user_keyboard()
    
    bot.reply_to(
        message,
        f"Welcome.\n\nYour Chat ID is: `{chat_id}`\n\n"
        "Send this ID to the admin to get access.\n"
        "Once authorized, use /getotp to request your code.",
        parse_mode="Markdown",
        reply_markup=markup
    )


@bot.message_handler(commands=['myid'])
def my_id(message):
    chat_id = message.chat.id
    markup = get_admin_keyboard() if is_admin(chat_id) else get_user_keyboard()
    bot.reply_to(
        message, 
        f"Your Chat ID: `{chat_id}`", 
        parse_mode="Markdown",
        reply_markup=markup
    )


@bot.message_handler(commands=['addadmin'])
def add_admin_cmd(message):
    if not is_super_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized. Only the super admin can add admins.")
    try:
        parts    = message.text.split(maxsplit=3)
        chat_id  = int(parts[1])
        username = parts[2]
        name     = parts[3]

        if chat_id == ADMIN_CHAT_ID:
            return bot.reply_to(message, "That user is already the super admin.")

        add_admin(chat_id, username, name, added_by=message.chat.id)
        bot.reply_to(
            message,
            f"Admin added.\nName: {name}\nChat ID: `{chat_id}`",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/addadmin <chat_id> <username> <name>`\n\nExample: `/addadmin 123456789 jack Jack`", parse_mode="Markdown")
        print(f"Error adding admin: {e}")


@bot.message_handler(commands=['removeadmin'])
def remove_admin_cmd(message):
    if not is_super_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized. Only the super admin can remove admins.")
    try:
        chat_id = int(message.text.split()[1])

        if chat_id == ADMIN_CHAT_ID:
            return bot.reply_to(message, "You cannot remove the super admin.")

        remove_admin(chat_id)
        bot.reply_to(message, f"Admin `{chat_id}` removed.", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/removeadmin <chat_id>`", parse_mode="Markdown")
        print(f"Error removing admin: {e}")


@bot.message_handler(commands=['listadmins'])
def list_admins_cmd(message):
    if not is_super_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    admins = list_admins()
    text = f"*Admins:*\n\nID: `{ADMIN_CHAT_ID}` | Super Admin\n"
    for a in admins:
        text += f"ID: `{a[0]}` | @{a[1]} | {a[2]} | Added by: `{a[3]}` | On: {a[4]}\n"
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['addaccount'])
def add_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        parts      = message.text.split(maxsplit=4)
        label      = parts[1]
        email_addr = parts[2]
        password   = parts[3]
        service    = parts[4].lower()

        if service not in SUPPORTED_SERVICES:
            return bot.reply_to(
                message,
                f"Unsupported service. Choose from: {', '.join(SUPPORTED_SERVICES)}"
            )

        acc_id = add_account(label, email_addr, password, service)
        bot.reply_to(
            message,
            f"Account added.\nID: `{acc_id}` | Label: {label} | Service: {service}",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(
            message,
            f"❌ *Usage:* `/addaccount <label> <email> <app_password> <service>`\n\n"
            f"Services: `{', '.join(SUPPORTED_SERVICES)}`",
            parse_mode="Markdown"
        )
        print(f"Error adding account: {e}")


@bot.message_handler(commands=['listaccounts'])
def list_accounts_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    accounts = list_accounts()
    if not accounts:
        return bot.reply_to(message, "No accounts found.")
    text = "*Accounts:*\n\n"
    for a in accounts:
        text += f"ID: `{a[0]}` | {a[1]} | {a[2]} | {a[3]}\n"
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['deleteaccount'])
def delete_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        account_id = int(message.text.split()[1])
        delete_account(account_id)
        bot.reply_to(message, f"Account `{account_id}` deleted.", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/deleteaccount <account_id>`", parse_mode="Markdown")
        print(f"Error deleting account: {e}")


@bot.message_handler(commands=['adduser'])
def add_user_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        parts    = message.text.split(maxsplit=3)
        chat_id  = int(parts[1])
        username = parts[2]
        name     = parts[3]
        add_user(chat_id, username, name)
        bot.reply_to(
            message,
            f"User {name} registered.\nUse /assignaccount to give them service access."
        )
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/adduser <chat_id> <username> <name>`", parse_mode="Markdown")
        print(f"Error adding user: {e}")


@bot.message_handler(commands=['assignaccount'])
def assign_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        parts      = message.text.split()
        chat_id    = int(parts[1])
        account_id = int(parts[2])
        expiry     = parts[3]
        assign_account(chat_id, account_id, expiry)
        bot.reply_to(
            message,
            f"Account ID `{account_id}` assigned to user `{chat_id}`.\nExpires: {expiry}",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/assignaccount <chat_id> <account_id> <expiry YYYY-MM-DD>`", parse_mode="Markdown")
        print(f"Error assigning account: {e}")


@bot.message_handler(commands=['revokeaccount'])
def revoke_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        parts      = message.text.split()
        chat_id    = int(parts[1])
        account_id = int(parts[2])
        revoke_account(chat_id, account_id)
        bot.reply_to(
            message,
            f"Account `{account_id}` revoked from user `{chat_id}`.",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/revokeaccount <chat_id> <account_id>`", parse_mode="Markdown")
        print(f"Error revoking account: {e}")


@bot.message_handler(commands=['removeuser'])
def remove_user_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        chat_id = int(message.text.split()[1])
        remove_user(chat_id)
        bot.reply_to(
            message,
            f"User `{chat_id}` and all their access removed.",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/removeuser <chat_id>`", parse_mode="Markdown")
        print(f"Error removing user: {e}")


@bot.message_handler(commands=['listusers'])
def list_users_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    users = list_users()
    if not users:
        return bot.reply_to(message, "No users found.")
    text = "*Authorized Users:*\n\n"
    for u in users:
        text += f"👤 `{u[2]}` (@{u[1]}) | ID: `{u[0]}`\n"
        text += f"└ 🎫 `{u[5].upper()}` ({u[4]}) | ⌛ `{u[3]}`\n\n"
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['switchaccount'])
def switch_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    try:
        parts          = message.text.split()
        chat_id        = int(parts[1])
        old_account_id = int(parts[2])
        new_account_id = int(parts[3])
        switch_user_account(chat_id, old_account_id, new_account_id)
        bot.reply_to(
            message,
            f"User `{chat_id}` switched from account `{old_account_id}` to `{new_account_id}`.",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, "❌ *Usage:* `/switchaccount <chat_id> <old_account_id> <new_account_id>`", parse_mode="Markdown")
        print(f"Error switching account: {e}")


@bot.message_handler(commands=['mysub'])
def my_sub(message):
    chat_id = message.chat.id
    subs = get_user_subscription_details(chat_id)
    if not subs:
        return bot.reply_to(message, "You have no active subscriptions.")

    text = "*Your Active Subscriptions:*\n\n"
    for s_name, label, expiry in subs:
        text += f"✅ *{s_name.upper()}*\n└ Label: `{label}` | Expires: `{expiry}`\n\n"
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['getotp'])
def get_otp(message):
    parts   = message.text.split()
    chat_id = message.chat.id

    if len(parts) >= 2:
        service = parts[1].lower()
        if service not in SUPPORTED_SERVICES:
            return bot.reply_to(
                message,
                f"Unknown service. Supported: {', '.join(SUPPORTED_SERVICES)}"
            )
        return handle_otp_fetch(message, chat_id, service)

    services = get_user_services(chat_id)

    if not services:
        return bot.reply_to(
            message,
            "You are not authorized or your subscription has expired. Contact the admin."
        )

    if len(services) == 1:
        return handle_otp_fetch(message, chat_id, services[0][1])

    markup = InlineKeyboardMarkup()
    for s in services:
        # s = (acc_id, service_name, label)
        btn_text = f"{s[1].title()} ({s[2]})"
        callback_data = f"otp_{s[1]}"
        markup.add(InlineKeyboardButton(text=btn_text, callback_data=callback_data))

    bot.reply_to(
        message,
        "Select the service you want to get an OTP for:",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith('otp_'))
def callback_otp(call):
    service = call.data.split('_')[1]
    bot.answer_callback_query(call.id, f"Fetching {service.title()} OTP...")
    handle_otp_fetch(call.message, call.message.chat.id, service)


if __name__ == "__main__":
    print("Bot is running...")
    bot.infinity_polling()
