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
    c.execute('''
        CREATE TABLE IF NOT EXISTS user_settings (
            chat_id INTEGER PRIMARY KEY,
            language TEXT DEFAULT 'en'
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


def update_account(account_id, label, email, app_password, service, imap_server="imap.gmail.com"):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        UPDATE accounts
        SET label = ?, email = ?, app_password = ?, service = ?, imap_server = ?
        WHERE id = ?
    ''', (label, email, app_password, service.lower(), imap_server, account_id))
    conn.commit()
    conn.close()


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
        LEFT JOIN user_accounts ua ON u.chat_id = ua.chat_id
        LEFT JOIN accounts a ON ua.account_id = a.id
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


def get_user_subscription_details(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''
        SELECT a.service, a.label, ua.expiry_date
        FROM user_accounts ua
        JOIN accounts a ON ua.account_id = a.id
        WHERE ua.chat_id = ? AND ua.expiry_date >= DATE('now')
    ''', (chat_id,))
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

def set_user_language(chat_id, language):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO user_settings (chat_id, language) VALUES (?, ?)", (chat_id, language))
    conn.commit()
    conn.close()

def get_user_language(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT language FROM user_settings WHERE chat_id = ?", (chat_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 'en'
