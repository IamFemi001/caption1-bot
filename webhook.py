from flask import Flask, request
import sqlite3
import requests
import os

app = Flask(__name__)

PAYSTACK_SECRET_KEY = os.getenv("PAYSTACK_SECRET_KEY") or "sk_test_b3d6ab25d6950e0da075f1a7495925673e5ec977"

# =========================
# DATABASE (same file as bot)
# =========================
conn = sqlite3.connect("bot.db", check_same_thread=False)
cursor = conn.cursor()

# =========================
# VERIFY PAYMENT WITH PAYSTACK
# =========================
def verify_payment(reference):
    headers = {
        "Authorization": f"Bearer {PAYSTACK_SECRET_KEY}"
    }

    response = requests.get(
        f"https://api.paystack.co/transaction/verify/{reference}",
        headers=headers
    )

    return response.json()

# =========================
# WEBHOOK ENDPOINT
# =========================
@app.route("/paystack-webhook", methods=["POST"])
def paystack_webhook():

    data = request.json

    # Paystack sends this when payment is successful
    if data["event"] == "charge.success":

        reference = data["data"]["reference"]

        verification = verify_payment(reference)

        if verification["data"]["status"] == "success":

            user_id = verification["data"]["metadata"]["user_id"]

            # Upgrade user to premium
            cursor.execute("""
                UPDATE users SET is_premium=1
                WHERE user_id=?
            """, (user_id,))

            conn.commit()

            print(f"User upgraded: {user_id}")

    return "OK", 200

# =========================
# RUN SERVER
# =========================
import os

port = int(os.environ.get("PORT", 5000))
app.run(host="0.0.0.0", port=port)
