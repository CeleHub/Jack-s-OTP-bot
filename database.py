import psycopg2
from psycopg2 import pool
import dj_database_url
from config import DATABASE_URL
import time

# Lazy initialization of the connection pool
_connection_pool = None

def get_connection_pool():
    global _connection_pool
    if _connection_pool is None:
        try:
            # Parse connection string with dj_database_url for robustness
            db_config = dj_database_url.config(default=DATABASE_URL, conn_max_age=600)
            _connection_pool = psycopg2.pool.SimpleConnectionPool(1, 10, **db_config)
            print("Database connection pool initialized.")
        except Exception as e:
            print(f"Error creating connection pool: {e}")
            # We don't raise here; let it fail inside get_connection if needed
    return _connection_pool

def get_connection():
    """Helper to get a connection with retry logic."""
    retries = 5
    while retries > 0:
        try:
            pool = get_connection_pool()
            if pool:
                return pool.getconn()
            else:
                # If pool failed, try direct connection as fallback
                db_config = dj_database_url.config(default=DATABASE_URL)
                return psycopg2.connect(**db_config)
        except Exception as e:
            print(f"Database connection error: {e}. Retrying... ({6-retries}/5)")
            time.sleep(3) # Wait a bit longer for Neon to wake up
            retries -= 1
    raise Exception("Could not connect to the database after multiple retries. Please check if your DATABASE_URL is correct.")

def release_connection(conn):
    pool = get_connection_pool()
    if pool and conn:
        pool.putconn(conn)
    elif conn:
        conn.close()

def init_db():
    conn = get_connection()
    c = conn.cursor()
    # accounts table
    c.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            id SERIAL PRIMARY KEY,
            label TEXT,
            email TEXT,
            app_password TEXT,
            imap_server TEXT DEFAULT 'imap.gmail.com',
            service TEXT DEFAULT 'netflix'
        )
    ''')
    # authorized_users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS authorized_users (
            chat_id BIGINT PRIMARY KEY,
            username TEXT,
            name TEXT,
            added_on DATE DEFAULT CURRENT_DATE
        )
    ''')
    # user_accounts table
    c.execute('''
        CREATE TABLE IF NOT EXISTS user_accounts (
            chat_id BIGINT,
            account_id INTEGER,
            expiry_date DATE,
            PRIMARY KEY (chat_id, account_id),
            FOREIGN KEY (chat_id) REFERENCES authorized_users(chat_id),
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        )
    ''')
    # admins table
    c.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            chat_id BIGINT PRIMARY KEY,
            username TEXT,
            name TEXT,
            added_by BIGINT,
            added_on DATE DEFAULT CURRENT_DATE
        )
    ''')
    # user_settings table
    c.execute('''
        CREATE TABLE IF NOT EXISTS user_settings (
            chat_id BIGINT PRIMARY KEY,
            language TEXT DEFAULT 'en'
        )
    ''')
    conn.commit()
    release_connection(conn)


def add_account(label, email, app_password, service, imap_server="imap.gmail.com"):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO accounts (label, email, app_password, imap_server, service) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (label, email, app_password, imap_server, service.lower())
    )
    account_id = c.fetchone()[0]
    conn.commit()
    release_connection(conn)
    return account_id


def list_accounts():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, label, email, service FROM accounts")
    rows = c.fetchall()
    release_connection(conn)
    return rows


def update_account(account_id, label, email, app_password, service, imap_server="imap.gmail.com"):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        UPDATE accounts
        SET label = %s, email = %s, app_password = %s, service = %s, imap_server = %s
        WHERE id = %s
    ''', (label, email, app_password, service.lower(), imap_server, account_id))
    conn.commit()
    release_connection(conn)


def delete_account(account_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM user_accounts WHERE account_id = %s", (account_id,))
    c.execute("DELETE FROM accounts WHERE id = %s", (account_id,))
    conn.commit()
    release_connection(conn)


def add_user(chat_id, username, name):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO authorized_users (chat_id, username, name)
        VALUES (%s, %s, %s)
        ON CONFLICT (chat_id) DO UPDATE SET username = EXCLUDED.username, name = EXCLUDED.name
    ''', (chat_id, username, name))
    conn.commit()
    release_connection(conn)


def assign_account(chat_id, account_id, expiry_date):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO user_accounts (chat_id, account_id, expiry_date)
        VALUES (%s, %s, %s)
        ON CONFLICT (chat_id, account_id) DO UPDATE SET expiry_date = EXCLUDED.expiry_date
    ''', (chat_id, account_id, expiry_date))
    conn.commit()
    release_connection(conn)


def revoke_account(chat_id, account_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "DELETE FROM user_accounts WHERE chat_id = %s AND account_id = %s",
        (chat_id, account_id)
    )
    conn.commit()
    release_connection(conn)


def remove_user(chat_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM user_accounts WHERE chat_id = %s", (chat_id,))
    c.execute("DELETE FROM authorized_users WHERE chat_id = %s", (chat_id,))
    conn.commit()
    release_connection(conn)


def get_user_services(chat_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT a.id, a.service, a.label
        FROM user_accounts ua
        JOIN accounts a ON ua.account_id = a.id
        WHERE ua.chat_id = %s AND ua.expiry_date >= CURRENT_DATE
    ''', (chat_id,))
    rows = c.fetchall()
    release_connection(conn)
    return rows


def get_user_account_by_service(chat_id, service):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT a.email, a.app_password, a.imap_server, a.service, a.label
        FROM user_accounts ua
        JOIN accounts a ON ua.account_id = a.id
        WHERE ua.chat_id = %s
        AND LOWER(a.service) = LOWER(%s)
        AND ua.expiry_date >= CURRENT_DATE
    ''', (chat_id, service))
    result = c.fetchone()
    release_connection(conn)
    return result


def list_users():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT u.chat_id, u.username, u.name, ua.expiry_date, a.label, a.service, u.added_on
        FROM authorized_users u
        LEFT JOIN user_accounts ua ON u.chat_id = ua.chat_id
        LEFT JOIN accounts a ON ua.account_id = a.id
        ORDER BY u.name, a.service
    ''')
    rows = c.fetchall()
    release_connection(conn)
    return rows


def switch_user_account(chat_id, old_account_id, new_account_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        UPDATE user_accounts SET account_id = %s
        WHERE chat_id = %s AND account_id = %s
    ''', (new_account_id, chat_id, old_account_id))
    conn.commit()
    release_connection(conn)


def add_admin(chat_id, username, name, added_by):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO admins (chat_id, username, name, added_by)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (chat_id) DO UPDATE SET username = EXCLUDED.username, name = EXCLUDED.name, added_by = EXCLUDED.added_by
    ''', (chat_id, username, name, added_by))
    conn.commit()
    release_connection(conn)


def remove_admin(chat_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM admins WHERE chat_id = %s", (chat_id,))
    conn.commit()
    release_connection(conn)


def list_admins():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT chat_id, username, name, added_by, added_on FROM admins")
    rows = c.fetchall()
    release_connection(conn)
    return rows


def get_user_subscription_details(chat_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT a.service, a.label, ua.expiry_date
        FROM user_accounts ua
        JOIN accounts a ON ua.account_id = a.id
        WHERE ua.chat_id = %s AND ua.expiry_date >= CURRENT_DATE
    ''', (chat_id,))
    rows = c.fetchall()
    release_connection(conn)
    return rows


def is_admin_in_db(chat_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT 1 FROM admins WHERE chat_id = %s", (chat_id,))
    result = c.fetchone()
    release_connection(conn)
    return result is not None

def set_user_language(chat_id, language):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO user_settings (chat_id, language) 
        VALUES (%s, %s)
        ON CONFLICT (chat_id) DO UPDATE SET language = EXCLUDED.language
    ''', (chat_id, language))
    conn.commit()
    release_connection(conn)

def get_user_language(chat_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT language FROM user_settings WHERE chat_id = %s", (chat_id,))
    row = c.fetchone()
    release_connection(conn)
    return row[0] if row else 'en'
