"""
╔═══════════════════════════════════════════════════════════════╗
║                                                               ║
║          💎  COTEX AI SIGNAL BOT  —  PREMIUM EDITION         ║
║                                                               ║
║   Framework : python-telegram-bot v20+                        ║
║   Database  : SQLite                                          ║
║   Language  : Bengali (বাংলা) + English                       ║
║                                                               ║
║   Install   : pip install python-telegram-bot==20.7 aiohttp   ║
║                                                               ║
╚═══════════════════════════════════════════════════════════════╝
"""

import asyncio
import sqlite3
import random
import string
import logging
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)

# ══════════════════════════════════════════════════════════════
#  ⚙️  CONFIGURATION  —  এখানে আপনার তথ্য দিন
# ══════════════════════════════════════════════════════════════
BOT_TOKEN   = "8648135940:AAFwSHZqspvhzFFaQvfUeXW8oMKDp_zRHgI"
ADMIN_ID    = 7596820363
CHANNEL_URL = "https://t.me/shuvo_bhai11"
DB_PATH     = "cotex_bot.db"

BUY_STICKER_ID  = "CAACAgUAAxkBAAERHWdp7ElAA91NrLuFC5Pr1oxaCTDYwQAC4RQAAvMLsFeIswnxQHEf3DsE"
SELL_STICKER_ID = "CAACAgUAAxkBAAERHWlp7ElCEEctaOrp_-Y9R_NI_FZsWAAC3RUAAjwisVchwfrznJdcHTsE"
# ══════════════════════════════════════════════════════════════

logging.basicConfig(
    format="%(asctime)s  ┃  %(levelname)-8s  ┃  %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation States
WAIT_PASSWORD, WAIT_SCREENSHOT = range(2)
ADMIN_ADD_PASSWORD, ADMIN_DELETE_PASSWORD = range(2, 4)


# ══════════════════════════════════════════════════════════════
#  🗄️  DATABASE LAYER
# ══════════════════════════════════════════════════════════════

def db_connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def db_init():
    with db_connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS passwords (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                password   TEXT    UNIQUE NOT NULL,
                user_id    INTEGER DEFAULT NULL,
                username   TEXT    DEFAULT NULL,
                used_at    TEXT    DEFAULT NULL,
                is_active  INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS users (
                user_id    INTEGER PRIMARY KEY,
                username   TEXT,
                first_name TEXT,
                joined_at  TEXT
            );
        """)

def pw_create(password: str) -> bool:
    try:
        with db_connect() as conn:
            conn.execute("INSERT INTO passwords (password) VALUES (?)", (password,))
            conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def pw_validate(password: str, user_id: int, username: str | None) -> str:
    with db_connect() as conn:
        row = conn.execute(
            "SELECT * FROM passwords WHERE password=? AND is_active=1", (password,)
        ).fetchone()
        if not row:
            return "invalid"
        if row["user_id"] is None:
            conn.execute(
                "UPDATE passwords SET user_id=?, username=?, used_at=? WHERE password=?",
                (user_id, username, datetime.now().isoformat(), password)
            )
            conn.commit()
            return "ok"
        return "already" if row["user_id"] == user_id else "taken"

def pw_check_user(user_id: int) -> bool:
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM passwords WHERE user_id=? AND is_active=1", (user_id,)
        ).fetchone()
    return row is not None

def pw_list_all():
    with db_connect() as conn:
        return conn.execute("SELECT * FROM passwords ORDER BY id DESC").fetchall()

def pw_delete(password: str) -> bool:
    with db_connect() as conn:
        cur = conn.execute("DELETE FROM passwords WHERE password=?", (password,))
        conn.commit()
    return cur.rowcount > 0

def pw_generate(length: int = 8) -> str:
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=length))

def user_save(user_id, username, first_name):
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO users (user_id, username, first_name, joined_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name",
            (user_id, username, first_name, datetime.now().isoformat())
        )
        conn.commit()

def user_count() -> int:
    with db_connect() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM users").fetchone()
    return row["cnt"] if row else 0

def pw_count_free() -> int:
    with db_connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM passwords WHERE user_id IS NULL AND is_active=1"
        ).fetchone()
    return row["cnt"] if row else 0


# ══════════════════════════════════════════════════════════════
#  🎨  UI TEXT TEMPLATES  (সকল বার্তা সুন্দর করা হয়েছে)
# ══════════════════════════════════════════════════════════════

def txt_welcome(name: str) -> str:
    return (
        "╔══════════════════════════════╗\n"
        "║   💎  COTEX AI  SIGNAL BOT   ║\n"
        "║        — PREMIUM —           ║\n"
        "╚══════════════════════════════╝\n\n"
        f"স্বাগতম, <b>{name}</b>! 👋\n\n"
        "🤖 <b>আমি কী করতে পারি?</b>\n"
        "┣ 📸 আপনার ট্রেডিং চার্টের স্ক্রিনশট বিশ্লেষণ\n"
        "┣ 🎯 AI-চালিত BUY / SELL সিগন্যাল প্রদান\n"
        "┗ ⚡ ১ মিনিটের এক্সপায়ারি সিগন্যাল\n\n"
        "🔐 <i>এটি একটি পাসওয়ার্ড সুরক্ষিত প্রিমিয়াম সার্ভিস।</i>\n\n"
        "নিচের বাটন থেকে শুরু করুন ↓"
    )

def txt_ask_password() -> str:
    return (
        "🔑 <b>পাসওয়ার্ড যাচাই</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "প্রিমিয়াম অ্যাক্সেসের জন্য আপনার\n"
        "<b>পাসওয়ার্ডটি</b> এখানে পাঠান।\n\n"
        "💬 <i>পাসওয়ার্ড না থাকলে আমাদের চ্যানেলে যোগ দিন।</i>"
    )

def txt_password_ok() -> str:
    return (
        "✅ <b>সফলভাবে যাচাই হয়েছে!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎉 আপনার প্রিমিয়াম অ্যাক্সেস চালু হয়েছে!\n\n"
        "📸 এখন আপনার <b>ট্রেডিং চার্টের স্ক্রিনশট</b> পাঠান।\n"
        "<i>AI আপনার চার্ট বিশ্লেষণ করে সিগন্যাল দেবে।</i>"
    )

def txt_already_verified() -> str:
    return (
        "✅ <b>আপনি ইতিমধ্যে ভেরিফাইড!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "📸 এখন আপনার <b>ট্রেডিং চার্টের স্ক্রিনশট</b> পাঠান।\n"
        "<i>AI আপনার চার্ট বিশ্লেষণ করে সিগন্যাল দেবে।</i>"
    )

def txt_ask_screenshot() -> str:
    return (
        "📸 <b>স্ক্রিনশট পাঠান</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "আপনার ট্রেডিং প্ল্যাটফর্মের\n"
        "<b>চার্টের স্ক্রিনশট</b> এখানে পাঠান।\n\n"
        "💡 <i>ভালো ফলাফলের জন্য পরিষ্কার চার্টের\n"
        "স্ক্রিনশট পাঠানোর চেষ্টা করুন।</i>"
    )

def txt_analyzing() -> str:
    return (
        "⏳ <b>AI বিশ্লেষণ চলছে...</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🔍 চার্টের প্যাটার্ন যাচাই হচ্ছে\n"
        "📊 মার্কেট ট্রেন্ড অ্যানালাইসিস চলছে\n"
        "🎯 সিগন্যাল তৈরি হচ্ছে...\n\n"
        "<i>একটু অপেক্ষা করুন।</i>"
    )

def txt_wrong_password() -> str:
    return (
        "❌ <b>ভুল পাসওয়ার্ড!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "আপনি যে পাসওয়ার্ডটি দিয়েছেন সেটি সঠিক নয়।\n\n"
        "💬 <i>সঠিক পাসওয়ার্ডের জন্য আমাদের চ্যানেলে\n"
        "যোগ দিন অথবা অ্যাডমিনের সাথে যোগাযোগ করুন।</i>"
    )

def txt_taken_password() -> str:
    return (
        "⚠️ <b>পাসওয়ার্ড ইতিমধ্যে ব্যবহৃত!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "এই পাসওয়ার্ডটি অন্য কেউ ব্যবহার করেছে।\n\n"
        "💬 <i>নতুন পাসওয়ার্ডের জন্য অ্যাডমিনের সাথে\n"
        "যোগাযোগ করুন।</i>"
    )

def txt_send_photo() -> str:
    return (
        "⚠️ <b>ছবি পাওয়া যায়নি!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "অনুগ্রহ করে একটি <b>স্ক্রিনশট / ছবি</b> পাঠান।\n"
        "<i>টেক্সট বা ফাইল গ্রহণযোগ্য নয়।</i>"
    )

def txt_help() -> str:
    return (
        "╔══════════════════════════════╗\n"
        "║   📖  ব্যবহারের নির্দেশিকা   ║\n"
        "╚══════════════════════════════╝\n\n"
        "🔰 <b>ধাপ ১ — পাসওয়ার্ড যাচাই</b>\n"
        "┗ 'সিগন্যাল নাও' বাটনে ক্লিক করুন এবং\n"
        "   আপনার প্রিমিয়াম পাসওয়ার্ড পাঠান।\n\n"
        "🔰 <b>ধাপ ২ — স্ক্রিনশট পাঠান</b>\n"
        "┗ আপনার ট্রেডিং প্ল্যাটফর্মের চার্টের\n"
        "   স্ক্রিনশট পাঠান।\n\n"
        "🔰 <b>ধাপ ৩ — সিগন্যাল পান</b>\n"
        "┗ AI আপনার চার্ট বিশ্লেষণ করে\n"
        "   BUY বা SELL সিগন্যাল দেবে।\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚠️ <b>গুরুত্বপূর্ণ</b>\n"
        "ট্রেডিংয়ে সবসময় <b>মানি ম্যানেজমেন্ট</b> মেনে চলুন।\n"
        "ঝুঁকি নিজের বিবেচনায় নিন।\n\n"
        "❓ সাহায্যের জন্য: @shuvo_bhai11"
    )

def txt_admin_panel(name: str) -> str:
    total_users = user_count()
    free_pw     = pw_count_free()
    return (
        "╔══════════════════════════════╗\n"
        "║     🛡️  ADMIN CONTROL PANEL  ║\n"
        "╚══════════════════════════════╝\n\n"
        f"👤 <b>অ্যাডমিন:</b> {name}\n"
        f"🕐 <b>সময়:</b> {datetime.now().strftime('%d %b %Y, %I:%M %p')}\n\n"
        "📊 <b>পরিসংখ্যান</b>\n"
        f"┣ 👥 মোট ব্যবহারকারী : <code>{total_users}</code>\n"
        f"┗ 🆓 খালি পাসওয়ার্ড  : <code>{free_pw}</code>\n\n"
        "নিচের বাটন থেকে অ্যাকশন নিন ↓"
    )

def txt_pw_list(rows) -> str:
    if not rows:
        return (
            "📋 <b>পাসওয়ার্ড লিস্ট</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n\n"
            "⚠️ কোনো পাসওয়ার্ড তৈরি হয়নি।"
        )
    lines = ["📋 <b>পাসওয়ার্ড লিস্ট</b>", "━━━━━━━━━━━━━━━━━━━━━\n"]
    for r in rows:
        if r["user_id"]:
            uname = f"@{r['username']}" if r["username"] else f"ID:{r['user_id']}"
            lines.append(f"🔴 <code>{r['password']}</code>  ➜  {uname}")
        else:
            lines.append(f"🟢 <code>{r['password']}</code>  ➜  খালি")
    lines.append(f"\n<i>মোট: {len(rows)} টি পাসওয়ার্ড</i>")
    return "\n".join(lines)

def txt_ask_new_pw() -> str:
    return (
        "➕ <b>নতুন পাসওয়ার্ড তৈরি</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "নতুন পাসওয়ার্ডটি টাইপ করুন।\n\n"
        "⚡ অটো-জেনারেট করতে <code>/gen</code> পাঠান।"
    )

def txt_pw_created(pw: str) -> str:
    return (
        "✅ <b>পাসওয়ার্ড তৈরি হয়েছে!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🔑 <b>পাসওয়ার্ড:</b> <code>{pw}</code>\n\n"
        "<i>এটি কপি করে ব্যবহারকারীকে দিন।</i>"
    )

def txt_pw_exists() -> str:
    return (
        "❌ <b>ব্যর্থ!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "এই পাসওয়ার্ডটি আগেই আছে।\n"
        "<i>অন্য একটি পাসওয়ার্ড ব্যবহার করুন।</i>"
    )

def txt_ask_del_pw() -> str:
    return (
        "❌ <b>পাসওয়ার্ড মুছুন</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "যে পাসওয়ার্ডটি মুছতে চান সেটি পাঠান।\n\n"
        "⚠️ <i>এই কাজটি পূর্বাবস্থায় ফেরানো যাবে না।</i>"
    )

def txt_pw_deleted() -> str:
    return (
        "✅ <b>সফলভাবে মুছে গেছে!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "পাসওয়ার্ডটি ডেটাবেজ থেকে সরিয়ে দেওয়া হয়েছে।"
    )

def txt_pw_not_found() -> str:
    return (
        "❌ <b>পাওয়া যায়নি!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "এই পাসওয়ার্ডটি ডেটাবেজে নেই।\n"
        "<i>সঠিক পাসওয়ার্ড দিন।</i>"
    )

def txt_not_admin() -> str:
    return (
        "🚫 <b>অ্যাক্সেস নিষিদ্ধ!</b>\n\n"
        "এই কমান্ডটি শুধুমাত্র অ্যাডমিনের জন্য।"
    )


# ══════════════════════════════════════════════════════════════
#  🎛️  KEYBOARDS
# ══════════════════════════════════════════════════════════════

def kb_main():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎯  সিগন্যাল নাও", callback_data="signal")],
        [
            InlineKeyboardButton("📢  চ্যানেল জয়েন করো", url=CHANNEL_URL),
            InlineKeyboardButton("📖  সাহায্য", callback_data="help"),
        ],
    ])

def kb_admin():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("➕  নতুন পাসওয়ার্ড", callback_data="adm_add"),
            InlineKeyboardButton("📋  লিস্ট দেখো", callback_data="adm_list"),
        ],
        [InlineKeyboardButton("🗑️  পাসওয়ার্ড মুছো", callback_data="adm_del")],
    ])

def kb_back_main():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🏠  হোমে ফিরে যাও", callback_data="back_home")]
    ])


# ══════════════════════════════════════════════════════════════
#  🤖  HANDLERS
# ══════════════════════════════════════════════════════════════

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_save(user.id, user.username, user.first_name)
    await update.message.reply_text(
        txt_welcome(user.first_name or user.username or "বন্ধু"),
        parse_mode="HTML",
        reply_markup=kb_main(),
    )

# ── Help ──
async def help_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(txt_help(), parse_mode="HTML", reply_markup=kb_back_main())

# ── Back to Home ──
async def back_home(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    await query.message.reply_text(
        txt_welcome(user.first_name or user.username or "বন্ধু"),
        parse_mode="HTML",
        reply_markup=kb_main(),
    )

# ── Signal: entry ──
async def signal_entry(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if pw_check_user(query.from_user.id):
        await query.message.reply_text(txt_ask_screenshot(), parse_mode="HTML")
        return WAIT_SCREENSHOT
    await query.message.reply_text(txt_ask_password(), parse_mode="HTML", reply_markup=kb_back_main())
    return WAIT_PASSWORD

# ── Signal: password ──
async def receive_password(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    res = pw_validate(
        update.message.text.strip(),
        update.effective_user.id,
        update.effective_user.username,
    )
    if res == "ok":
        await update.message.reply_text(txt_password_ok(), parse_mode="HTML")
        return WAIT_SCREENSHOT
    elif res == "already":
        await update.message.reply_text(txt_already_verified(), parse_mode="HTML")
        return WAIT_SCREENSHOT
    elif res == "taken":
        await update.message.reply_text(txt_taken_password(), parse_mode="HTML", reply_markup=kb_main())
    else:
        await update.message.reply_text(txt_wrong_password(), parse_mode="HTML", reply_markup=kb_main())
    return ConversationHandler.END

# ── Signal: screenshot ──
async def receive_screenshot(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text(txt_send_photo(), parse_mode="HTML")
        return WAIT_SCREENSHOT

    # Analyzing animation
    msg = await update.message.reply_text(txt_analyzing(), parse_mode="HTML")
    await asyncio.sleep(3)
    await msg.delete()

    # Generate signal
    signal = random.choice(["BUY", "SELL"])
    sticker_id = BUY_STICKER_ID if signal == "BUY" else SELL_STICKER_ID

    # শুধু স্টিকার পাঠাও (কোনো টেক্সট নেই)
    await update.message.reply_sticker(sticker=sticker_id)

    # আরেকটা সিগন্যাল নিতে চাইলে বাটন দেখাও
    await update.message.reply_text(
        "🔄 <b>আরেকটি সিগন্যাল নিতে চাইলে নিচের বাটনে ক্লিক করুন।</b>",
        parse_mode="HTML",
        reply_markup=kb_main(),
    )
    return ConversationHandler.END


# ══════════════════════════════════════════════════════════════
#  🛡️  ADMIN HANDLERS
# ══════════════════════════════════════════════════════════════

async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(txt_not_admin(), parse_mode="HTML")
        return
    user = update.effective_user
    await update.message.reply_text(
        txt_admin_panel(user.first_name or "Admin"),
        parse_mode="HTML",
        reply_markup=kb_admin(),
    )

async def admin_button_router(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "adm_list":
        rows = pw_list_all()
        await query.message.reply_text(txt_pw_list(rows), parse_mode="HTML", reply_markup=kb_admin())
        return ConversationHandler.END

    if query.data == "adm_add":
        await query.message.reply_text(txt_ask_new_pw(), parse_mode="HTML")
        return ADMIN_ADD_PASSWORD

    if query.data == "adm_del":
        await query.message.reply_text(txt_ask_del_pw(), parse_mode="HTML")
        return ADMIN_DELETE_PASSWORD

    return ConversationHandler.END

async def admin_add_password(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text.strip()
    pw = pw_generate() if txt.lower() == "/gen" else txt
    if pw_create(pw):
        await update.message.reply_text(txt_pw_created(pw), parse_mode="HTML", reply_markup=kb_admin())
    else:
        await update.message.reply_text(txt_pw_exists(), parse_mode="HTML", reply_markup=kb_admin())
    return ConversationHandler.END

async def admin_delete_password(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if pw_delete(update.message.text.strip()):
        await update.message.reply_text(txt_pw_deleted(), parse_mode="HTML", reply_markup=kb_admin())
    else:
        await update.message.reply_text(txt_pw_not_found(), parse_mode="HTML", reply_markup=kb_admin())
    return ConversationHandler.END


# ══════════════════════════════════════════════════════════════
#  🚀  MAIN
# ══════════════════════════════════════════════════════════════

def main():
    db_init()
    app = Application.builder().token(BOT_TOKEN).build()

    # User Signal ConversationHandler
    user_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(signal_entry, pattern="^signal$")],
        states={
            WAIT_PASSWORD:   [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_password)],
            WAIT_SCREENSHOT: [MessageHandler(filters.PHOTO, receive_screenshot)],
        },
        fallbacks=[CommandHandler("start", cmd_start)],
        per_message=False,
    )

    # Admin ConversationHandler
    admin_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_button_router, pattern="^adm_")],
        states={
            ADMIN_ADD_PASSWORD:    [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_add_password)],
            ADMIN_DELETE_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_delete_password)],
        },
        fallbacks=[CommandHandler("admin", cmd_admin)],
        per_message=False,
    )

    # Handlers (order matters)
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(user_conv)
    app.add_handler(admin_conv)
    app.add_handler(CallbackQueryHandler(help_button,  pattern="^help$"))
    app.add_handler(CallbackQueryHandler(back_home,    pattern="^back_home$"))

    logger.info("🚀 COTEX AI Signal Bot চালু হচ্ছে...")
    print("\n" + "═" * 45)
    print("  💎  COTEX AI SIGNAL BOT — চালু আছে  💎")
    print("═" * 45 + "\n")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
