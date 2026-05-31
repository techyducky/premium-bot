import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
SUPER_ADMIN_ID = int(os.getenv("SUPER_ADMIN_ID", "0"))
ADMIN_GROUP_ID = int(os.getenv("ADMIN_GROUP_ID", "0"))
UPI_ID = os.getenv("UPI_ID", "")
QR_EXPIRY_SECONDS = int(os.getenv("QR_EXPIRY_SECONDS", "120"))
GRACE_PERIOD_MINUTES = int(os.getenv("GRACE_PERIOD_MINUTES", "60"))
TIMEZONE = os.getenv("TIMEZONE", "Asia/Kolkata")
DB_PATH = "bot.db"
