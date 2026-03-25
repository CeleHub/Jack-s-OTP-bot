import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "your_bot_token")
ADMIN_CHAT_ID  = int(os.environ.get("ADMIN_CHAT_ID", 123456789))
DATABASE_URL   = os.environ.get("DATABASE_URL")
WEBHOOK_URL    = os.environ.get("WEBHOOK_URL") # Example: https://your-bot.onrender.com
PORT           = int(os.environ.get("PORT", 8080))
