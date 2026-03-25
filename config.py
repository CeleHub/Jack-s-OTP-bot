import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "your_bot_token")
ADMIN_CHAT_ID  = int(os.environ.get("ADMIN_CHAT_ID", 123456789))
