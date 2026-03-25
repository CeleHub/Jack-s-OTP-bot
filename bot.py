import telebot
import logging
import sys
from config import TELEGRAM_TOKEN, ADMIN_CHAT_ID, WEBHOOK_URL, PORT
from database import (
    init_db,
    add_account, list_accounts, delete_account,
    add_user, assign_account, revoke_account, remove_user,
    get_user_services, get_user_account_by_service,
    list_users, switch_user_account,
    add_admin, remove_admin, list_admins, is_admin_in_db,
    get_user_subscription_details, update_account,
    get_user_language, set_user_language
)
from email_reader import fetch_otp
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from translations import STRINGS
from config import TELEGRAM_TOKEN, ADMIN_CHAT_ID, WEBHOOK_URL, PORT
from flask import Flask, request

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

def get_text(user_id, key, **kwargs):
    lang = get_user_language(user_id)
    res = STRINGS.get(lang, STRINGS['en']).get(key, STRINGS['en'][key])
    if kwargs:
        return res.format(**kwargs)
    return res

def get_super_admin_keyboard(chat_id):
    lang = get_user_language(chat_id)
    s = STRINGS[lang]
    markup = InlineKeyboardMarkup()
    # Customer Section
    markup.add(InlineKeyboardButton(s['btn_start'], callback_data="/start"), 
               InlineKeyboardButton(s['btn_getotp'], callback_data="/getotp"), 
               InlineKeyboardButton(s['btn_mysub'], callback_data="/mysub"))
    markup.add(InlineKeyboardButton(s['btn_myid'], callback_data="/myid"), 
               InlineKeyboardButton(s['btn_help'], callback_data="/help"), 
               InlineKeyboardButton(s['btn_language'], callback_data="/language"))
    # Admin Section
    markup.add(InlineKeyboardButton(s['btn_listusers'], callback_data="/listusers"), 
               InlineKeyboardButton(s['btn_listaccounts'], callback_data="/listaccounts"), 
               InlineKeyboardButton(s['btn_listadmins'], callback_data="/listadmins"))
    markup.add(InlineKeyboardButton(s['btn_adduser'], callback_data="/adduser"), 
               InlineKeyboardButton(s['btn_addaccount'], callback_data="/addaccount"), 
               InlineKeyboardButton(s['btn_editaccount'], callback_data="/editaccount"))
    markup.add(InlineKeyboardButton(s['btn_assignaccount'], callback_data="/assignaccount"), 
               InlineKeyboardButton(s['btn_revokeaccount'], callback_data="/revokeaccount"), 
               InlineKeyboardButton(s['btn_switchaccount'], callback_data="/switchaccount"))
    markup.add(InlineKeyboardButton(s['btn_deleteaccount'], callback_data="/deleteaccount"), 
               InlineKeyboardButton(s['btn_removeuser'], callback_data="/removeuser"))
    # Super Admin Section
    markup.add(InlineKeyboardButton(s['btn_addadmin'], callback_data="/addadmin"), 
               InlineKeyboardButton(s['btn_removeadmin'], callback_data="/removeadmin"))
    return markup

def get_admin_keyboard(chat_id):
    lang = get_user_language(chat_id)
    s = STRINGS[lang]
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton(s['btn_start'], callback_data="/start"), 
               InlineKeyboardButton(s['btn_getotp'], callback_data="/getotp"), 
               InlineKeyboardButton(s['btn_mysub'], callback_data="/mysub"))
    markup.add(InlineKeyboardButton(s['btn_myid'], callback_data="/myid"), 
               InlineKeyboardButton(s['btn_help'], callback_data="/help"), 
               InlineKeyboardButton(s['btn_language'], callback_data="/language"))
    markup.add(InlineKeyboardButton(s['btn_listusers'], callback_data="/listusers"), 
               InlineKeyboardButton(s['btn_listaccounts'], callback_data="/listaccounts"), 
               InlineKeyboardButton(s['btn_listadmins'], callback_data="/listadmins"))
    markup.add(InlineKeyboardButton(s['btn_adduser'], callback_data="/adduser"), 
               InlineKeyboardButton(s['btn_addaccount'], callback_data="/addaccount"), 
               InlineKeyboardButton(s['btn_editaccount'], callback_data="/editaccount"))
    markup.add(InlineKeyboardButton(s['btn_assignaccount'], callback_data="/assignaccount"), 
               InlineKeyboardButton(s['btn_revokeaccount'], callback_data="/revokeaccount"), 
               InlineKeyboardButton(s['btn_switchaccount'], callback_data="/switchaccount"))
    markup.add(InlineKeyboardButton(s['btn_deleteaccount'], callback_data="/deleteaccount"), 
               InlineKeyboardButton(s['btn_removeuser'], callback_data="/removeuser"))
    return markup

def get_user_keyboard(chat_id):
    lang = get_user_language(chat_id)
    s = STRINGS[lang]
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton(s['btn_start'], callback_data="/start"), 
               InlineKeyboardButton(s['btn_getotp'], callback_data="/getotp"), 
               InlineKeyboardButton(s['btn_mysub'], callback_data="/mysub"))
    markup.add(InlineKeyboardButton(s['btn_myid'], callback_data="/myid"), 
               InlineKeyboardButton(s['btn_help'], callback_data="/help"), 
               InlineKeyboardButton(s['btn_language'], callback_data="/language"))
    return markup

def get_permanent_keyboard(chat_id):
    lang = get_user_language(chat_id)
    s = STRINGS[lang]
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(KeyboardButton(s['btn_start']), KeyboardButton(s['btn_help']), KeyboardButton(s['btn_language']))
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
            get_text(chat_id, 'usage_getotp', service=service.title(), supported=', '.join(SUPPORTED_SERVICES))
        )

    email_addr, app_password, imap_server, service, label = account

    bot.send_message(
        ADMIN_CHAT_ID,
        get_text(ADMIN_CHAT_ID, 'otp_requested_by', name=message.from_user.first_name, username=message.from_user.username, chat_id=chat_id, service=service),
        parse_mode="Markdown"
    )

    bot.reply_to(message, get_text(chat_id, 'fetching_otp', service=service.title()))

    for _ in range(6):
        otp = fetch_otp(email_addr, app_password, imap_server, service)
        if otp:
            return bot.reply_to(
                message,
                get_text(chat_id, 'otp_found', service=service.title(), otp=otp),
                parse_mode="Markdown"
            )
        time.sleep(5)

    bot.reply_to(
        message,
        get_text(chat_id, 'no_otp_found', service=service.title())
    )


@bot.message_handler(commands=['start', 'language'])
def start(message):
    chat_id = message.chat.id
    markup = InlineKeyboardMarkup()
    markup.add(
        InlineKeyboardButton("English 🇺🇸", callback_data="setlang_en"),
        InlineKeyboardButton("Español 🇪🇸", callback_data="setlang_es")
    )
    bot.reply_to(message, STRINGS['en']['select_language'], reply_markup=markup)

def show_main_menu(message):
    chat_id = message.chat.id
    if is_super_admin(chat_id):
        markup = get_super_admin_keyboard(chat_id)
    elif is_admin(chat_id):
        markup = get_admin_keyboard(chat_id)
    else:
        markup = get_user_keyboard(chat_id)
    
    # We also provide a simplified permanent keyboard
    perm_markup = get_permanent_keyboard(chat_id)
    
    bot.reply_to(
        message,
        get_text(chat_id, 'welcome', chat_id=chat_id),
        parse_mode="Markdown",
        reply_markup=markup
    )
    bot.send_message(chat_id, "---", reply_markup=perm_markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('setlang_'))
def set_language_callback(call):
    lang = call.data.split('_')[1]
    set_user_language(call.message.chat.id, lang)
    bot.answer_callback_query(call.id, STRINGS[lang]['lang_selected'])
    bot.edit_message_text(
        STRINGS[lang]['lang_selected'],
        call.message.chat.id,
        call.message.message_id
    )
    show_main_menu(call.message)


@bot.message_handler(commands=['myid'])
def my_id(message):
    chat_id = message.chat.id
    if is_super_admin(chat_id):
        markup = get_super_admin_keyboard(chat_id)
    elif is_admin(chat_id):
        markup = get_admin_keyboard(chat_id)
    else:
        markup = get_user_keyboard(chat_id)
    bot.reply_to(
        message, 
        get_text(chat_id, 'my_id_display', chat_id=chat_id), 
        parse_mode="Markdown",
        reply_markup=markup
    )
@bot.message_handler(commands=['help'])
def help_cmd(message):
    chat_id = message.chat.id
    is_adm = is_admin(chat_id)
    
    text = get_text(chat_id, 'help_title')
    text += get_text(chat_id, 'user_cmds')
    text += get_text(chat_id, 'cmd_start')
    text += get_text(chat_id, 'cmd_getotp')
    text += get_text(chat_id, 'cmd_mysub')
    text += get_text(chat_id, 'cmd_myid')
    text += get_text(chat_id, 'cmd_help')
    text += get_text(chat_id, 'cmd_language')
    
    if is_adm:
        text += get_text(chat_id, 'admin_cmds')
        text += get_text(chat_id, 'cmd_listusers')
        text += get_text(chat_id, 'cmd_listaccounts')
        text += get_text(chat_id, 'cmd_listadmins')
        text += get_text(chat_id, 'cmd_adduser')
        text += get_text(chat_id, 'cmd_removeuser')
        text += get_text(chat_id, 'cmd_addaccount')
        text += get_text(chat_id, 'cmd_editaccount')
        text += get_text(chat_id, 'cmd_deleteaccount')
        text += get_text(chat_id, 'cmd_assignaccount')
        text += get_text(chat_id, 'cmd_revokeaccount')
        text += get_text(chat_id, 'cmd_switchaccount')
        
        if is_super_admin(chat_id):
            text += get_text(chat_id, 'super_admin_cmds')
            text += get_text(chat_id, 'cmd_addadmin')
            text += get_text(chat_id, 'cmd_removeadmin')
            
    bot.reply_to(message, text, parse_mode="Markdown")

@bot.message_handler(commands=['addadmin'])
def add_admin_cmd(message):
    if not is_super_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'super_admin_only'))
    try:
        parts    = message.text.split(maxsplit=3)
        chat_id  = int(parts[1].strip('<>'))
        username = parts[2]
        name     = parts[3]

        if chat_id == ADMIN_CHAT_ID:
            return bot.reply_to(message, get_text(message.chat.id, 'already_super_admin'))

        add_admin(chat_id, username, name, added_by=message.chat.id)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'admin_added', name=name, chat_id=chat_id),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_addadmin'), parse_mode="Markdown")
        print(f"Error adding admin: {e}")


@bot.message_handler(commands=['removeadmin'])
def remove_admin_cmd(message):
    if not is_super_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'super_admin_only'))
    try:
        chat_id = int(message.text.split()[1].strip('<>'))

        if chat_id == ADMIN_CHAT_ID:
            return bot.reply_to(message, get_text(message.chat.id, 'cannot_remove_super_admin'))

        remove_admin(chat_id)
        bot.reply_to(message, get_text(message.chat.id, 'admin_removed', chat_id=chat_id), parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_removeadmin'), parse_mode="Markdown")
        print(f"Error removing admin: {e}")


@bot.message_handler(commands=['listadmins'])
def list_admins_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    admins = list_admins()
    text = f"*Admins:*\n\nID: `{ADMIN_CHAT_ID}` | Super Admin\n"
    for a in admins:
        text += f"ID: `{a[0]}` | @{a[1]} | {a[2]} | Added by: `{a[3]}` | On: {a[4]}\n"
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['addaccount'])
def add_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        parts      = message.text.split(maxsplit=4)
        label      = parts[1]
        email_addr = parts[2]
        password   = parts[3]
        service    = parts[4].lower()

        if service not in SUPPORTED_SERVICES:
            return bot.reply_to(
                message,
                get_text(message.chat.id, 'usage_getotp', service=service.title(), supported=', '.join(SUPPORTED_SERVICES))
            )

        acc_id = add_account(label, email_addr, password, service)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'account_item', id=acc_id, label=label, email=email_addr, service=service),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_addaccount'), parse_mode="Markdown")
        print(f"Error adding account: {e}")


@bot.message_handler(commands=['editaccount'])
def edit_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        parts      = message.text.split(maxsplit=5)
        account_id = int(parts[1].strip('<>'))
        label      = parts[2]
        email_addr = parts[3]
        password   = parts[4]
        service    = parts[5].lower()

        if service not in SUPPORTED_SERVICES:
            return bot.reply_to(
                message,
                get_text(message.chat.id, 'usage_getotp', service=service.title(), supported=', '.join(SUPPORTED_SERVICES))
            )

        update_account(account_id, label, email_addr, password, service)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'account_updated', id=account_id, label=label, service=service),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_editaccount'), parse_mode="Markdown")
        print(f"Error editing account: {e}")


@bot.message_handler(commands=['listaccounts'])
def list_accounts_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    accounts = list_accounts()
    if not accounts:
        return bot.reply_to(message, get_text(message.chat.id, 'no_accounts_found'))
    text = get_text(message.chat.id, 'accounts_title')
    for a in accounts:
        text += get_text(message.chat.id, 'account_item', id=a[0], label=a[1], email=a[2], service=a[3])
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['deleteaccount'])
def delete_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        account_id = int(message.text.split()[1].strip('<>'))
        delete_account(account_id)
        bot.reply_to(message, get_text(message.chat.id, 'account_deleted', id=account_id), parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_deleteaccount'), parse_mode="Markdown")
        print(f"Error deleting account: {e}")


@bot.message_handler(commands=['adduser'])
def add_user_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        parts    = message.text.split(maxsplit=3)
        chat_id  = int(parts[1].strip('<>'))
        username = parts[2]
        name     = parts[3]
        add_user(chat_id, username, name)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'user_registered', name=name)
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_adduser'), parse_mode="Markdown")
        print(f"Error adding user: {e}")


@bot.message_handler(commands=['assignaccount'])
def assign_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        parts      = message.text.split()
        chat_id    = int(parts[1].strip('<>'))
        account_id = int(parts[2].strip('<>'))
        expiry     = parts[3]
        assign_account(chat_id, account_id, expiry)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'account_assigned', acc_id=account_id, chat_id=chat_id, expiry=expiry),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_assignaccount'), parse_mode="Markdown")
        print(f"Error assigning account: {e}")


@bot.message_handler(commands=['revokeaccount'])
def revoke_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        parts      = message.text.split()
        chat_id    = int(parts[1].strip('<>'))
        account_id = int(parts[2].strip('<>'))
        revoke_account(chat_id, account_id)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'account_revoked', acc_id=account_id, chat_id=chat_id),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_revokeaccount'), parse_mode="Markdown")
        print(f"Error revoking account: {e}")


@bot.message_handler(commands=['removeuser'])
def remove_user_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        chat_id = int(message.text.split()[1].strip('<>'))
        remove_user(chat_id)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'user_removed', chat_id=chat_id),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_removeuser'), parse_mode="Markdown")
        print(f"Error removing user: {e}")


@bot.message_handler(commands=['listusers'])
def list_users_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    users = list_users()
    if not users:
        return bot.reply_to(message, get_text(message.chat.id, 'no_users_found'))
    text = get_text(message.chat.id, 'authorized_users_title')
    for u in users:
        text += get_text(message.chat.id, 'user_item', chat_id=u[0], username=u[1], name=u[2], expiry=u[3], label=u[4], service=u[5].upper())
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['switchaccount'])
def switch_account_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, get_text(message.chat.id, 'not_authorized'))
    try:
        parts          = message.text.split()
        chat_id        = int(parts[1].strip('<>'))
        old_account_id = int(parts[2].strip('<>'))
        new_account_id = int(parts[3].strip('<>'))
        switch_user_account(chat_id, old_account_id, new_account_id)
        bot.reply_to(
            message,
            get_text(message.chat.id, 'account_switched', chat_id=chat_id, old_id=old_account_id, new_id=new_account_id),
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, get_text(message.chat.id, 'usage_switchaccount'), parse_mode="Markdown")
        print(f"Error switching account: {e}")


@bot.message_handler(commands=['mysub'])
def my_sub(message):
    chat_id = message.chat.id
    subs = get_user_subscription_details(chat_id)
    if not subs:
        return bot.reply_to(message, get_text(chat_id, 'no_subs'))

    text = get_text(chat_id, 'your_subs')
    for s_name, label, expiry in subs:
        text += get_text(chat_id, 'sub_item', service=s_name.upper(), label=label, expiry=expiry)
    bot.reply_to(message, text, parse_mode="Markdown")


@bot.message_handler(commands=['getotp'])
def get_otp(message):
    parts   = message.text.split()
    chat_id = message.chat.id

    if len(parts) >= 2:
        service = parts[1].lower()
        if service not in SUPPORTED_SERVICES:
            return bot.reply_to(message, get_text(chat_id, 'usage_getotp', service=service.title(), supported=', '.join(SUPPORTED_SERVICES)), parse_mode="Markdown")
        return handle_otp_fetch(message, chat_id, service)

    services = get_user_services(chat_id)

    if not services:
        return bot.reply_to(
            message,
            get_text(chat_id, 'not_authorized_user')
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
        get_text(chat_id, 'select_service'),
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith('otp_'))
def callback_otp(call):
    service = call.data.split('_')[1]
    bot.answer_callback_query(call.id, get_text(call.message.chat.id, 'fetching_otp', service=service.title()))
    handle_otp_fetch(call.message, call.message.chat.id, service)


@bot.message_handler(func=lambda message: True)
def handle_text_buttons(message):
    chat_id = message.chat.id
    lang = get_user_language(chat_id)
    text = message.text
    
    # We check both English and Spanish translations to be safe,
    # but primarily we check the user's current language.
    # This maps button text to functions.
    
    for l in ['en', 'es']:
        s = STRINGS[l]
        if text == s['btn_start'] or text == s['btn_language']:
            return start(message)
        elif text == s['btn_getotp']:
            return get_otp(message)
        elif text == s['btn_mysub']:
            return my_sub(message)
        elif text == s['btn_myid']:
            return my_id(message)
        elif text == s['btn_help']:
            return help_cmd(message)
        
        # Admin buttons
        if is_admin(chat_id):
            if text == s['btn_listusers']:
                return list_users_cmd(message)
            elif text == s['btn_listaccounts']:
                return list_accounts_cmd(message)
            elif text == s['btn_listadmins']:
                return list_admins_cmd(message)
            
            # Action buttons that expect arguments (show usage)
            cmd_map = {
                s['btn_adduser']: add_user_cmd,
                s['btn_addaccount']: add_account_cmd,
                s['btn_editaccount']: edit_account_cmd,
                s['btn_assignaccount']: assign_account_cmd,
                s['btn_revokeaccount']: revoke_account_cmd,
                s['btn_switchaccount']: switch_account_cmd,
                s['btn_deleteaccount']: delete_account_cmd,
                s['btn_removeuser']: remove_user_cmd,
                s['btn_addadmin']: add_admin_cmd,
                s['btn_removeadmin']: remove_admin_cmd
            }
            if text in cmd_map:
                return cmd_map[text](message)


@bot.callback_query_handler(func=lambda call: call.data.startswith('/'))
def callback_command_router(call):
    cmd = call.data
    chat_id = call.message.chat.id
    
    # Simulate a message with the command text
    msg = call.message
    msg.text = cmd
    
    # Simple logic mapping
    if cmd == '/start' or cmd == '/language': return start(msg)
    elif cmd == '/getotp': return get_otp(msg)
    elif cmd == '/mysub': return my_sub(msg)
    elif cmd == '/myid': return my_id(msg)
    elif cmd == '/help': return help_cmd(msg)
    elif cmd == '/listusers': return list_users_cmd(msg)
    elif cmd == '/listaccounts': return list_accounts_cmd(msg)
    elif cmd == '/listadmins': return list_admins_cmd(msg)
    elif cmd == '/adduser': return add_user_cmd(msg)
    elif cmd == '/addaccount': return add_account_cmd(msg)
    elif cmd == '/editaccount': return edit_account_cmd(msg)
    elif cmd == '/assignaccount': return assign_account_cmd(msg)
    elif cmd == '/revokeaccount': return revoke_account_cmd(msg)
    elif cmd == '/switchaccount': return switch_account_cmd(msg)
    elif cmd == '/deleteaccount': return delete_account_cmd(msg)
    elif cmd == '/removeuser': return remove_user_cmd(msg)
    elif cmd == '/addadmin': return add_admin_cmd(msg)
    elif cmd == '/removeadmin': return remove_admin_cmd(msg)
    
    bot.answer_callback_query(call.id)


# Empty route for health check
@app.route('/', methods=['GET'])
def index():
    logger.info("Health check ping received.")
    return "Bot is running...", 200

# Webhook route
@app.route('/' + TELEGRAM_TOKEN, methods=['POST'])
def get_message():
    if request.headers.get('content-type') == 'application/json':
        json_string = request.get_data().decode('utf-8')
        update = telebot.types.Update.de_json(json_string)
        logger.info(f"Received update: {update.update_id} from {update.message.from_user.username if update.message else 'unknown'}")
        bot.process_new_updates([update])
        return '!', 200
    else:
        logger.warning(f"Unauthorized access attempt to webhook from {request.remote_addr}")
        return 'Forbidden', 403


if __name__ == "__main__":
    logger.info(f"Starting bot on port {PORT}...")
    
    # Remove old webhook and set new one
    bot.remove_webhook()
    
    if WEBHOOK_URL:
        # Ensure URL ends with a slash before appending token
        base_url = WEBHOOK_URL.rstrip('/')
        full_webhook_url = f"{base_url}/{TELEGRAM_TOKEN}"
        
        logger.info(f"Setting webhook to: {base_url}/<TOKEN>")
        try:
            bot.set_webhook(url=full_webhook_url)
            webhook_info = bot.get_webhook_info()
            logger.info(f"Webhook set! Telegram is using: {webhook_info.url}")
            if webhook_info.has_custom_certificate:
                 logger.info("Using custom certificate.")
            if webhook_info.pending_update_count > 0:
                 logger.info(f"Pending updates: {webhook_info.pending_update_count}")
        except Exception as e:
            logger.error(f"Failed to set webhook: {e}")
    else:
        logger.warning("WEBHOOK_URL not set. Running without webhook.")
    
    # Start Flask server
    app.run(host="0.0.0.0", port=PORT)
