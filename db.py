import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from config import DB_PATH

VPN_CATALOG = [
    {
        "code": "outline_vpn",
        "name": "Outline VPN",
        "emoji": "🔐",
        "description": "မြန်ဆန်တည်ငြိမ်သော Outline VPN ဝန်ဆောင်မှု",
        "plans": [
            {
                "code": "outline_1m_60gb",
                "duration": "၁ လ (1 month)",
                "label": "60GB",
                "description": "Outline VPN — ၁ လစာ 60GB အသုံးပြုခွင့်",
                "price": 3000,
                "stock": 10,
            },
            {
                "code": "outline_1m_110gb",
                "duration": "၁ လ (1 month)",
                "label": "110GB",
                "description": "Outline VPN — ၁ လစာ 110GB အသုံးပြုခွင့်",
                "price": 5000,
                "stock": 10,
            },
        ],
    },
    {
        "code": "express_vpn",
        "name": "Express VPN",
        "emoji": "⚡",
        "description": "လုံခြုံစိတ်ချရသော Express VPN ဝန်ဆောင်မှု",
        "plans": [
            {
                "code": "express_1m_1dev",
                "duration": "၁ လ (1 month)",
                "label": "စက် ၁ လုံးသာ",
                "description": "Express VPN — ၁ လစာ စက် ၁ လုံးသာ (Only 1 device) အသုံးပြုခွင့်",
                "price": 2500,
                "stock": 10,
            },
        ],
    },
    {
        "code": "mytel_plan",
        "name": "Mytel Plan",
        "emoji": "🟠",
        "description": "Mytel ဒေတာနှင့် ဖုန်းခေါ်ဆိုမှု ပက်ကေ့ချ်များ",
        "plans": [
            {
                "code": "mytel_1m_40gb",
                "duration": "၁ လ (1 month)",
                "label": "40GB + 250mins",
                "description": "Mytel Plan — 40GB + 250mins + Anynet 25mins (1 month)",
                "price": 17900,
                "stock": 0,
            },
            {
                "code": "mytel_1m_120gb",
                "duration": "၁ လ (1 month)",
                "label": "120GB",
                "description": "Mytel Plan — 120GB (1 month)",
                "price": 26900,
                "stock": 0,
            },
        ],
    },
    {
        "code": "atom_plan",
        "name": "Atom Plan",
        "emoji": "🔵",
        "description": "Atom ဒေတာ ပက်ကေ့ချ်များ",
        "plans": [
            {
                "code": "atom_1m_24gb",
                "duration": "၁ လ (1 month)",
                "label": "24GB",
                "description": "Atom Plan — 24GB (1 month)",
                "price": 13900,
                "stock": 0,
            },
        ],
    },
    {
        "code": "u9_plan",
        "name": "U9 Plan",
        "emoji": "🟣",
        "description": "U9 ဒေတာ၊ ဂိမ်းနှင့် ဖုန်းခေါ်ဆိုမှု ပက်ကေ့ချ်များ",
        "plans": [
            {
                "code": "u9_30gb_game",
                "duration": "၁ လ (1 month)",
                "label": "30GB (All+Game)",
                "description": "U9 Plan — 30GB (25GB for all + 5GB for MLBB, PUBG)",
                "price": 12900,
                "stock": 0,
            },
            {
                "code": "u9_25gb_combo",
                "duration": "၁ လ (1 month)",
                "label": "25GB (Combo)",
                "description": "U9 Plan — 25GB (20GB for all + 5GB for Telegram, MLBB, PUBG + onnet 6000mins and 6000sms + anynet 50mins and 50sms)",
                "price": 12900,
                "stock": 0,
            },
        ],
    },
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                emoji TEXT NOT NULL DEFAULT '📦',
                description TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS service_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_id INTEGER NOT NULL,
                code TEXT NOT NULL UNIQUE,
                duration TEXT NOT NULL,
                label TEXT NOT NULL,
                description TEXT NOT NULL,
                price INTEGER NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (service_id) REFERENCES services(id)
            )
            """
        )
        # Safe migration for existing databases created before stock was added
        existing_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(service_plans)").fetchall()
        }
        if "stock" not in existing_cols:
            conn.execute(
                "ALTER TABLE service_plans ADD COLUMN stock INTEGER NOT NULL DEFAULT 10"
            )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vpn_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                service_id INTEGER NOT NULL,
                service_name TEXT NOT NULL,
                plan_id INTEGER NOT NULL,
                plan_duration TEXT NOT NULL,
                plan_label TEXT NOT NULL,
                price INTEGER NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                total INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'အတည်ပြုပြီး',
                created_at TEXT NOT NULL,
                FOREIGN KEY (service_id) REFERENCES services(id),
                FOREIGN KEY (plan_id) REFERENCES service_plans(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wallets (
                user_id INTEGER PRIMARY KEY,
                balance INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS topup_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                amount INTEGER NOT NULL,
                payment_method TEXT NOT NULL DEFAULT 'WavePay',
                photo_file_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'စစ်ဆေးနေသည်',
                created_at TEXT NOT NULL,
                reviewed_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stock_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                is_sold INTEGER NOT NULL DEFAULT 0,
                order_id INTEGER,
                added_at TEXT NOT NULL,
                sold_at TEXT,
                FOREIGN KEY (plan_id) REFERENCES service_plans(id)
            )
            """
        )
        # Safe migration for vpn_orders.delivery_content
        order_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(vpn_orders)").fetchall()
        }
        if "delivery_content" not in order_cols:
            conn.execute("ALTER TABLE vpn_orders ADD COLUMN delivery_content TEXT")

        # Upsert catalog so new/updated VPN products and plans are always present
        for svc in VPN_CATALOG:
            conn.execute(
                """
                INSERT INTO services (code, name, emoji, description)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    name = excluded.name,
                    emoji = excluded.emoji,
                    description = excluded.description
                """,
                (svc["code"], svc["name"], svc["emoji"], svc["description"]),
            )
            service_id = conn.execute(
                "SELECT id FROM services WHERE code = ?", (svc["code"],)
            ).fetchone()["id"]

            for plan in svc["plans"]:
                conn.execute(
                    """
                    INSERT INTO service_plans (service_id, code, duration, label, description, price, stock)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(code) DO UPDATE SET
                        service_id = excluded.service_id,
                        duration = excluded.duration,
                        label = excluded.label,
                        description = excluded.description,
                        price = excluded.price
                    """,
                    (
                        service_id,
                        plan["code"],
                        plan["duration"],
                        plan["label"],
                        plan["description"],
                        plan["price"],
                        plan["stock"],
                    ),
                )

        # Sync plan stock counts with real unsold items in stock_items
        for row in conn.execute("SELECT id FROM service_plans").fetchall():
            pid = row["id"]
            real_count = conn.execute(
                "SELECT COUNT(*) FROM stock_items WHERE plan_id = ? AND is_sold = 0",
                (pid,),
            ).fetchone()[0]
            conn.execute(
                "UPDATE service_plans SET stock = ? WHERE id = ?",
                (int(real_count), pid),
            )

        conn.commit()


def list_services() -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, code, name, emoji, description FROM services ORDER BY id ASC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_service(service_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, code, name, emoji, description FROM services WHERE id = ?",
            (service_id,),
        ).fetchone()
        return dict(row) if row else None


def list_service_plans(service_id: int) -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, service_id, code, duration, label, description, price, stock
            FROM service_plans
            WHERE service_id = ?
            ORDER BY price ASC
            """,
            (service_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_plan(plan_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT p.id, p.service_id, p.code, p.duration, p.label, p.description, p.price, p.stock,
                   s.name AS service_name, s.emoji AS service_emoji
            FROM service_plans p
            JOIN services s ON s.id = p.service_id
            WHERE p.id = ?
            """,
            (plan_id,),
        ).fetchone()
        return dict(row) if row else None


def clear_all_orders() -> int:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM vpn_orders")
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'vpn_orders'")
        conn.commit()
        return cursor.rowcount


def create_order(
    user_id: int,
    username: str,
    plan_id: int,
    quantity: int = 1,
) -> tuple[Optional[Dict], Optional[str], Dict]:
    """
    Create an instant-delivery order after checking real stock_items and wallet balance atomically.
    Returns (order, error_code, meta).
    error_code is one of: None, 'not_found', 'out_of_stock', 'insufficient_balance'.
    """
    with get_connection() as conn:
        plan = conn.execute(
            """
            SELECT p.id, p.service_id, p.duration, p.label, p.price, p.stock,
                   s.name AS service_name
            FROM service_plans p
            JOIN services s ON s.id = p.service_id
            WHERE p.id = ?
            """,
            (plan_id,),
        ).fetchone()
        if not plan:
            return None, "not_found", {}

        available_items = conn.execute(
            """
            SELECT id, content
            FROM stock_items
            WHERE plan_id = ? AND is_sold = 0
            ORDER BY id ASC
            LIMIT ?
            """,
            (plan_id, quantity),
        ).fetchall()
        if len(available_items) < quantity:
            conn.execute(
                "UPDATE service_plans SET stock = ? WHERE id = ?",
                (len(available_items), plan_id),
            )
            conn.commit()
            return None, "out_of_stock", {"plan_id": plan_id}

        total = int(plan["price"]) * quantity
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Ensure wallet row exists
        conn.execute(
            """
            INSERT OR IGNORE INTO wallets (user_id, balance, updated_at)
            VALUES (?, 0, ?)
            """,
            (user_id, now),
        )
        wallet_row = conn.execute(
            "SELECT balance FROM wallets WHERE user_id = ?", (user_id,)
        ).fetchone()
        balance = int(wallet_row["balance"]) if wallet_row else 0

        if balance < total:
            conn.commit()
            return (
                None,
                "insufficient_balance",
                {
                    "balance": balance,
                    "required": total,
                    "shortfall": total - balance,
                    "service_name": plan["service_name"],
                    "plan_label": plan["label"],
                    "plan_id": plan_id,
                },
            )

        updated_wallet = conn.execute(
            """
            UPDATE wallets
            SET balance = balance - ?, updated_at = ?
            WHERE user_id = ? AND balance >= ?
            """,
            (total, now, user_id, total),
        )
        if updated_wallet.rowcount == 0:
            conn.rollback()
            return (
                None,
                "insufficient_balance",
                {
                    "balance": balance,
                    "required": total,
                    "shortfall": total - balance,
                    "service_name": plan["service_name"],
                    "plan_label": plan["label"],
                    "plan_id": plan_id,
                },
            )

        delivery_content = "\n".join(item["content"] for item in available_items)

        cursor = conn.execute(
            """
            INSERT INTO vpn_orders (
                user_id, username, service_id, service_name,
                plan_id, plan_duration, plan_label,
                price, quantity, total, status, created_at, delivery_content
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                username,
                plan["service_id"],
                plan["service_name"],
                plan["id"],
                plan["duration"],
                plan["label"],
                plan["price"],
                quantity,
                total,
                "ပေးပို့ပြီး",
                now,
                delivery_content,
            ),
        )
        order_id = cursor.lastrowid

        for item in available_items:
            mark = conn.execute(
                """
                UPDATE stock_items
                SET is_sold = 1, order_id = ?, sold_at = ?
                WHERE id = ? AND is_sold = 0
                """,
                (order_id, now, item["id"]),
            )
            if mark.rowcount == 0:
                conn.rollback()
                return None, "out_of_stock", {"plan_id": plan_id}

        remaining = conn.execute(
            "SELECT COUNT(*) FROM stock_items WHERE plan_id = ? AND is_sold = 0",
            (plan_id,),
        ).fetchone()[0]
        conn.execute(
            "UPDATE service_plans SET stock = ? WHERE id = ?",
            (int(remaining), plan_id),
        )
        conn.commit()

        row = conn.execute("SELECT * FROM vpn_orders WHERE id = ?", (order_id,)).fetchone()
        new_balance = balance - total
        order = dict(row) if row else None
        if order:
            order["new_balance"] = new_balance
        return order, None, {"new_balance": new_balance}


def list_user_orders(user_id: int) -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, username, service_id, service_name,
                   plan_id, plan_duration, plan_label,
                   price, quantity, total, status, created_at, delivery_content
            FROM vpn_orders
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_user_wallet(user_id: int) -> Dict:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT user_id, balance, updated_at FROM wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                "INSERT INTO wallets (user_id, balance, updated_at) VALUES (?, 0, ?)",
                (user_id, now),
            )
            conn.commit()
            return {"user_id": user_id, "balance": 0, "updated_at": now}
        return dict(row)


def get_setting(key: str) -> Optional[str]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None


def set_setting(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        conn.commit()


def get_user_total_spent(user_id: int) -> int:
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COALESCE(SUM(total), 0) FROM vpn_orders WHERE user_id = ?",
            (user_id,),
        ).fetchone()[0]
        return int(total)


def create_topup_request(
    user_id: int,
    username: str,
    amount: int,
    photo_file_id: str,
    payment_method: str = "WavePay",
) -> Dict:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO topup_requests (
                user_id, username, amount, payment_method, photo_file_id, status, created_at
            )
            VALUES (?, ?, ?, ?, ?, 'စစ်ဆေးနေသည်', ?)
            """,
            (user_id, username, int(amount), payment_method, photo_file_id, now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM topup_requests WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return dict(row)


def get_topup_request(request_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM topup_requests WHERE id = ?", (request_id,)
        ).fetchone()
        return dict(row) if row else None


def approve_topup_request(request_id: int) -> Optional[Dict]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        req = conn.execute(
            "SELECT * FROM topup_requests WHERE id = ?", (request_id,)
        ).fetchone()
        if not req or req["status"] != "စစ်ဆေးနေသည်":
            return None

        conn.execute(
            "UPDATE topup_requests SET status = 'အတည်ပြုပြီး', reviewed_at = ? WHERE id = ?",
            (now, request_id),
        )
        conn.execute(
            """
            INSERT INTO wallets (user_id, balance, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                balance = balance + excluded.balance,
                updated_at = excluded.updated_at
            """,
            (req["user_id"], int(req["amount"]), now),
        )
        conn.commit()

        row = conn.execute(
            "SELECT * FROM topup_requests WHERE id = ?", (request_id,)
        ).fetchone()
        wallet = conn.execute(
            "SELECT balance FROM wallets WHERE user_id = ?", (req["user_id"],)
        ).fetchone()
        result = dict(row)
        result["new_balance"] = int(wallet["balance"]) if wallet else int(req["amount"])
        return result


def reject_topup_request(request_id: int) -> Optional[Dict]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        req = conn.execute(
            "SELECT * FROM topup_requests WHERE id = ?", (request_id,)
        ).fetchone()
        if not req or req["status"] != "စစ်ဆေးနေသည်":
            return None

        conn.execute(
            "UPDATE topup_requests SET status = 'ငြင်းပယ်ပြီး', reviewed_at = ? WHERE id = ?",
            (now, request_id),
        )
        conn.commit()

        row = conn.execute(
            "SELECT * FROM topup_requests WHERE id = ?", (request_id,)
        ).fetchone()
        return dict(row)


def get_user_order(user_id: int, order_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, user_id, username, service_id, service_name,
                   plan_id, plan_duration, plan_label,
                   price, quantity, total, status, created_at, delivery_content
            FROM vpn_orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user_id),
        ).fetchone()
        return dict(row) if row else None


def add_stock_items(plan_id: int, items: List[str]) -> Optional[tuple[int, Dict]]:
    """Add real deliverable keys/accounts for a plan and sync stock count."""
    cleaned = [item.strip() for item in items if item.strip()]
    if not cleaned:
        return None
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        plan = conn.execute("SELECT id FROM service_plans WHERE id = ?", (plan_id,)).fetchone()
        if not plan:
            return None
        conn.executemany(
            """
            INSERT INTO stock_items (plan_id, content, is_sold, added_at)
            VALUES (?, ?, 0, ?)
            """,
            [(plan_id, content, now) for content in cleaned],
        )
        real_count = conn.execute(
            "SELECT COUNT(*) FROM stock_items WHERE plan_id = ? AND is_sold = 0",
            (plan_id,),
        ).fetchone()[0]
        conn.execute(
            "UPDATE service_plans SET stock = ? WHERE id = ?",
            (int(real_count), plan_id),
        )
        conn.commit()
    return len(cleaned), get_plan(plan_id)


def clear_unsold_stock(plan_id: int) -> Optional[tuple[int, Dict]]:
    """Remove all unsold stock_items for a plan and set stock to 0."""
    with get_connection() as conn:
        plan = conn.execute("SELECT id FROM service_plans WHERE id = ?", (plan_id,)).fetchone()
        if not plan:
            return None
        cursor = conn.execute(
            "DELETE FROM stock_items WHERE plan_id = ? AND is_sold = 0",
            (plan_id,),
        )
        conn.execute("UPDATE service_plans SET stock = 0 WHERE id = ?", (plan_id,))
        conn.commit()
    return cursor.rowcount, get_plan(plan_id)


# ---------- Admin Catalog Helpers ----------

def list_all_plans() -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.id, p.service_id, p.code, p.duration, p.label, p.description, p.price, p.stock,
                   s.name AS service_name, s.emoji AS service_emoji
            FROM service_plans p
            JOIN services s ON s.id = p.service_id
            ORDER BY p.service_id ASC, p.id ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def set_plan_stock(plan_id: int, stock: int) -> Optional[Dict]:
    stock = max(0, int(stock))
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE service_plans SET stock = ? WHERE id = ?",
            (stock, plan_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            return None
        return get_plan(plan_id)


def adjust_plan_stock(plan_id: int, delta: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT stock FROM service_plans WHERE id = ?", (plan_id,)
        ).fetchone()
        if not row:
            return None
        new_stock = max(0, int(row["stock"]) + int(delta))
        conn.execute(
            "UPDATE service_plans SET stock = ? WHERE id = ?",
            (new_stock, plan_id),
        )
        conn.commit()
        return get_plan(plan_id)


def set_plan_price(plan_id: int, price: int) -> Optional[Dict]:
    price = max(0, int(price))
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE service_plans SET price = ? WHERE id = ?",
            (price, plan_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            return None
        return get_plan(plan_id)


def add_service(name: str, emoji: str = "🔐", description: str = "") -> Dict:
    slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in name).strip("_") or "service"
    code = f"{slug}_{int(datetime.now().timestamp())}"
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO services (code, name, emoji, description)
            VALUES (?, ?, ?, ?)
            """,
            (code, name.strip(), emoji.strip() or "🔐", description.strip() or name.strip()),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM services WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)


def add_plan(
    service_id: int,
    duration: str,
    label: str,
    price: int,
    stock: int = 0,
    description: str = "",
) -> Optional[Dict]:
    svc = get_service(service_id)
    if not svc:
        return None
    slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in f"{svc['name']}_{label}").strip("_") or "plan"
    code = f"{slug}_{int(datetime.now().timestamp())}"
    desc = description.strip() or f"{svc['name']} — {duration} {label}"
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO service_plans (service_id, code, duration, label, description, price, stock)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (service_id, code, duration.strip(), label.strip(), desc, max(0, int(price)), max(0, int(stock))),
        )
        conn.commit()
        return get_plan(cursor.lastrowid)
