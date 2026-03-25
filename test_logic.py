import unittest
from unittest.mock import MagicMock, patch
import datetime
import os
import sqlite3

# Import the functions to test
# We might need to adjust paths if running from a different directory
from database import init_db, add_account, add_user, assign_account, get_user_subscription_details, DB
from email_reader import fetch_otp

class TestBotLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use a separate test database
        cls.test_db = "test_users.db"
        # Monkeypatch the DB constant in database module
        import database
        database.DB = cls.test_db
        if os.path.exists(cls.test_db):
            os.remove(cls.test_db)
        init_db()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.test_db):
            os.remove(cls.test_db)

    def test_database_subscriptions(self):
        chat_id = 12345
        add_user(chat_id, "testuser", "Test User")
        acc_id = add_account("Test Netflix", "test@gmail.com", "pass", "netflix")
        
        # Assign with future expiry
        future_date = (datetime.date.today() + datetime.timedelta(days=30)).strftime("%Y-%m-%d")
        assign_account(chat_id, acc_id, future_date)
        
        subs = get_user_subscription_details(chat_id)
        self.assertEqual(len(subs), 1)
        self.assertEqual(subs[0][0], "netflix")
        self.assertEqual(subs[0][1], "Test Netflix")
        self.assertEqual(subs[0][2], future_date)

    @patch('imaplib.IMAP4_SSL')
    def test_email_fetching_logic(self, mock_imap):
        # Mock IMAP session
        instance = mock_imap.return_value
        instance.login.return_value = ("OK", [b"Logged in"])
        instance.select.return_value = ("OK", [b"123"])
        
        # Mock search result (one email ID)
        instance.search.return_value = ("OK", [b"1"])
        
        # Mock fetch result (RFC822 email)
        msg_body = b"Subject: OTP\nDate: " + datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z").encode() + b"\n\nYour code is 123456"
        instance.fetch.return_value = ("OK", [(None, msg_body)])
        
        otp = fetch_otp("test@gmail.com", "pass", "imap.gmail.com", "netflix")
        self.assertEqual(otp, "123456")

if __name__ == "__main__":
    unittest.main()
