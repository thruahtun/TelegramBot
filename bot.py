import html
import json
import ssl
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from config import ADMIN_CHANNEL_ID, ADMIN_CHANNEL_LINK, ADMIN_USER_ID, BOT_TOKEN
from db import (
    add_plan,
    add_service,
    add_stock_items,
    adjust_plan_stock,
    approve_topup_request,
    clear_unsold_stock,
    create_order,
    create_topup_request,
    get_plan,
    get_service,
    get_setting,
    get_user_order,
    get_user_total_spent,
    get_user_wallet,
    init_db,
    list_all_plans,
    list_service_plans,
    list_services,
    list_user_orders,
    reject_topup_request,
    set_plan_price,
    set_plan_stock,
    set_setting,
)

API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"

WAVEPAY_PHONE = "09699454987"
WAVEPAY_NAME = "Thura Htun"
MIN_TOPUP_MMK = 1000

# In-memory state for users entering a custom top-up amount or sending a screenshot
USER_STATE: Dict[int, str] = {}
PENDING_TOPUP_AMOUNT: Dict[int, int] = {}


def build_ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


SSL_CONTEXT = build_ssl_context()


def format_ks(amount: int) -> str:
    return f"{int(amount):,} ကျပ်"


def api_call(method: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 35) -> Dict[str, Any]:
    url = f"{API_BASE}/{method}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_message(
    chat_id: int,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
) -> None:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    api_call("sendMessage", payload)


def send_photo(
    chat_id: int,
    photo_file_id: str,
    caption: str,
    reply_markup: Optional[Dict[str, Any]] = None,
) -> None:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "photo": photo_file_id,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    api_call("sendPhoto", payload)


def edit_caption(
    chat_id: int,
    message_id: int,
    caption: str,
    reply_markup: Optional[Dict[str, Any]] = None,
) -> None:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        api_call("editMessageCaption", payload)
    except urllib.error.HTTPError:
        pass


def edit_message(
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
) -> None:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        api_call("editMessageText", payload)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        if "message is not modified" not in body.lower():
            send_message(chat_id, text, reply_markup)


def answer_callback(callback_query_id: str, text: str = "", show_alert: bool = False) -> None:
    payload: Dict[str, Any] = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text
        payload["show_alert"] = show_alert
    try:
        api_call("answerCallbackQuery", payload)
    except Exception:
        pass


# ---------- Keyboards & Views (Myanmar Language) ----------

# Persistent bottom reply keyboard (always visible below the chat input bar)
PERSISTENT_REPLY_KEYBOARD: Dict[str, Any] = {
    "keyboard": [
        [
            {"text": "🛍 ဈေးဝယ်မည်"},
            {"text": "📦 ကျွန်ုပ်၏ အော်ဒါများ"},
        ],
        [
            {"text": "💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်"},
        ],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "မီနူး ရွေးပါ",
}

SHOP_REPLY_TEXT = "🛍 ဈေးဝယ်မည်"
ORDERS_REPLY_TEXT = "📦 ကျွန်ုပ်၏ အော်ဒါများ"
WALLET_REPLY_TEXT = "💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်"


def main_menu_view() -> tuple[str, Dict[str, Any]]:
    text = (
        "<b>🎉 Deap_Market ဆိုင်မှ ကြိုဆိုပါသည်!</b>\n\n"
        "အောက်ပါခလုတ်များမှတစ်ခုကို ရွေးချယ်ပါ -"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "🛍 ဈေးဝယ်မည်", "callback_data": "menu:shop"}],
            [{"text": "📦 ကျွန်ုပ်၏ အော်ဒါများ", "callback_data": "menu:orders"}],
            [{"text": "💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်", "callback_data": "menu:wallet"}],
        ]
    }
    return text, keyboard


def wallet_menu_view(user_id: int) -> tuple[str, Dict[str, Any]]:
    wallet = get_user_wallet(user_id)
    total_spent = get_user_total_spent(user_id)
    text = (
        "<b>💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်</b>\n\n"
        f"💵 <b>လက်ကျန်ငွေ:</b> {format_ks(wallet['balance'])}\n"
        f"🧾 <b>စုစုပေါင်း သုံးစွဲငွေ:</b> {format_ks(total_spent)}\n"
        f"🕒 <b>နောက်ဆုံး အပ်ဒိတ်:</b> {html.escape(wallet['updated_at'])}"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "➕ ငွေဖြည့်မည်", "callback_data": "wallet:topup"}],
            [{"text": "⬅️ နောက်သို့", "callback_data": "menu:main"}],
        ]
    }
    return text, keyboard


def wallet_topup_view(user_id: int) -> tuple[str, Dict[str, Any]]:
    text = (
        "<b>➕ WavePay ဖြင့် ငွေဖြည့်မည်</b>\n\n"
        f"📱 <b>WavePay ဖုန်းနံပါတ်:</b> <code>{WAVEPAY_PHONE}</code>\n"
        f"👤 <b>အမည်:</b> {WAVEPAY_NAME}\n"
        f"⚠️ <b>အနည်းဆုံးပမာဏ:</b> {MIN_TOPUP_MMK:,} MMK\n\n"
        "ငွေဖြည့်လိုသော ပမာဏကို ရွေးချယ်ပါ -"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "💵 10,000 MMK", "callback_data": "topup:amt:10000"}],
            [{"text": "💵 5,000 MMK", "callback_data": "topup:amt:5000"}],
            [{"text": "💵 2,000 MMK", "callback_data": "topup:amt:2000"}],
            [{"text": "✏️ အခြားပမာဏ ထည့်မည်", "callback_data": "topup:custom"}],
            [{"text": "⬅️ နောက်သို့", "callback_data": "menu:wallet"}],
        ]
    }
    return text, keyboard


def wallet_topup_custom_view() -> tuple[str, Dict[str, Any]]:
    text = (
        "<b>✏️ ငွေဖြည့်မည့် ပမာဏ ထည့်သွင်းပါ</b>\n\n"
        f"အနည်းဆုံး <b>{MIN_TOPUP_MMK:,} MMK</b> မှစ၍ "
        "ကိန်းဂဏန်းဖြင့် ရိုက်ထည့်ပါ။\n"
        "ဥပမာ: <code>3500</code> သို့မဟုတ် <code>15000</code>"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "⬅️ နောက်သို့", "callback_data": "wallet:topup"}],
        ]
    }
    return text, keyboard


def wallet_topup_confirm_view(user_id: int, amount: int) -> tuple[str, Dict[str, Any]]:
    text = (
        "<b>💳 WavePay ငွေလွှဲရန် အချက်အလက်</b>\n\n"
        f"💰 <b>ငွေဖြည့်မည့် ပမာဏ:</b> {amount:,} MMK\n"
        f"📱 <b>WavePay ဖုန်းနံပါတ်:</b> <code>{WAVEPAY_PHONE}</code>\n"
        f"👤 <b>အမည်:</b> {WAVEPAY_NAME}\n"
        f"🆔 <b>သင်၏ User ID:</b> <code>{user_id}</code>\n\n"
        "📸 အထက်ပါ WavePay နံပါတ်သို့ <b>"
        f"{amount:,} MMK</b> လွှဲပြီးပါက <b>ငွေလွှဲပြေစာ Screenshot ကို ဤ Bot သို့ တိုက်ရိုက်ပေးပို့ပါ</b>။"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "💰 ပိုက်ဆံအိတ်သို့ ပြန်သွားမည်", "callback_data": "menu:wallet"}],
            [{"text": "⬅️ နောက်သို့", "callback_data": "wallet:topup"}],
        ]
    }
    return text, keyboard


def topup_submitted_view(req: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    text = (
        "<b>✅ ငွေလွှဲပြေစာ လက်ခံရရှိပါပြီ!</b>\n\n"
        f"<b>တောင်းဆိုမှုနံပါတ်:</b> #{req['id']}\n"
        f"<b>ငွေဖြည့်ပမာဏ:</b> {req['amount']:,} MMK\n"
        f"<b>နည်းလမ်း:</b> {html.escape(req['payment_method'])}\n"
        f"<b>အခြေအနေ:</b> {html.escape(req['status'])}\n"
        f"<b>အချိန်:</b> {html.escape(req['created_at'])}\n\n"
        "Admin စစ်ဆေးအတည်ပြုပြီးသည်နှင့် သင်၏ ပိုက်ဆံအိတ်ထဲသို့ ငွေထည့်သွင်းပေးပါမည်။ ဒီနေရာကနေ အသိပေးပါမယ်။"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "💰 ပိုက်ဆံအိတ်သို့ ပြန်သွားမည်", "callback_data": "nav:wallet"}],
            [{"text": "⬅️ နောက်သို့", "callback_data": "nav:main"}],
        ]
    }
    return text, keyboard


def get_admin_channel_id() -> Optional[int]:
    if ADMIN_CHANNEL_ID is not None:
        return ADMIN_CHANNEL_ID
    saved = get_setting("admin_channel_id")
    if saved:
        try:
            return int(saved)
        except ValueError:
            return None
    return None


def get_admin_targets() -> List[int]:
    targets: List[int] = []
    channel_id = get_admin_channel_id()
    if channel_id is not None:
        targets.append(channel_id)
    if ADMIN_USER_ID is not None and ADMIN_USER_ID not in targets:
        targets.append(ADMIN_USER_ID)
    return targets


def is_authorized_admin(chat_id: int, user_id: Optional[int]) -> bool:
    channel_id = get_admin_channel_id()
    if channel_id is not None and chat_id == channel_id:
        if user_id is None:
            return True
        try:
            res = api_call("getChatMember", {"chat_id": channel_id, "user_id": user_id}, timeout=10)
            status = res.get("result", {}).get("status")
            return status in ("creator", "administrator")
        except Exception:
            return False
    if ADMIN_USER_ID is not None and user_id == ADMIN_USER_ID:
        return True
    if channel_id is not None and user_id is not None:
        try:
            res = api_call("getChatMember", {"chat_id": channel_id, "user_id": user_id}, timeout=10)
            status = res.get("result", {}).get("status")
            return status in ("creator", "administrator")
        except Exception:
            return False
    return False


def admin_panel_view() -> tuple[str, Dict[str, Any]]:
    services = list_services()
    plans = list_all_plans()
    lines = ["<b>🛠 Admin Panel — Stock & Products</b>", "", "<b>Services:</b>"]
    for s in services:
        lines.append(f"• ID <code>{s['id']}</code> — {s['emoji']} {html.escape(s['name'])}")
    lines.append("")
    lines.append("<b>Plans (Current Stock):</b>")
    buttons: List[List[Dict[str, str]]] = []
    for p in plans:
        status = f"လက်ကျန် {p['stock']}" if p["stock"] > 0 else "ပစ္စည်းကုန်"
        lines.append(
            f"• Plan ID <code>{p['id']}</code> — {html.escape(p['service_name'])} ({html.escape(p['label'])}) "
            f"| {format_ks(p['price'])} | <b>{status}</b>"
        )
        buttons.append(
            [
                {"text": f"➖ ({p['id']})", "callback_data": f"admin:stock:dec:{p['id']}"},
                {"text": f"ID {p['id']}: {p['label']} [{p['stock']}]", "callback_data": "noop:info"},
                {"text": f"➕ ({p['id']})", "callback_data": f"admin:stock:inc:{p['id']}"},
                {"text": "0", "callback_data": f"admin:stock:zero:{p['id']}"},
            ]
        )
    lines.append("")
    lines.append("<b>Commands:</b>")
    lines.append("• <code>/stock</code> — Stock စာရင်းကြည့်ရန်")
    lines.append("• <code>/addstock &lt;plan_id&gt;</code> + newline keys (Instant Delivery)")
    lines.append("• <code>/clearstock &lt;plan_id&gt;</code> — မရောင်းရသေးသော key များဖျက်ရန်")
    lines.append("• <code>/setprice &lt;plan_id&gt; &lt;price&gt;</code>")
    lines.append("• <code>/addservice Name | Emoji | Description</code>")
    lines.append("• <code>/addplan service_id | Duration | Label | Price | Stock | Description</code>")
    return "\n".join(lines), {"inline_keyboard": buttons}


def handle_admin_command(chat_id: int, raw_text: str) -> bool:
    cmd = raw_text.split()[0].split("@")[0].lower()

    if cmd in ("/admin", "/stock"):
        text, markup = admin_panel_view()
        send_message(chat_id, text, markup)
        return True

    if cmd == "/addstock":
        lines = raw_text.splitlines()
        first_parts = lines[0].split(maxsplit=2)
        if len(first_parts) < 2 or not first_parts[1].isdigit():
            send_message(
                chat_id,
                "Usage (one key/account per line):\n"
                "<code>/addstock 1\nss://key-one\nss://key-two</code>\n\n"
                "Or single line:\n"
                "<code>/addstock 3 email@example.com : password123</code>",
            )
            return True
        plan_id = int(first_parts[1])
        items: List[str] = []
        if len(first_parts) == 3 and first_parts[2].strip():
            items.append(first_parts[2].strip())
        for line in lines[1:]:
            if line.strip():
                items.append(line.strip())
        if not items:
            send_message(chat_id, "⚠️ Key / Account အနည်းဆုံး ၁ ခု ထည့်ပေးပါ။")
            return True
        result = add_stock_items(plan_id, items)
        if not result:
            send_message(chat_id, "❌ Plan ID ကို ရှာမတွေ့ပါ။ <code>/stock</code> ဖြင့် ID စစ်ဆေးပါ။")
            return True
        added_count, plan = result
        send_message(
            chat_id,
            f"✅ <b>Instant Delivery Stock Added!</b>\n"
            f"Plan ID <code>{plan['id']}</code> — {html.escape(plan['service_name'])} ({html.escape(plan['label'])})\n"
            f"Added: <b>+{added_count}</b>\n"
            f"Available Stock: <b>{plan['stock']}</b>",
        )
        return True

    if cmd == "/clearstock":
        parts = raw_text.split()
        if len(parts) != 2 or not parts[1].isdigit():
            send_message(chat_id, "Usage: <code>/clearstock &lt;plan_id&gt;</code>")
            return True
        result = clear_unsold_stock(int(parts[1]))
        if not result:
            send_message(chat_id, "❌ Plan ID ကို ရှာမတွေ့ပါ။")
            return True
        removed_count, plan = result
        send_message(
            chat_id,
            f"🗑 <b>Cleared unsold stock!</b>\n"
            f"Plan ID <code>{plan['id']}</code> — {html.escape(plan['service_name'])} ({html.escape(plan['label'])})\n"
            f"Removed: <b>{removed_count}</b> | Stock now: <b>0</b>",
        )
        return True

    if cmd == "/setstock":
        parts = raw_text.split()
        if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
            send_message(chat_id, "Usage: <code>/setstock &lt;plan_id&gt; &lt;amount&gt;</code>\nExample: <code>/setstock 1 25</code>")
            return True
        plan = set_plan_stock(int(parts[1]), int(parts[2]))
        if not plan:
            send_message(chat_id, "❌ Plan ID ကို ရှာမတွေ့ပါ။ <code>/stock</code> ဖြင့် ID စစ်ဆေးပါ။")
            return True
        send_message(
            chat_id,
            f"✅ <b>Stock updated!</b>\n"
            f"Plan ID <code>{plan['id']}</code> — {html.escape(plan['service_name'])} ({html.escape(plan['label'])})\n"
            f"New Stock: <b>{plan['stock']}</b>",
        )
        return True

    if cmd == "/setprice":
        parts = raw_text.split()
        if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
            send_message(chat_id, "Usage: <code>/setprice &lt;plan_id&gt; &lt;price&gt;</code>\nExample: <code>/setprice 1 3500</code>")
            return True
        plan = set_plan_price(int(parts[1]), int(parts[2]))
        if not plan:
            send_message(chat_id, "❌ Plan ID ကို ရှာမတွေ့ပါ။")
            return True
        send_message(
            chat_id,
            f"✅ <b>Price updated!</b>\n"
            f"Plan ID <code>{plan['id']}</code> — {html.escape(plan['service_name'])} ({html.escape(plan['label'])})\n"
            f"New Price: <b>{format_ks(plan['price'])}</b>",
        )
        return True

    if cmd == "/addservice":
        body = raw_text[len(raw_text.split()[0]):].strip()
        fields = [f.strip() for f in body.split("|")]
        if not body or not fields[0]:
            send_message(
                chat_id,
                "Usage:\n<code>/addservice Name | Emoji | Description</code>\n\n"
                "Example:\n<code>/addservice Nord VPN | 🛡 | မြန်ဆန်လုံခြုံသော Nord VPN</code>",
            )
            return True
        name = fields[0]
        emoji = fields[1] if len(fields) > 1 and fields[1] else "🔐"
        description = fields[2] if len(fields) > 2 else name
        svc = add_service(name, emoji, description)
        send_message(
            chat_id,
            f"✅ <b>Service added!</b>\n"
            f"Service ID: <code>{svc['id']}</code>\n"
            f"Name: {svc['emoji']} {html.escape(svc['name'])}\n"
            f"Description: {html.escape(svc['description'])}",
        )
        return True

    if cmd == "/addplan":
        body = raw_text[len(raw_text.split()[0]):].strip()
        fields = [f.strip() for f in body.split("|")]
        if len(fields) < 5 or not fields[0].isdigit() or not fields[3].isdigit() or not fields[4].isdigit():
            send_message(
                chat_id,
                "Usage:\n<code>/addplan service_id | Duration | Label | Price | Stock | Description</code>\n\n"
                "Example:\n<code>/addplan 1 | ၁ လ (1 month) | 200GB | 8000 | 15 | Outline VPN 200GB</code>",
            )
            return True
        service_id = int(fields[0])
        duration = fields[1]
        label = fields[2]
        price = int(fields[3])
        stock = int(fields[4])
        description = fields[5] if len(fields) > 5 else ""
        plan = add_plan(service_id, duration, label, price, stock, description)
        if not plan:
            send_message(chat_id, "❌ Service ID ကို ရှာမတွေ့ပါ။ <code>/admin</code> ဖြင့် ID စစ်ဆေးပါ။")
            return True
        send_message(
            chat_id,
            f"✅ <b>Plan added!</b>\n"
            f"Plan ID: <code>{plan['id']}</code>\n"
            f"Service: {html.escape(plan['service_name'])}\n"
            f"Package: {html.escape(plan['duration'])} · {html.escape(plan['label'])}\n"
            f"Price: {format_ks(plan['price'])}\n"
            f"Stock: <b>{plan['stock']}</b>",
        )
        return True

    return False


def notify_admin_topup(req: Dict[str, Any]) -> None:
    targets = get_admin_targets()
    if not targets:
        return
    caption = (
        "<b>🔔 ငွေဖြည့်တောင်းဆိုမှု အသစ် (WavePay)</b>\n\n"
        f"<b>Request ID:</b> #{req['id']}\n"
        f"<b>Customer:</b> {html.escape(req['username'] or 'Unknown')}\n"
        f"<b>User ID:</b> <code>{req['user_id']}</code>\n"
        f"<b>Amount:</b> {req['amount']:,} MMK\n"
        f"<b>Method:</b> {html.escape(req['payment_method'])}\n"
        f"<b>Time:</b> {html.escape(req['created_at'])}"
    )
    keyboard = {
        "inline_keyboard": [
            [
                {"text": f"✅ အတည်ပြုမည် (+{req['amount']:,})", "callback_data": f"admin:topup:approve:{req['id']}"},
                {"text": "❌ ငြင်းပယ်မည်", "callback_data": f"admin:topup:reject:{req['id']}"},
            ]
        ]
    }
    for target_id in targets:
        try:
            send_photo(target_id, req["photo_file_id"], caption, keyboard)
        except Exception as exc:
            print(f"Failed to send top-up alert to {target_id}: {exc}")


def notify_admin_order(order: Dict[str, Any]) -> None:
    targets = get_admin_targets()
    if not targets:
        return
    text = (
        "<b>🛒 အော်ဒါအသစ် ဝယ်ယူမှု</b>\n\n"
        f"<b>Order ID:</b> #{order['id']}\n"
        f"<b>Customer:</b> {html.escape(order['username'] or 'Unknown')}\n"
        f"<b>User ID:</b> <code>{order['user_id']}</code>\n"
        f"<b>Service:</b> {html.escape(order['service_name'])}\n"
        f"<b>Package:</b> {html.escape(order['plan_duration'])} · {html.escape(order['plan_label'])}\n"
        f"<b>Total:</b> {format_ks(order['total'])}\n"
        f"<b>Time:</b> {html.escape(order['created_at'])}"
    )
    for target_id in targets:
        try:
            send_message(target_id, text)
        except Exception as exc:
            print(f"Failed to send order alert to {target_id}: {exc}")


def shop_menu_view() -> tuple[str, Dict[str, Any]]:
    services = list_services()
    if not services:
        text = "<b>🛍 ဆိုင်</b>\n\nလောလောဆယ် ပစ္စည်းများ မရှိသေးပါ။"
        keyboard = {
            "inline_keyboard": [
                [{"text": "⬅️ နောက်သို့", "callback_data": "menu:main"}],
            ]
        }
        return text, keyboard

    lines = [
        "<b>🛍 VPN ပစ္စည်းများ</b>",
        "",
        "ဝယ်ယူလိုသော VPN အမျိုးအစားကို ရွေးချယ်ပါ -",
    ]
    buttons: List[List[Dict[str, str]]] = []
    for svc in services:
        buttons.append(
            [{"text": f"{svc['emoji']} {svc['name']}", "callback_data": f"service:{svc['id']}"}]
        )

    buttons.append([{"text": "⬅️ နောက်သို့", "callback_data": "menu:main"}])
    return "\n".join(lines), {"inline_keyboard": buttons}


def service_plans_view(service_id: int) -> tuple[str, Dict[str, Any]]:
    service = get_service(service_id)
    if not service:
        return (
            "<b>ပစ္စည်းကို ရှာမတွေ့ပါ။</b>",
            {"inline_keyboard": [[{"text": "⬅️ နောက်သို့", "callback_data": "menu:shop"}]]},
        )

    plans = list_service_plans(service_id)
    lines = [
        f"<b>{service['emoji']} {html.escape(service['name'])}</b>",
        "",
        html.escape(service["description"]),
        "",
        "<b>ရရှိနိုင်သော ပက်ကေ့ချ်များ -</b>",
    ]
    buttons: List[List[Dict[str, str]]] = []
    for plan in plans:
        price_text = format_ks(plan["price"])
        if plan["stock"] > 0:
            stock_badge = f"လက်ကျန် {plan['stock']} ခု"
            btn_text = f"၁ လ · {plan['label']} — {price_text} (လက်ကျန် {plan['stock']})"
        else:
            stock_badge = "ပစ္စည်းကုန်နေပါသည်"
            btn_text = f"၁ လ · {plan['label']} — ပစ္စည်းကုန်"
        lines.append(
            f"• {html.escape(plan['duration'])} · {html.escape(plan['label'])} — <b>{price_text}</b> ({stock_badge})"
        )
        buttons.append([{"text": btn_text, "callback_data": f"plan:{plan['id']}"}])

    lines.append("")
    lines.append("အသေးစိတ်ကြည့်ရန်နှင့် ဝယ်ယူရန် ပက်ကေ့ချ်ကို နှိပ်ပါ -")

    buttons.append([{"text": "⬅️ နောက်သို့", "callback_data": "menu:shop"}])
    return "\n".join(lines), {"inline_keyboard": buttons}


def plan_detail_view(plan_id: int) -> tuple[str, Dict[str, Any]]:
    plan = get_plan(plan_id)
    if not plan:
        return (
            "<b>ပက်ကေ့ချ်ကို ရှာမတွေ့ပါ။</b>",
            {"inline_keyboard": [[{"text": "⬅️ နောက်သို့", "callback_data": "menu:shop"}]]},
        )

    price_text = format_ks(plan["price"])
    if plan["stock"] > 0:
        stock_line = f"📦 <b>လက်ကျန်:</b> {plan['stock']} ခု (ရရှိနိုင်ပါသည်)"
        buy_button = {"text": f"🛒 ဝယ်ယူမည် ({price_text})", "callback_data": f"buy:{plan['id']}"}
    else:
        stock_line = "📦 <b>လက်ကျန်:</b> ပစ္စည်းကုန်နေပါသည် (Out of stock)"
        buy_button = {"text": "❌ ပစ္စည်းကုန်နေပါသည်", "callback_data": "noop:oos"}

    text = (
        f"<b>{plan['service_emoji']} {html.escape(plan['service_name'])}</b>\n\n"
        f"{html.escape(plan['description'])}\n\n"
        f"⏳ <b>ကြာချိန်:</b> {html.escape(plan['duration'])}\n"
        f"📌 <b>အမျိုးအစား:</b> {html.escape(plan['label'])}\n"
        f"💵 <b>စျေးနှုန်း:</b> {price_text}\n"
        f"{stock_line}"
    )

    buttons = [
        [buy_button],
        [{"text": "⬅️ နောက်သို့", "callback_data": f"service:{plan['service_id']}"}],
    ]
    return text, {"inline_keyboard": buttons}


def insufficient_balance_view(meta: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    text = (
        "<b>⚠️ လက်ကျန်ငွေ မလုံလောက်ပါ!</b>\n\n"
        f"<b>ပစ္စည်း:</b> {html.escape(meta['service_name'])} ({html.escape(meta['plan_label'])})\n"
        f"💵 <b>ကျသင့်ငွေ:</b> {format_ks(meta['required'])}\n"
        f"💰 <b>လက်ကျန်ငွေ:</b> {format_ks(meta['balance'])}\n"
        f"❗ <b>လိုအပ်ငွေ:</b> {format_ks(meta['shortfall'])}\n\n"
        "ဝယ်ယူရန် ကျေးဇူးပြု၍ ပိုက်ဆံအိတ်ထဲသို့ အရင်ငွေဖြည့်သွင်းပါ။"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "➕ ငွေဖြည့်မည်", "callback_data": "wallet:topup"}],
            [{"text": "💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်", "callback_data": "menu:wallet"}],
            [{"text": "⬅️ နောက်သို့", "callback_data": f"plan:{meta['plan_id']}"}],
        ]
    }
    return text, keyboard


def order_confirmation_view(order: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    total_text = format_ks(order["total"])
    balance_line = ""
    if "new_balance" in order:
        balance_line = f"<b>လက်ကျန်ငွေအသစ်:</b> {format_ks(order['new_balance'])}\n"
    delivery_block = ""
    if order.get("delivery_content"):
        delivery_block = (
            "\n\n<b>🔑 သင်၏ အသုံးပြုရန် အချက်အလက် (နှိပ်၍ Copy ကူးနိုင်ပါသည်):</b>\n"
            f"<code>{html.escape(order['delivery_content'])}</code>"
        )
    text = (
        "<b>✅ အော်ဒါ အောင်မြင်ပြီး ချက်ချင်းပေးပို့ပြီးပါပြီ!</b>\n\n"
        f"<b>အော်ဒါနံပါတ်:</b> #{order['id']}\n"
        f"<b>ဝန်ဆောင်မှု:</b> {html.escape(order['service_name'])}\n"
        f"<b>ကြာချိန်:</b> {html.escape(order['plan_duration'])}\n"
        f"<b>ပက်ကေ့ချ်:</b> {html.escape(order['plan_label'])}\n"
        f"<b>အရေအတွက်:</b> {order['quantity']}\n"
        f"<b>ကျသင့်ငွေ:</b> {total_text}\n"
        f"{balance_line}"
        f"<b>အခြေအနေ:</b> {html.escape(order['status'])}\n"
        f"<b>ရက်စွဲ:</b> {html.escape(order['created_at'])}"
        f"{delivery_block}"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "📦 ကျွန်ုပ်၏ အော်ဒါများ", "callback_data": "nav:orders"}],
            [{"text": "⬅️ နောက်သို့", "callback_data": f"service:{order['service_id']}"}],
        ]
    }
    return text, keyboard


def my_orders_view(user_id: int) -> tuple[str, Dict[str, Any]]:
    orders = list_user_orders(user_id)
    if not orders:
        text = (
            "<b>📦 ကျွန်ုပ်၏ အော်ဒါများ</b>\n\n"
            "သင် ဝယ်ယူထားသော ပစ္စည်းများ မရှိသေးပါ။"
        )
        keyboard = {
            "inline_keyboard": [
                [{"text": "🛍 ဈေးဝယ်မည်", "callback_data": "menu:shop"}],
                [{"text": "⬅️ နောက်သို့", "callback_data": "menu:main"}],
            ]
        }
        return text, keyboard

    lines = [
        "<b>📦 ကျွန်ုပ်၏ အော်ဒါများ</b>",
        "",
        "အသေးစိတ်ကြည့်ရန် အော်ဒါတစ်ခုကို နှိပ်ပါ -",
    ]
    buttons: List[List[Dict[str, str]]] = []
    for o in orders:
        label = f"#{o['id']} · {o['service_name']} ({o['plan_label']}) — {format_ks(o['total'])}"
        buttons.append([{"text": label, "callback_data": f"order:{o['id']}"}])

    buttons.append([{"text": "⬅️ နောက်သို့", "callback_data": "menu:main"}])
    return "\n".join(lines), {"inline_keyboard": buttons}


def order_detail_view(user_id: int, order_id: int) -> tuple[str, Dict[str, Any]]:
    order = get_user_order(user_id, order_id)
    if not order:
        return (
            "<b>အော်ဒါကို ရှာမတွေ့ပါ။</b>",
            {"inline_keyboard": [[{"text": "⬅️ နောက်သို့", "callback_data": "menu:orders"}]]},
        )

    delivery_block = ""
    if order.get("delivery_content"):
        delivery_block = (
            "\n\n<b>🔑 သင်၏ အသုံးပြုရန် အချက်အလက် (နှိပ်၍ Copy ကူးနိုင်ပါသည်):</b>\n"
            f"<code>{html.escape(order['delivery_content'])}</code>"
        )
    text = (
        f"<b>📦 အော်ဒါ အသေးစိတ် — #{order['id']}</b>\n\n"
        f"<b>ဝန်ဆောင်မှု:</b> {html.escape(order['service_name'])}\n"
        f"<b>ကြာချိန်:</b> {html.escape(order['plan_duration'])}\n"
        f"<b>ပက်ကေ့ချ်:</b> {html.escape(order['plan_label'])}\n"
        f"<b>တစ်ခုစျေး:</b> {format_ks(order['price'])}\n"
        f"<b>အရေအတွက်:</b> {order['quantity']}\n"
        f"<b>စုစုပေါင်း:</b> {format_ks(order['total'])}\n"
        f"<b>အခြေအနေ:</b> {html.escape(order['status'])}\n"
        f"<b>ရက်စွဲ:</b> {html.escape(order['created_at'])}"
        f"{delivery_block}"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "⬅️ နောက်သို့", "callback_data": "menu:orders"}],
        ]
    }
    return text, keyboard


# ---------- Update Handlers ----------

def handle_message(message: Dict[str, Any]) -> None:
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    if chat_id is None:
        return

    user = message.get("from", {})
    user_id = user.get("id")
    username = user.get("username") or user.get("first_name") or str(user_id)
    raw_text = (message.get("text") or "").strip()

    if raw_text.startswith(("/admin", "/stock", "/addstock", "/clearstock", "/setstock", "/setprice", "/addservice", "/addplan")):
        if is_authorized_admin(chat_id, user_id):
            handle_admin_command(chat_id, raw_text)
        else:
            send_message(chat_id, "⛔ Admin သာ အသုံးပြုနိုင်ပါသည်။")
        return

    if raw_text.startswith("/start") or raw_text.startswith("/menu"):
        if user_id is not None:
            USER_STATE.pop(user_id, None)
            PENDING_TOPUP_AMOUNT.pop(user_id, None)
        send_message(chat_id, "👋 <b>မင်္ဂလာပါ!</b>", PERSISTENT_REPLY_KEYBOARD)
        body, markup = main_menu_view()
        send_message(chat_id, body, markup)
        return

    if raw_text == SHOP_REPLY_TEXT:
        if user_id is not None:
            USER_STATE.pop(user_id, None)
            PENDING_TOPUP_AMOUNT.pop(user_id, None)
        body, markup = shop_menu_view()
        send_message(chat_id, body, markup)
        return

    if raw_text == ORDERS_REPLY_TEXT:
        if user_id is not None:
            USER_STATE.pop(user_id, None)
            PENDING_TOPUP_AMOUNT.pop(user_id, None)
            body, markup = my_orders_view(user_id)
            send_message(chat_id, body, markup)
        return

    if raw_text == WALLET_REPLY_TEXT:
        if user_id is not None:
            USER_STATE.pop(user_id, None)
            PENDING_TOPUP_AMOUNT.pop(user_id, None)
            body, markup = wallet_menu_view(user_id)
            send_message(chat_id, body, markup)
        return

    if user_id is not None and USER_STATE.get(user_id) == "await_topup_screenshot":
        photo_file_id = None
        photos = message.get("photo")
        document = message.get("document")
        if photos:
            photo_file_id = photos[-1].get("file_id")
        elif document and (document.get("mime_type") or "").startswith("image/"):
            photo_file_id = document.get("file_id")

        if not photo_file_id:
            amount = PENDING_TOPUP_AMOUNT.get(user_id, 0)
            send_message(
                chat_id,
                f"📸 ကျေးဇူးပြု၍ <b>{amount:,} MMK</b> ငွေလွှဲပြေစာ <b>Screenshot ပုံ</b> ကို ပေးပို့ပါ။",
                {"inline_keyboard": [[{"text": "⬅️ နောက်သို့", "callback_data": "wallet:topup"}]]},
            )
            return

        amount = PENDING_TOPUP_AMOUNT.pop(user_id, 0)
        USER_STATE.pop(user_id, None)
        req = create_topup_request(
            user_id=user_id,
            username=username,
            amount=amount,
            photo_file_id=photo_file_id,
        )
        body, markup = topup_submitted_view(req)
        send_message(chat_id, body, markup)
        notify_admin_topup(req)
        return

    if user_id is not None and USER_STATE.get(user_id) == "await_topup_amount":
        cleaned = raw_text.replace(",", "").replace(" ", "").upper().replace("MMK", "").replace("KS", "")
        if not cleaned.isdigit():
            send_message(
                chat_id,
                "⚠️ ကိန်းဂဏန်းဖြင့်သာ မှန်ကန်စွာ ထည့်သွင်းပါ။ (ဥပမာ: <code>3500</code>)",
                {"inline_keyboard": [[{"text": "⬅️ နောက်သို့", "callback_data": "wallet:topup"}]]},
            )
            return
        amount = int(cleaned)
        if amount < MIN_TOPUP_MMK:
            send_message(
                chat_id,
                f"⚠️ အနည်းဆုံး <b>{MIN_TOPUP_MMK:,} MMK</b> မှစ၍ ငွေဖြည့်နိုင်ပါသည်။ ထပ်မံရိုက်ထည့်ပါ။",
                {"inline_keyboard": [[{"text": "⬅️ နောက်သို့", "callback_data": "wallet:topup"}]]},
            )
            return
        USER_STATE[user_id] = "await_topup_screenshot"
        PENDING_TOPUP_AMOUNT[user_id] = amount
        body, markup = wallet_topup_confirm_view(user_id, amount)
        send_message(chat_id, body, markup)
        return

    body, markup = main_menu_view()
    send_message(chat_id, body, markup)


def handle_callback(callback_query: Dict[str, Any]) -> None:
    cb_id = callback_query["id"]
    data = callback_query.get("data", "")
    user = callback_query.get("from", {})
    user_id = user.get("id")
    username = user.get("username") or user.get("first_name") or str(user_id)

    message = callback_query.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    message_id = message.get("message_id")

    if chat_id is None or message_id is None or user_id is None:
        answer_callback(cb_id)
        return

    if data == "noop:oos":
        answer_callback(cb_id, "ဤပက်ကေ့ချ်သည် လောလောဆယ် ပစ္စည်းကုန်နေပါသည်။", show_alert=True)
        return

    if data == "noop:info":
        answer_callback(cb_id)
        return

    if data.startswith("admin:stock:"):
        if not is_authorized_admin(chat_id, user_id):
            answer_callback(cb_id, "Admin သာ အသုံးပြုနိုင်ပါသည်။", show_alert=True)
            return
        parts = data.split(":")
        action = parts[2]
        plan_id = int(parts[3])
        if action == "inc":
            plan = adjust_plan_stock(plan_id, 1)
        elif action == "dec":
            plan = adjust_plan_stock(plan_id, -1)
        elif action == "zero":
            plan = set_plan_stock(plan_id, 0)
        else:
            plan = None
        if not plan:
            answer_callback(cb_id, "Plan not found.", show_alert=True)
            return
        answer_callback(cb_id, f"ID {plan_id} stock → {plan['stock']}")
        text, markup = admin_panel_view()
        edit_message(chat_id, message_id, text, markup)
        return

    if data.startswith("admin:topup:"):
        if not is_authorized_admin(chat_id, user_id):
            answer_callback(cb_id, "Admin သာ အသုံးပြုနိုင်ပါသည်။", show_alert=True)
            return
        parts = data.split(":")
        action = parts[2]
        req_id = int(parts[3])
        if action == "approve":
            result = approve_topup_request(req_id)
            if not result:
                answer_callback(cb_id, "ဤတောင်းဆိုမှုကို ဆောင်ရွက်ပြီးသားဖြစ်ပါသည်။", show_alert=True)
                return
            answer_callback(cb_id, f"Request #{req_id} အတည်ပြုပြီး!")
            edit_caption(
                chat_id,
                message_id,
                f"<b>✅ အတည်ပြုပြီး — Request #{req_id}</b>\n\n"
                f"Customer: {html.escape(result['username'] or 'Unknown')} (<code>{result['user_id']}</code>)\n"
                f"Added: +{result['amount']:,} MMK\n"
                f"New Balance: {result['new_balance']:,} MMK",
            )
            try:
                send_message(
                    result["user_id"],
                    "<b>✅ ငွေဖြည့်သွင်းမှု အောင်မြင်ပါသည်!</b>\n\n"
                    f"<b>တောင်းဆိုမှုနံပါတ်:</b> #{req_id}\n"
                    f"<b>ထည့်သွင်းငွေ:</b> +{result['amount']:,} MMK\n"
                    f"<b>လက်ကျန်ငွေအသစ်:</b> {result['new_balance']:,} MMK",
                    {
                        "inline_keyboard": [
                            [{"text": "🛍 ဈေးဝယ်မည်", "callback_data": "nav:shop"}],
                            [{"text": "💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်", "callback_data": "nav:wallet"}],
                            [{"text": "⬅️ နောက်သို့", "callback_data": "nav:main"}],
                        ]
                    },
                )
            except Exception:
                pass
        elif action == "reject":
            result = reject_topup_request(req_id)
            if not result:
                answer_callback(cb_id, "ဤတောင်းဆိုမှုကို ဆောင်ရွက်ပြီးသားဖြစ်ပါသည်။", show_alert=True)
                return
            answer_callback(cb_id, f"Request #{req_id} ငြင်းပယ်ပြီး!")
            edit_caption(
                chat_id,
                message_id,
                f"<b>❌ ငြင်းပယ်ပြီး — Request #{req_id}</b>\n\n"
                f"Customer: {html.escape(result['username'] or 'Unknown')} (<code>{result['user_id']}</code>)\n"
                f"Amount: {result['amount']:,} MMK",
            )
            try:
                send_message(
                    result["user_id"],
                    "<b>❌ ငွေဖြည့်သွင်းမှုကို ငြင်းပယ်လိုက်ပါသည်</b>\n\n"
                    f"<b>တောင်းဆိုမှုနံပါတ်:</b> #{req_id}\n"
                    f"<b>ပမာဏ:</b> {result['amount']:,} MMK\n\n"
                    "အခက်အခဲရှိပါက Admin ထံ ဆက်သွယ်ပါ။",
                    {
                        "inline_keyboard": [
                            [{"text": "➕ ထပ်မံ ငွေဖြည့်မည်", "callback_data": "nav:topup"}],
                            [{"text": "💰 ကျွန်ုပ်၏ ပိုက်ဆံအိတ်", "callback_data": "nav:wallet"}],
                            [{"text": "⬅️ နောက်သို့", "callback_data": "nav:main"}],
                        ]
                    },
                )
            except Exception:
                pass
        return

    if data == "topup:custom":
        USER_STATE[user_id] = "await_topup_amount"
        PENDING_TOPUP_AMOUNT.pop(user_id, None)
        answer_callback(cb_id)
        text, markup = wallet_topup_custom_view()
        edit_message(chat_id, message_id, text, markup)
        return

    # Any other button clears custom top-up input state
    USER_STATE.pop(user_id, None)
    PENDING_TOPUP_AMOUNT.pop(user_id, None)

    # Navigation buttons on receipts/notifications open a NEW message so the receipt stays intact
    if data == "nav:main":
        answer_callback(cb_id)
        text, markup = main_menu_view()
        send_message(chat_id, text, markup)
        return
    if data == "nav:shop":
        answer_callback(cb_id)
        text, markup = shop_menu_view()
        send_message(chat_id, text, markup)
        return
    if data == "nav:wallet":
        answer_callback(cb_id)
        text, markup = wallet_menu_view(user_id)
        send_message(chat_id, text, markup)
        return
    if data == "nav:topup":
        answer_callback(cb_id)
        text, markup = wallet_topup_view(user_id)
        send_message(chat_id, text, markup)
        return
    if data == "nav:orders":
        answer_callback(cb_id)
        text, markup = my_orders_view(user_id)
        send_message(chat_id, text, markup)
        return

    if data == "menu:main":
        answer_callback(cb_id)
        text, markup = main_menu_view()
        edit_message(chat_id, message_id, text, markup)
    elif data == "menu:shop":
        answer_callback(cb_id)
        text, markup = shop_menu_view()
        edit_message(chat_id, message_id, text, markup)
    elif data == "menu:orders":
        answer_callback(cb_id)
        text, markup = my_orders_view(user_id)
        edit_message(chat_id, message_id, text, markup)
    elif data == "menu:wallet":
        answer_callback(cb_id)
        text, markup = wallet_menu_view(user_id)
        edit_message(chat_id, message_id, text, markup)
    elif data == "wallet:topup":
        answer_callback(cb_id)
        text, markup = wallet_topup_view(user_id)
        edit_message(chat_id, message_id, text, markup)
    elif data.startswith("topup:amt:"):
        answer_callback(cb_id)
        amount = int(data.split(":", 2)[2])
        USER_STATE[user_id] = "await_topup_screenshot"
        PENDING_TOPUP_AMOUNT[user_id] = amount
        text, markup = wallet_topup_confirm_view(user_id, amount)
        edit_message(chat_id, message_id, text, markup)
    elif data.startswith("service:"):
        answer_callback(cb_id)
        service_id = int(data.split(":", 1)[1])
        text, markup = service_plans_view(service_id)
        edit_message(chat_id, message_id, text, markup)
    elif data.startswith("plan:"):
        answer_callback(cb_id)
        plan_id = int(data.split(":", 1)[1])
        text, markup = plan_detail_view(plan_id)
        edit_message(chat_id, message_id, text, markup)
    elif data.startswith("buy:"):
        plan_id = int(data.split(":", 1)[1])
        order, err, meta = create_order(user_id=user_id, username=username, plan_id=plan_id, quantity=1)
        if err == "insufficient_balance":
            answer_callback(cb_id, "လက်ကျန်ငွေ မလုံလောက်ပါ။ ငွေဖြည့်သွင်းပေးပါ။", show_alert=True)
            text, markup = insufficient_balance_view(meta)
            edit_message(chat_id, message_id, text, markup)
            return
        if err == "out_of_stock" or not order:
            answer_callback(cb_id, "ဤပက်ကေ့ချ်သည် ပစ္စည်းကုန်နေပါသည်။", show_alert=True)
            text, markup = plan_detail_view(plan_id)
            edit_message(chat_id, message_id, text, markup)
            return
        answer_callback(cb_id, f"အော်ဒါ #{order['id']} အောင်မြင်ပါသည်။")
        text, markup = order_confirmation_view(order)
        edit_message(chat_id, message_id, text, markup)
        notify_admin_order(order)
    elif data.startswith("order:"):
        answer_callback(cb_id)
        order_id = int(data.split(":", 1)[1])
        text, markup = order_detail_view(user_id, order_id)
        edit_message(chat_id, message_id, text, markup)
    else:
        answer_callback(cb_id)


def handle_channel_post(post: Dict[str, Any]) -> None:
    chat = post.get("chat", {})
    if chat.get("type") != "channel":
        return
    chat_id = chat.get("id")
    title = chat.get("title") or "Admin Channel"
    text = (post.get("text") or "").strip()
    if chat_id is None:
        return

    if text.startswith(("/admin", "/stock", "/addstock", "/clearstock", "/setstock", "/setprice", "/addservice", "/addplan")):
        handle_admin_command(chat_id, text)
        return

    if text.startswith("/setchannel") or get_admin_channel_id() is None:
        set_setting("admin_channel_id", str(chat_id))
        print(f"Bound Admin Channel: {title} ({chat_id})")
        try:
            send_message(
                chat_id,
                f"✅ <b>Admin Channel ချိတ်ဆက်ပြီးပါပြီ!</b>\n\n"
                f"<b>Channel:</b> {html.escape(title)}\n"
                f"<b>Channel ID:</b> <code>{chat_id}</code>\n\n"
                "Customer များ၏ ငွေလွှဲ Screenshot များနှင့် အော်ဒါအသစ်များကို ဤ Channel သို့ ပေးပို့ပါမည်။",
            )
        except Exception as exc:
            print(f"Failed to send channel confirmation: {exc}")


def handle_my_chat_member(update: Dict[str, Any]) -> None:
    chat = update.get("chat", {})
    if chat.get("type") != "channel":
        return
    new_status = update.get("new_chat_member", {}).get("status")
    if new_status != "administrator":
        return
    chat_id = chat.get("id")
    title = chat.get("title") or "Admin Channel"
    if chat_id is None:
        return

    set_setting("admin_channel_id", str(chat_id))
    print(f"Auto-detected Admin Channel: {title} ({chat_id})")
    try:
        send_message(
            chat_id,
            f"✅ <b>Admin Channel ချိတ်ဆက်ပြီးပါပြီ!</b>\n\n"
            f"<b>Channel:</b> {html.escape(title)}\n"
            f"<b>Channel ID:</b> <code>{chat_id}</code>\n\n"
            "Customer များ၏ ငွေလွှဲ Screenshot များနှင့် အော်ဒါအသစ်များကို ဤ Channel သို့ ပေးပို့ပါမည်။",
        )
    except Exception as exc:
        print(f"Failed to send welcome to channel {chat_id}: {exc}")


def run_polling() -> None:
    init_db()
    me = api_call("getMe", timeout=15)
    bot_username = me.get("result", {}).get("username", "unknown")

    # Clear any active webhook so getUpdates polling doesn't fail with 409 Conflict
    api_call("deleteWebhook", {"drop_pending_updates": False}, timeout=15)
    channel_id = get_admin_channel_id()
    if channel_id:
        print(f"Bot @{bot_username} is running (Admin Channel ID: {channel_id})... Press Ctrl+C to stop.")
    else:
        print(
            f"Bot @{bot_username} is running... Add @{bot_username} as Admin to {ADMIN_CHANNEL_LINK} "
            "(or post /setchannel in the channel) to auto-bind Admin Channel ID."
        )

    offset = 0
    while True:
        try:
            updates = api_call(
                "getUpdates",
                {
                    "offset": offset,
                    "timeout": 25,
                    "allowed_updates": ["message", "callback_query", "channel_post", "my_chat_member"],
                },
                timeout=35,
            )
            for update in updates.get("result", []):
                offset = update["update_id"] + 1
                if "message" in update:
                    handle_message(update["message"])
                elif "callback_query" in update:
                    handle_callback(update["callback_query"])
                elif "channel_post" in update:
                    handle_channel_post(update["channel_post"])
                elif "my_chat_member" in update:
                    handle_my_chat_member(update["my_chat_member"])
        except KeyboardInterrupt:
            print("\nBot stopped.")
            break
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            detail = body
            try:
                detail = json.loads(body).get("description", body)
            except Exception:
                pass
            print(f"Polling error: HTTP {exc.code} — {detail}")
            if exc.code == 409:
                print(
                    "Hint: Another instance of this bot is currently polling with the same token. "
                    "Stop the other instance (or revoke the token in @BotFather)."
                )
            try:
                time.sleep(5)
            except KeyboardInterrupt:
                print("\nBot stopped.")
                break
        except Exception as exc:
            print(f"Polling error: {exc}")
            try:
                time.sleep(3)
            except KeyboardInterrupt:
                print("\nBot stopped.")
                break


if __name__ == "__main__":
    run_polling()
