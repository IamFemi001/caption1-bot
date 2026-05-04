from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes
import random
import sqlite3
import requests
import os

# =========================
# CONFIG (SAFE FALLBACKS INCLUDED)
# =========================

TOKEN = os.getenv("BOT_TOKEN") or "8606799256:AAHPHhmHy9YuUvfy8kTkwFXk4lc4JtyNbs8"
PAYSTACK_SECRET_KEY = os.getenv("sk_test_b3d6ab25d6950e0da075f1a7495925673e5ec977") or "PASTE_YOUR_PAYSTACK_SECRET_KEY_HERE"

# =========================
# DATABASE
# =========================
conn = sqlite3.connect("bot.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    is_premium INTEGER DEFAULT 0,
    usage_count INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS captions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT,
    caption TEXT
)
""")

conn.commit()

# =========================
# USER FUNCTIONS
# =========================
def get_user(user_id):
    cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    return cursor.fetchone()

def create_user(user_id):
    if not get_user(user_id):
        cursor.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()

def is_premium(user_id):
    user = get_user(user_id)
    return user and user[1] == 1

def increment_usage(user_id):
    cursor.execute("""
        UPDATE users SET usage_count = usage_count + 1
        WHERE user_id=?
    """, (user_id,))
    conn.commit()

def save_caption(user_id, caption):
    cursor.execute("""
        INSERT INTO captions (user_id, caption)
        VALUES (?, ?)
    """, (user_id, caption))
    conn.commit()

# =========================
# CAPTION ENGINE
# =========================
subjects = {
    "school": ["school life", "assignment stress", "exam pressure", "campus reality"],
    "relationship": ["love life", "talking stage", "relationship drama"],
    "money": ["money situation", "salary issue", "financial life"]
}

openers = ["Honestly,", "Lowkey,", "At this point,", "POV:", "Bro,"]
mid = ["it feels like", "life be like", "everything just", "it’s giving"]
endings = ["is draining me 😭", "is testing my sanity 💀", "is actually wild 😂"]

hashtags = ["#relatable", "#funny", "#viral", "#memes", "#fyp"]

def generate_caption(category, used):
    subject = random.choice(subjects.get(category, subjects["school"]))
    caption = f"{random.choice(openers)} {random.choice(mid)} {subject} {random.choice(endings)}"

    if caption in used:
        return generate_caption(category, used)

    used.add(caption)
    return caption

# =========================
# KEYBOARDS
# =========================
def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Generate Captions", callback_data="generate")],
        [InlineKeyboardButton("Daily Caption", callback_data="daily")],
        [InlineKeyboardButton("Saved Captions", callback_data="saved")],
        [InlineKeyboardButton("💎 Upgrade to Premium", callback_data="upgrade")]
    ])

def category_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("School", callback_data="cat_school")],
        [InlineKeyboardButton("Relationship", callback_data="cat_relationship")],
        [InlineKeyboardButton("Money", callback_data="cat_money")]
    ])

def number_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("1", callback_data="num_1"),
         InlineKeyboardButton("3", callback_data="num_3")],
        [InlineKeyboardButton("5", callback_data="num_5"),
         InlineKeyboardButton("10", callback_data="num_10")]
    ])

# =========================
# START
# =========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    create_user(user_id)

    await update.message.reply_text(
        "Welcome to Caption Bot",
        reply_markup=main_menu()
    )

# =========================
# HANDLER
# =========================
async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = str(query.from_user.id)
    create_user(user_id)

    data = query.data

    # MAIN MENU
    if data == "generate":
        await query.edit_message_text("Choose category", reply_markup=category_menu())

    elif data == "saved":
        cursor.execute("""
            SELECT caption FROM captions
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT 10
        """, (user_id,))

        rows = cursor.fetchall()

        if not rows:
            await query.edit_message_text("No saved captions yet", reply_markup=main_menu())
        else:
            output = "\n\n".join([r[0] for r in rows])
            await query.edit_message_text(output, reply_markup=main_menu())

    elif data == "daily":
        category = random.choice(list(subjects.keys()))
        used = set()

        caption = generate_caption(category, used)
        final = f"DAILY CAPTION\n\n{caption} {' '.join(random.sample(hashtags, 3))}"

        save_caption(user_id, final)
        increment_usage(user_id)

        await query.edit_message_text(final, reply_markup=main_menu())

    # UPGRADE (PAYSTACK)
    elif data == "upgrade":

        email = f"{user_id}@telegram.bot"

        headers = {
            "Authorization": f"Bearer {PAYSTACK_SECRET_KEY}",
            "Content-Type": "application/json"
        }

        payload = {
            "email": email,
            "amount": 100000,
            "metadata": {
                "user_id": user_id
            }
        }

        res = requests.post(
            "https://api.paystack.co/transaction/initialize",
            json=payload,
            headers=headers
        ).json()

        payment_url = res["data"]["authorization_url"]

        await query.edit_message_text(
            f"💎 Upgrade to Premium\n\nPay here:\n{payment_url}",
            reply_markup=main_menu()
        )

    # CATEGORY
    elif data.startswith("cat_"):
        category = data.replace("cat_", "")
        context.user_data["category"] = category
        await query.edit_message_text("Choose number", reply_markup=number_menu())

    # GENERATE + LIMIT
    elif data.startswith("num_"):

        cursor.execute("SELECT usage_count FROM users WHERE user_id=?", (user_id,))
        usage = cursor.fetchone()[0]

        if not is_premium(user_id) and usage >= 30:
            await query.edit_message_text(
                "Free limit reached (30 captions).\nUpgrade to continue.",
                reply_markup=main_menu()
            )
            return

        number = int(data.replace("num_", ""))
        category = context.user_data.get("category", "school")

        used = set()
        result = []

        for i in range(number):
            caption = generate_caption(category, used)
            final = f"{i+1}. {caption} {' '.join(random.sample(hashtags, 3))}"

            result.append(final)
            save_caption(user_id, final)
            increment_usage(user_id)

        await query.edit_message_text("\n\n".join(result), reply_markup=main_menu())

# =========================
# APP
# =========================
app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(handle_buttons))

print("Bot running...")
app.run_polling()
