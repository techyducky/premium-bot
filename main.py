import asyncio, datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BufferedInputFile
import aiosqlite

from config import *
from database import init_db, get_setting, set_setting
from utils import *
from keyboards import *
from middlewares import AdminCheckMiddleware

bot = Bot(BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
dp.message.middleware(AdminCheckMiddleware())
dp.callback_query.middleware(AdminCheckMiddleware())

class AddChannel(StatesGroup):
    name = State(); forward = State(); shortname = State(); upi_name = State(); description = State(); pricing = State()

async def is_banned(uid):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT 1 FROM bans WHERE user_id=?", (uid,))
        return await cur.fetchone() is not None

@dp.message(Command("start"))
async def start_cmd(m: types.Message, is_admin: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users(user_id,username,first_name,created_at) VALUES(?,?,?,?)",
                         (m.from_user.id, m.from_user.username, m.from_user.first_name, datetime.datetime.utcnow().isoformat()))
        await db.commit()
    if await is_banned(m.from_user.id):
        return await m.answer("You are blacklisted from using this bot.")
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id, channel_id, title FROM channels")
        chans = await cur.fetchall()
    if is_admin:
        await m.answer("Admin Dashboard", reply_markup=admin_dashboard(chans))
    else:
        if not chans: await m.answer("No channels yet.")
        else: await m.answer("Choose channel:", reply_markup=user_channels_kb(chans))

@dp.callback_query(F.data=="add_channel")
async def add_start(cq: types.CallbackQuery, state: FSMContext, is_admin: bool):
    if not is_admin: return await cq.answer("No", True)
    await state.set_state(AddChannel.name)
    await cq.message.edit_text("Send channel display name:", reply_markup=cancel_kb())

@dp.callback_query(F.data=="cancel")
async def cancel(cq: types.CallbackQuery, state: FSMContext):
    await state.clear(); await cq.message.edit_text("Cancelled.")

@dp.message(AddChannel.name)
async def ac1(m: types.Message, state: FSMContext):
    await state.update_data(name=m.text); await state.set_state(AddChannel.forward)
    await m.answer("Forward any message from target channel:")

@dp.message(AddChannel.forward)
async def ac2(m: types.Message, state: FSMContext):
    if not m.forward_from_chat or m.forward_from_chat.type!="channel":
        return await m.answer("Forward from channel.")
    cid = m.forward_from_chat.id
    try:
        mem = await bot.get_chat_member(cid, bot.id)
        if mem.status not in ("administrator","creator"): return await m.answer("Make bot admin first.")
    except: return await m.answer("Cannot access.")
    await state.update_data(channel_id=cid, title=m.forward_from_chat.title)
    await state.set_state(AddChannel.shortname); await m.answer("Shortname for orders (e.g. vip1):")

@dp.message(AddChannel.shortname)
async def ac3(m: types.Message, state: FSMContext):
    await state.update_data(shortname=m.text.lower()); await state.set_state(AddChannel.upi_name)
    await m.answer("UPI display name for this channel:")

@dp.message(AddChannel.upi_name)
async def ac4(m: types.Message, state: FSMContext):
    await state.update_data(upi_name=m.text); await state.set_state(AddChannel.description)
    await m.answer("Send description text or photo with caption:")

@dp.message(AddChannel.description)
async def ac5(m: types.Message, state: FSMContext):
    desc = m.caption if m.photo else m.text
    photo = m.photo[-1].file_id if m.photo else None
    await state.update_data(description=desc, photo=photo); await state.set_state(AddChannel.pricing)
    await m.answer("Pricing: 100:1mo,299:3mo")

@dp.message(AddChannel.pricing)
async def ac6(m: types.Message, state: FSMContext):
    data = await state.get_data()
    plans=[]
    for part in m.text.split(","):
        price,dur = part.strip().split(":"); parse_duration(dur); plans.append((int(price), dur))
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("INSERT INTO channels(channel_id,title,shortname,upi_name,description,description_photo,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
                               (data['channel_id'], data['title'], data['shortname'], data['upi_name'], data['description'], data['photo'], m.from_user.id, datetime.datetime.utcnow().isoformat()))
        cid = cur.lastrowid
        for p,d in plans: await db.execute("INSERT INTO plans(channel_id,price,duration_str) VALUES(?,?,?)",(cid,p,d))
        await db.commit()
    await state.clear(); await m.answer("Channel saved.")

@dp.callback_query(F.data.startswith("uch:"))
async def uch(cq: types.CallbackQuery):
    cid = int(cq.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT title,description,description_photo FROM channels WHERE id=?", (cid,)); ch = await cur.fetchone()
        cur = await db.execute("SELECT id,price,duration_str FROM plans WHERE channel_id=?", (cid,)); plans = await cur.fetchall()
    txt = f"**{ch[0]}**\n\n{ch[1] or ''}"
    await cq.message.edit_text(txt, parse_mode="Markdown", reply_markup=plans_kb(plans, cid))

@dp.callback_query(F.data.startswith("plan:"))
async def plan_sel(cq: types.CallbackQuery):
    _, cid, pid = cq.data.split(":"); cid=int(cid); pid=int(pid); uid=cq.from_user.id
    if await is_banned(uid): return await cq.answer("Banned",True)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT c.title,c.shortname,c.upi_name,p.price,p.duration_str FROM channels c JOIN plans p ON p.id=? WHERE c.id=?", (pid,cid)); title,short,upi_name,price,dur = await cur.fetchone()
    order = generate_order_id(uid,dur,short); bio,_ = make_upi_qr(UPI_ID, upi_name, price, order)
    exp = datetime.datetime.utcnow() + datetime.timedelta(seconds=QR_EXPIRY_SECONDS)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO payments(user_id,channel_id,plan_id,amount,order_id,status,created_at,qr_expires_at) VALUES(?,?,?,?,?,?,?,?)",
                         (uid,cid,pid,price,order,"pending",datetime.datetime.utcnow().isoformat(),exp.isoformat())); await db.commit()
    cap = f"**{title}**\n₹{price} for {dur}\nOrder: `{order}`\nExpires 2 min\n\n⚠ Fake payment = ban"
    msg = await cq.message.answer_photo(BufferedInputFile(bio.read(), filename="qr.png"), caption=cap, parse_mode="Markdown", reply_markup=qr_kb())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE payments SET qr_message_id=?,qr_chat_id=? WHERE order_id=?", (msg.message_id,msg.chat.id,order)); await db.commit()

@dp.callback_query(F.data=="send_ss")
async def ss_cb(cq: types.CallbackQuery): await cq.message.answer("Send screenshot now:")

@dp.message(F.photo)
async def photo_h(m: types.Message):
    uid=m.from_user.id
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id,channel_id,plan_id,amount,order_id FROM payments WHERE user_id=? AND status='pending' ORDER BY id DESC LIMIT 1", (uid,)); pay = await cur.fetchone()
        if not pay: return
        pid,ch,pl,amt,ord = pay
        await db.execute("UPDATE payments SET status='pending_verification',screenshot_file_id=? WHERE id=?", (m.photo[-1].file_id,pid)); await db.commit()
        cur = await db.execute("SELECT title FROM channels WHERE id=?", (ch,)); title=(await cur.fetchone())[0]
    cap = f"🟢 New Payment\nUser: {m.from_user.full_name} (@{m.from_user.username})\nID: {uid}\nChannel: {title}\nAmount: ₹{amt}\nOrder: {ord}"
    await bot.send_photo(ADMIN_GROUP_ID, m.photo[-1].file_id, caption=cap, reply_markup=payment_ticket_kb(pid))
    await m.answer("Waiting for approval..."); 
    try: await bot.delete_message(m.chat.id, m.message_id)
    except: pass

@dp.callback_query(F.data.startswith("ap:"))
async def ap(cq: types.CallbackQuery, is_admin: bool):
    if not is_admin: return
    pid=int(cq.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute("SELECT user_id,channel_id,plan_id FROM payments WHERE id=?", (pid,)); uid,ch,pl = await cur.fetchone()
        cur=await db.execute("SELECT channel_id,duration_str FROM plans JOIN channels ON channels.id=plans.channel_id WHERE plans.id=?", (pl,)); tg_ch,dur = await cur.fetchone()
        link = await bot.create_chat_invite_link(tg_ch, member_limit=1)
        exp = compute_expiry(datetime.datetime.utcnow(), dur)
        await db.execute("INSERT OR REPLACE INTO subscriptions(user_id,channel_id,plan_id,expires_at,status,created_at) VALUES(?,?,?,?,?,?)",
                         (uid,ch,pl,exp.isoformat(),"active",datetime.datetime.utcnow().isoformat()))
        await db.execute("UPDATE payments SET status='approved' WHERE id=?", (pid,)); await db.commit()
    await bot.send_message(uid, f"✅ Approved! Join: {link.invite_link}")
    await cq.message.edit_caption(cq.message.caption + "\n\n✅ Approved")

@dp.callback_query(F.data.startswith("rj:"))
async def rj(cq: types.CallbackQuery, is_admin: bool):
    if not is_admin: return
    pid=int(cq.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute("SELECT user_id FROM payments WHERE id=?", (pid,)); uid=(await cur.fetchone())[0]
        await db.execute("UPDATE payments SET status='rejected' WHERE id=?", (pid,)); await db.commit()
    await bot.send_message(uid, "Payment declined. Try again with valid details.")
    await cq.message.edit_caption(cq.message.caption + "\n\n❌ Rejected")

@dp.callback_query(F.data.startswith("bn:"))
async def bn(cq: types.CallbackQuery, is_admin: bool):
    if not is_admin: return
    pid=int(cq.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute("SELECT user_id FROM payments WHERE id=?", (pid,)); uid=(await cur.fetchone())[0]
        await db.execute("INSERT OR REPLACE INTO bans(user_id,reason,banned_by,banned_at) VALUES(?,?,?,?)",(uid,"Fake",cq.from_user.id,datetime.datetime.utcnow().isoformat())); await db.commit()
    await bot.send_message(uid, "You are blacklisted from using this bot.")
    await cq.message.edit_caption(cq.message.caption + "\n\n🚫 Banned")

@dp.message(Command("admin"))
async def add_admin(m: types.Message, is_admin: bool):
    if not is_admin: return
    uid=int(m.text.split()[1]); async with aiosqlite.connect(DB_PATH) as db: await db.execute("INSERT OR REPLACE INTO admins VALUES(?,?,?)",(uid,m.from_user.id,datetime.datetime.utcnow().isoformat())); await db.commit()
    await m.answer("Admin added")

@dp.message(Command("unadmin"))
async def rem_admin(m: types.Message):
    if m.from_user.id!=SUPER_ADMIN_ID: return
    uid=int(m.text.split()[1]); async with aiosqlite.connect(DB_PATH) as db: await db.execute("DELETE FROM admins WHERE user_id=?", (uid,)); await db.commit(); await m.answer("Removed")

@dp.message(Command("unban"))
async def unbn(m: types.Message, is_admin: bool):
    if not is_admin: return
    uid=int(m.text.split()[1]); async with aiosqlite.connect(DB_PATH) as db: await db.execute("DELETE FROM bans WHERE user_id=?", (uid,)); await db.commit(); await m.answer("Unbanned")

@dp.message(Command("setreminder"))
async def setr(m: types.Message, is_admin: bool):
    if not is_admin: return
    arg=m.text.split(maxsplit=1)[1] if len(m.text.split())>1 else ""
    if arg=="off": await set_setting("reminders","0"); await m.answer("Off")
    elif arg=="on": await set_setting("reminders","1"); await m.answer("On")
    else: await set_setting("reminder_schedule", arg); await set_setting("reminders","1"); await m.answer(f"Set {arg}")

async def background():
    while True:
        now=datetime.datetime.utcnow()
        async with aiosqlite.connect(DB_PATH) as db:
            cur=await db.execute("SELECT id,qr_message_id,qr_chat_id FROM payments WHERE status='pending' AND qr_expires_at<?", (now.isoformat(),)); rows=await cur.fetchall()
            for pid,mid,chat in rows:
                try: await bot.delete_message(chat,mid); await bot.send_message(chat,"⏱ QR Expired. Send screenshot if paid.", reply_markup=qr_kb())
                except: pass
                await db.execute("UPDATE payments SET status='expired' WHERE id=?", (pid,))
            # expirations
            cur=await db.execute("SELECT s.user_id,c.channel_id,s.expires_at FROM subscriptions s JOIN channels c ON c.id=s.channel_id WHERE s.status='active'"); subs=await cur.fetchall()
            for uid,tgch,exp in subs:
                if now > datetime.datetime.fromisoformat(exp)+datetime.timedelta(minutes=GRACE_PERIOD_MINUTES):
                    try: await bot.ban_chat_member(tgch,uid); await bot.unban_chat_member(tgch,uid); await db.execute("UPDATE subscriptions SET status='expired' WHERE user_id=? AND channel_id=(SELECT id FROM channels WHERE channel_id=?)", (uid,tgch)); await bot.send_message(uid,"Subscription expired. Renew to regain.")
                    except Exception as e: await bot.send_message(ADMIN_GROUP_ID, f"⚠️ Kick Failed\nUser {uid}\nChannel {tgch}\n{e}")
            await db.commit()
        await asyncio.sleep(30)

async def main():
    await init_db(); asyncio.create_task(background()); await dp.start_polling(bot)

if __name__=="__main__":
    asyncio.run(main())
