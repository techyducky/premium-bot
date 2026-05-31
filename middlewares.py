from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
import aiosqlite
from config import SUPER_ADMIN_ID, DB_PATH

class AdminCheckMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user_id = event.from_user.id if hasattr(event, 'from_user') else None
        is_admin = False
        if user_id == SUPER_ADMIN_ID:
            is_admin = True
        else:
            async with aiosqlite.connect(DB_PATH) as db:
                cur = await db.execute("SELECT 1 FROM admins WHERE user_id=?", (user_id,))
                is_admin = await cur.fetchone() is not None
        data["is_admin"] = is_admin
        return await handler(event, data)
