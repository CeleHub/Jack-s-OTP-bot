Here are all the complete files:

---

### `config.py`
```python
import os

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "your_bot_token")
ADMIN_CHAT_ID  = int(os.environ.get("ADMIN_CHAT_ID", 123456789))
```

---

### `database.py`
```python
import sqlite3

DB = "users.db"

def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT,
            email TEXT,
            app_password TEXT,
            imap_server TEXT DEFAULT 'imap.gmail.com',
            service TEXT DEFAULT 'netflix'
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS authorized_users (
            chat_id INTEGER PRIMARY KEY,
            username TEXT,
            name TEXT,
            added_on TEXT DEFAULT (DATE('now'))
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS user_accounts (
            chat_id INTEGER,
            account_id INTEGER,
            expiry_date TEXT,
            PRIMARY KEY (chat_id, account_id),
            FOREIGN KEY (chat_id) REFERENCES authorized_users(chat_id),
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            chat_id INTEGER PRIMARY KEY,
            username TEXT,
            name TEXT,
            added_by INTEGER,
            added_on TEXT DEFAULT (DATE('now'))
        )
    ''')
    conn.commit()
    conn.close()


def add_account(label, email, app_password, service, imap_server="imap.gmail.com"):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute(
        "INSERT INTO accounts (label, email, app_password, imap_server, service) VALUES (?, ?, ?, ?, ?)",
        (label, email, app_password, imap_server, service.lower())
    )
    conn.commit()
    account_id = c.lastrowid
    conn.close()
    return account_id


def list_accounts():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT id, label, email, service FROM accounts")
    rows = c.fetchall()
    conn.close()
    return rows


def delete_account(account_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("DELETE FROM user_accounts WHERE account_id = ?", (account_id,))
    c.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    conn.commit()
    conn.close()


def add_user(chat_id, username, name):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        INSERT OR REPLACE INTO authorized_users (chat_id, username, name)
        VALUES (?, ?, ?)
    ''', (chat_id, username, name))
    conn.commit()
    conn.close()


def assign_account(chat_id, account_id, expiry_date):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        INSERT OR REPLACE INTO user_accounts (chat_id, account_id, expiry_date)
        VALUES (?, ?, ?)
    ''', (chat_id, account_id, expiry_date))
    conn.commit()
    conn.close()


def revoke_account(chat_id, account_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute(
        "DELETE FROM user_accounts WHERE chat_id = ? AND account_id = ?",
        (chat_id, account_id)
    )
    conn.commit()
    conn.close()


def remove_user(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("DELETE FROM user_accounts WHERE chat_id = ?", (chat_id,))
    c.execute("DELETE FROM authorized_users WHERE chat_id = ?", (chat_id,))
    conn.commit()
    conn.close()


def get_user_services(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        SELECT a.id, a.service, a.label
        FROM user_accounts ua
        JOIN accounts a ON ua.account_id = a.id
        WHERE ua.chat_id = ? AND ua.expiry_date >= DATE('now')
    ''', (chat_id,))
    rows = c.fetchall()
    conn.close()
    return rows


def get_user_account_by_service(chat_id, service):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        SELECT a.email, a.app_password, a.imap_server, a.service, a.label
        FROM user_accounts ua
        JOIN accounts a ON ua.account_id = a.id
        WHERE ua.chat_id = ?
        AND LOWER(a.service) = LOWER(?)
        AND ua.expiry_date >= DATE('now')
    ''', (chat_id, service))
    result = c.fetchone()
    conn.close()
    return result


def list_users():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        SELECT u.chat_id, u.username, u.name, ua.expiry_date, a.label, a.service
        FROM authorized_users u
        JOIN user_accounts ua ON u.chat_id = ua.chat_id
        JOIN accounts a ON ua.account_id = a.id
        ORDER BY u.name, a.service
    ''')
    rows = c.fetchall()
    conn.close()
    return rows


def switch_user_account(chat_id, old_account_id, new_account_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        UPDATE user_accounts SET account_id = ?
        WHERE chat_id = ? AND account_id = ?
    ''', (new_account_id, chat_id, old_account_id))
    conn.commit()
    conn.close()


def add_admin(chat_id, username, name, added_by):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        INSERT OR REPLACE INTO admins (chat_id, username, name, added_by)
        VALUES (?, ?, ?, ?)
    ''', (chat_id, username, name, added_by))
    conn.commit()
    conn.close()


def remove_admin(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("DELETE FROM admins WHERE chat_id = ?", (chat_id,))
    conn.commit()
    conn.close()


def list_admins():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT chat_id, username, name, added_by, added_on FROM admins")
    rows = c.fetchall()
    conn.close()
    return rows


def is_admin_in_db(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT 1 FROM admins WHERE chat_id = ?", (chat_id,))
    result = c.fetchone()
    conn.close()
    return result is not None
```

---

### `email_reader.py`
```python
import imaplib
import email
import re

SERVICE_SENDERS = {
    "netflix":     "netflix.com",
    "disney":      "disneyplus.com",
    "crunchyroll": "crunchyroll.com",
    "primevideo":  "amazon.com",
}

OTP_PATTERNS = {
    "netflix":     r'\b\d{4,6}\b',
    "disney":      r'\b\d{6}\b',
    "crunchyroll": r'\b\d{6}\b',
    "primevideo":  r'\b\d{6}\b',
}


def fetch_otp(email_addr, app_password, imap_server, service="netflix"):
    service       = service.lower()
    sender_domain = SERVICE_SENDERS.get(service, "netflix.com")
    otp_pattern   = OTP_PATTERNS.get(service, r'\b\d{4,6}\b')

    try:
        mail = imaplib.IMAP4_SSL(imap_server)
        mail.login(email_addr, app_password)
        mail.select("inbox")

        _, data = mail.search(None, f'(UNSEEN FROM "{sender_domain}")')
        ids = data[0].split()

        if not ids:
            mail.logout()
            return None

        for num in reversed(ids):
            _, msg_data = mail.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            otp = re.search(otp_pattern, body)
            if otp:
                mail.store(num, '+FLAGS', '\\Seen')
                mail.logout()
                return otp.group()

        mail.logout()
        return None

    except Exception as e:
        print(f"Email error: {e}")
        return None
```

---

### `bot.py`
```python
import time
import telebot
from config import TELEGRAM_TOKEN, ADMIN_CHAT_ID
from database import (
    init_db,
    add_account, list_accounts, delete_account,
    add_user, assign_account, revoke_account, remove_user,
    get_user_services, get_user_account_by_service,
    list_users, switch_user_account,
    add_admin, remove_admin, list_admins, is_admin_in_db
)
from email_reader import fetch_otp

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
    bot.reply_to(
        message,
        f"Welcome.\n\nYour Chat ID is: `{message.chat.id}`\n\n"
        "Send this ID to the admin to get access.\n"
        "Once authorized, use /getotp to request your code.",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=['myid'])
def my_id(message):
    bot.reply_to(message, f"Your Chat ID: `{message.chat.id}`", parse_mode="Markdown")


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
    except:
        bot.reply_to(message, "Usage: /addadmin <chat_id> <username> <name>")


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
    except:
        bot.reply_to(message, "Usage: /removeadmin <chat_id>")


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
    except:
        bot.reply_to(
            message,
            f"Usage: /addaccount <label> <email> <app_password> <service>\n"
            f"Services: {', '.join(SUPPORTED_SERVICES)}"
        )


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
    except:
        bot.reply_to(message, "Usage: /deleteaccount <account_id>")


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
    except:
        bot.reply_to(message, "Usage: /adduser <chat_id> <username> <name>")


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
    except:
        bot.reply_to(message, "Usage: /assignaccount <chat_id> <account_id> <expiry YYYY-MM-DD>")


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
    except:
        bot.reply_to(message, "Usage: /revokeaccount <chat_id> <account_id>")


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
    except:
        bot.reply_to(message, "Usage: /removeuser <chat_id>")


@bot.message_handler(commands=['listusers'])
def list_users_cmd(message):
    if not is_admin(message.chat.id):
        return bot.reply_to(message, "Not authorized.")
    users = list_users()
    if not users:
        return bot.reply_to(message, "No users found.")
    text = "*Authorized Users:*\n\n"
    for u in users:
        text += f"ID: `{u[0]}` | @{u[1]} | {u[2]} | Expires: {u[3]} | Plan: {u[4]} | Service: {u[5]}\n"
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
    except:
        bot.reply_to(message, "Usage: /switchaccount <chat_id> <old_account_id> <new_account_id>")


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

    service_lines = "\n".join([f"  /getotp {s[1]}" for s in services])
    bot.reply_to(
        message,
        f"You have access to multiple services. Specify one:\n\n{service_lines}",
        parse_mode="Markdown"
    )


if __name__ == "__main__":
    print("Bot is running...")
    bot.infinity_polling()
```

---

### `requirements.txt`
```
pyTelegramBotAPI
requests
```

---

### `.gitignore`
```
config.py
users.db
venv/
__pycache__/
*.pyc
.env
```

---

### Full Command Reference

| Command | Who | Usage |
|---|---|---|
| `/start` | Anyone | Get Chat ID |
| `/myid` | Anyone | Get Chat ID |
| `/addadmin` | Super admin | `/addadmin <chat_id> <username> <name>` |
| `/removeadmin` | Super admin | `/removeadmin <chat_id>` |
| `/listadmins` | Super admin | List all admins |
| `/addaccount` | Admin | `/addaccount <label> <email> <password> <service>` |
| `/listaccounts` | Admin | List all accounts |
| `/deleteaccount` | Admin | `/deleteaccount <account_id>` |
| `/adduser` | Admin | `/adduser <chat_id> <username> <name>` |
| `/assignaccount` | Admin | `/assignaccount <chat_id> <account_id> <expiry>` |
| `/revokeaccount` | Admin | `/revokeaccount <chat_id> <account_id>` |
| `/removeuser` | Admin | `/removeuser <chat_id>` |
| `/listusers` | Admin | List all users |
| `/switchaccount` | Admin | `/switchaccount <chat_id> <old_id> <new_id>` |
| `/getotp` | Customer | `/getotp` or `/getotp <service>` |