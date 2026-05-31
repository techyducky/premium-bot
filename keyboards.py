from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def admin_dashboard(channels):
    kb = [[InlineKeyboardButton(text=c[2], callback_data=f"ch:{c[0]}")] for c in channels]
    kb.append([InlineKeyboardButton(text="➕ Add Channel", callback_data="add_channel")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def cancel_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Cancel", callback_data="cancel")]])

def plans_kb(plans, cid):
    kb = [[InlineKeyboardButton(text=f"₹{p[1]} - {p[2]}", callback_data=f"plan:{cid}:{p[0]}")] for p in plans]
    kb.append([InlineKeyboardButton(text="⬅ Back", callback_data="back_user")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def user_channels_kb(channels):
    kb = [[InlineKeyboardButton(text=c[2], callback_data=f"uch:{c[0]}")] for c in channels]
    return InlineKeyboardMarkup(inline_keyboard=kb)

def qr_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Send Screenshot", callback_data="send_ss")],
        [InlineKeyboardButton(text="⬅ Back", callback_data="back_user")]
    ])

def payment_ticket_kb(pid):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Approve", callback_data=f"ap:{pid}"),
         InlineKeyboardButton(text="❌ Reject", callback_data=f"rj:{pid}"),
         InlineKeyboardButton(text="🚫 Ban", callback_data=f"bn:{pid}")]
    ])
