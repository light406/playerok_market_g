import hashlib
import random
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from config import settings

_LOCK = threading.RLock()


def _ensure_db_dir() -> Path:
    db_path = Path(settings.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


@contextmanager
def get_conn():
    db_path = _ensure_db_dir()
    with _LOCK:
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _generate_memo(telegram_id: int) -> str:
    digest = hashlib.sha1(f"playerok:{telegram_id}".encode()).hexdigest().upper()
    return f"GM{digest[:7]}"


def _build_seed_gifts() -> list[tuple]:
    # 40 Telegram Gift collections x 13 lots = 520 realistic lots
    # Cheap collections priced 5.10 - 7.40 TON; mid-tier 8 - 45 TON; high-tier 55 - 260 TON; rare grails 580 - 5400 TON
    collections = [
        ("B-Day Candle", 5.10, 6.40, "linear-gradient(135deg, #d48a5b 0%, #8f4e2a 100%)", "#b06a3f", "candle", 10421),
        ("Desk Calendar", 5.20, 6.55, "linear-gradient(135deg, #4b749f 0%, #27476e 100%)", "#375e87", "calendar", 4120),
        ("Candy Cane", 5.25, 6.65, "linear-gradient(135deg, #b85353 0%, #7d2c2c 100%)", "#9b3d3d", "candycane", 12450),
        ("Cookie Heart", 5.35, 6.75, "linear-gradient(135deg, #c46e8f 0%, #823855 100%)", "#a35170", "cookie", 33190),
        ("Ginger Cookie", 5.40, 6.80, "linear-gradient(135deg, #b37a4c 0%, #734725 100%)", "#915e37", "ginger", 22104),
        ("Sleigh Bell", 5.45, 6.85, "linear-gradient(135deg, #c79a44 0%, #825e1e 100%)", "#a37b2f", "bell", 18420),
        ("Party Sparkler", 5.55, 6.95, "linear-gradient(135deg, #7f60b8 0%, #4b317d 100%)", "#644799", "sparkler", 9812),
        ("Jester Hat", 5.60, 7.05, "linear-gradient(135deg, #548c8a 0%, #2b5452 100%)", "#3f6e6c", "jester", 14220),
        ("Star Notepad", 5.70, 7.15, "linear-gradient(135deg, #4d6bb5 0%, #2a407a 100%)", "#3b5496", "notepad", 7721),
        ("Holiday Drink", 5.80, 7.20, "linear-gradient(135deg, #a84e62 0%, #6b2636 100%)", "#87384a", "drink", 15902),
        ("Snow Mittens", 5.85, 7.25, "linear-gradient(135deg, #4f8fb8 0%, #295978 100%)", "#3b7296", "mittens", 8410),
        ("Lunar Snake", 5.91, 7.10, "linear-gradient(135deg, #c97a5b 0%, #8e4c36 100%)", "#a95d42", "snake_gold", 36270),
        ("Lol Pop", 5.93, 7.20, "linear-gradient(135deg, #9865c4 0%, #5c3386 100%)", "#7a4ca5", "lolpop", 165425),
        ("Big Year", 5.95, 7.30, "linear-gradient(135deg, #749852 0%, #44622a 100%)", "#5b7d3d", "bigyear", 71531),
        ("Whip Cupcake", 6.05, 7.40, "linear-gradient(135deg, #ba6e9c 0%, #783a60 100%)", "#99527d", "cupcake", 11205),
        ("Spiced Wine", 6.15, 7.50, "linear-gradient(135deg, #8f4141 0%, #571e1e 100%)", "#702d2d", "wine", 6432),
        ("Homemade Cake", 6.40, 8.10, "linear-gradient(135deg, #c78b59 0%, #8a562c 100%)", "#a96e3f", "cake", 8830),
        ("Easter Egg", 6.90, 8.80, "linear-gradient(135deg, #a678b5 0%, #6d417d 100%)", "#875a99", "egg", 1502),
        ("Pet Snake", 7.20, 9.40, "linear-gradient(135deg, #5c9963 0%, #325e37 100%)", "#467a4c", "petsnake", 19032),
        ("Tama Gadget", 8.80, 11.50, "linear-gradient(135deg, #6280c4 0%, #354c82 100%)", "#4a64a1", "tama", 5210),
        ("Jelly Bunny", 10.50, 14.20, "linear-gradient(135deg, #d16b98 0%, #8c395f 100%)", "#ad4f7a", "bunny", 5412),
        ("Record Player", 12.80, 16.50, "linear-gradient(135deg, #695449 0%, #3b2d26 100%)", "#524036", "record", 3920),
        ("Top Hat", 15.20, 19.80, "linear-gradient(135deg, #3c4252 0%, #1d212b 100%)", "#2c313f", "tophat", 3210),
        ("Witch Hat", 17.50, 22.40, "linear-gradient(135deg, #5d477a 0%, #34234a 100%)", "#483463", "witchhat", 7190),
        ("Toy Bear", 20.00, 26.00, "linear-gradient(135deg, #a87b56 0%, #6b492e 100%)", "#876040", "bear", 4812),
        ("Spy Agaric", 23.00, 29.50, "linear-gradient(135deg, #b84a4a 0%, #782525 100%)", "#983636", "agaric", 2150),
        ("Evil Eye", 29.00, 37.00, "linear-gradient(135deg, #3a6ea5 0%, #1d4066 100%)", "#2b5685", "evileye", 3104),
        ("Crystal Ball", 36.00, 46.00, "linear-gradient(135deg, #4f63b8 0%, #2b3878 100%)", "#3c4d96", "crystal", 1904),
        ("Vintage Cigar", 52.00, 68.00, "linear-gradient(135deg, #876445 0%, #523822 100%)", "#6d4e32", "cigar", 4110),
        ("Signet Ring", 78.00, 96.00, "linear-gradient(135deg, #b39246 0%, #755b1e 100%)", "#947630", "ring", 1122),
        ("Scared Cat", 115.00, 145.00, "linear-gradient(135deg, #4b5d67 0%, #28343b 100%)", "#384750", "cat", 754),
        ("Diamond Ring", 175.00, 215.00, "linear-gradient(135deg, #4b89ac 0%, #265470 100%)", "#386e8f", "diamond", 612),
        ("Astral Shard", 240.00, 295.00, "linear-gradient(135deg, #6441a5 0%, #381f66 100%)", "#4e2f85", "shard", 318),
        ("Precious Peach", 420.00, 510.00, "linear-gradient(135deg, #d17c62 0%, #8a432d 100%)", "#ad5e45", "peach", 290),
        ("Sakura Flower", 620.00, 760.00, "linear-gradient(135deg, #333538 0%, #1c1d1f 100%)", "#28292c", "sakura", 49643),
        ("Algorithm Cup", 820.00, 990.00, "linear-gradient(135deg, #8c8a83 0%, #5b5954 100%)", "#73716b", "cup", 64),
        ("Low Rider", 920.00, 1120.00, "linear-gradient(135deg, #6d3d4a 0%, #44212b 100%)", "#572f3a", "lowrider", 16593),
        ("Loot Bag", 1350.00, 1650.00, "linear-gradient(135deg, #7f7b72 0%, #524f49 100%)", "#68645d", "lootbag", 5888),
        ("Durov's Cap", 1780.00, 2150.00, "linear-gradient(135deg, #655ee0 0%, #3d36a3 100%)", "#5049c2", "cap", 1896),
        ("Plush Pepe", 4600.00, 5600.00, "linear-gradient(135deg, #4f7b82 0%, #2b4a50 100%)", "#3b6168", "pepe", 934),
    ]

    rng = random.Random(20261205)
    rows: list[tuple] = []
    # Add exact featured top-4 first
    rows.append(("Lunar Snake", 36270, "Lunar Snake", 5.91, "linear-gradient(135deg, #c97a5b 0%, #8e4c36 100%)", "#a95d42", "snake_gold", 0, "listed"))
    rows.append(("Lunar Snake", 82893, "Lunar Snake", 5.91, "linear-gradient(135deg, #52a49c 0%, #2a6864 100%)", "#3c857e", "snake_purple", 0, "listed"))
    rows.append(("Lol Pop", 165425, "Lol Pop", 5.93, "linear-gradient(135deg, #9865c4 0%, #5c3386 100%)", "#7a4ca5", "lolpop", 0, "listed"))
    rows.append(("Big Year", 71531, "Big Year", 5.95, "linear-gradient(135deg, #749852 0%, #44622a 100%)", "#5b7d3d", "bigyear", 0, "listed"))

    for name, min_p, max_p, grad, pat, icon, base_num in collections:
        for i in range(13):
            num = base_num if i == 0 else rng.randint(100, 180000)
            price = min_p if i == 0 else round(rng.uniform(min_p, max_p), 2)
            rows.append((name, num, name, price, grad, pat, icon, 0, "listed"))

    return rows


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                first_name TEXT DEFAULT 'User',
                photo_url TEXT DEFAULT '',
                ton_balance REAL DEFAULT 0.0,
                rub_balance REAL DEFAULT 0.0,
                bought_count INTEGER DEFAULT 0,
                sold_count INTEGER DEFAULT 0,
                turnover_ton REAL DEFAULT 0.0,
                deposit_memo TEXT UNIQUE,
                language TEXT DEFAULT 'ru',
                display_currency TEXT DEFAULT 'TON',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS gifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                number INTEGER NOT NULL,
                collection TEXT NOT NULL,
                price_ton REAL NOT NULL DEFAULT 0.0,
                bg_gradient TEXT NOT NULL,
                pattern_color TEXT NOT NULL,
                icon_type TEXT NOT NULL,
                owner_id INTEGER,
                status TEXT NOT NULL DEFAULT 'listed',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER NOT NULL,
                gift_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, gift_id),
                FOREIGN KEY (user_id) REFERENCES users(telegram_id) ON DELETE CASCADE,
                FOREIGN KEY (gift_id) REFERENCES gifts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS offers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL,
                receiver_id INTEGER DEFAULT 0,
                receiver_username TEXT DEFAULT '',
                gift_id INTEGER,
                nft_link TEXT DEFAULT '',
                gift_title TEXT NOT NULL DEFAULT '',
                amount_ton REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sender_id) REFERENCES users(telegram_id)
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                tx_type TEXT NOT NULL,
                amount_ton REAL DEFAULT 0.0,
                amount_rub REAL DEFAULT 0.0,
                amount_stars INTEGER DEFAULT 0,
                title TEXT NOT NULL,
                subtitle TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'completed',
                external_ref TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(telegram_id)
            );

            CREATE TABLE IF NOT EXISTS top_deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                gift_name TEXT NOT NULL,
                gift_number INTEGER NOT NULL,
                icon_type TEXT NOT NULL,
                bg_gradient TEXT NOT NULL,
                buyer_name TEXT NOT NULL,
                deal_date TEXT NOT NULL,
                price_ton REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS top_buyers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                buyer_name TEXT NOT NULL,
                purchases_count INTEGER NOT NULL,
                total_ton REAL NOT NULL
            );
            """
        )

        offer_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(offers)").fetchall()
        }
        if "nft_link" not in offer_cols:
            conn.execute("ALTER TABLE offers ADD COLUMN nft_link TEXT DEFAULT ''")
        if "gift_title" not in offer_cols:
            conn.execute("ALTER TABLE offers ADD COLUMN gift_title TEXT DEFAULT ''")
        if "receiver_username" not in offer_cols:
            conn.execute("ALTER TABLE offers ADD COLUMN receiver_username TEXT DEFAULT ''")

        existing_gifts = conn.execute("SELECT COUNT(*) FROM gifts").fetchone()[0]
        if existing_gifts == 0:
            conn.executemany(
                """
                INSERT INTO gifts (name, number, collection, price_ton, bg_gradient, pattern_color, icon_type, owner_id, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _build_seed_gifts(),
            )

        existing_deals = conn.execute("SELECT COUNT(*) FROM top_deals").fetchone()[0]
        if existing_deals == 0:
            seed_deals = [
                ("Plush Pepe", 934, "pepe", "linear-gradient(135deg, #577b82 0%, #334e54 100%)", "moonrider60", "21.10.2026", 9999),
                ("Plush Pepe", 1848, "pepe_orange", "linear-gradient(135deg, #4c5fd6 0%, #2b3896 100%)", "Alex", "09.10.2026", 9999),
                ("Sakura Flower", 49643, "sakura", "linear-gradient(135deg, #272729 0%, #171719 100%)", "Kai Л.", "10.09.2026", 6753),
                ("Low Rider", 16593, "lowrider", "linear-gradient(135deg, #5d3640 0%, #3b1e25 100%)", "Liam C.", "07.10.2026", 6666),
                ("Durov's Cap", 1896, "cap", "linear-gradient(135deg, #625de3 0%, #3d37a8 100%)", "nightowl7", "03.11.2026", 5999),
                ("Loot Bag", 5888, "lootbag", "linear-gradient(135deg, #77746d 0%, #4e4c47 100%)", "Никита", "23.09.2026", 5888),
                ("Algorithm Cup", 64, "cup", "linear-gradient(135deg, #8b8982 0%, #5a5853 100%)", "quietstorm67", "15.09.2026", 5000),
            ]
            conn.executemany(
                """
                INSERT INTO top_deals (gift_name, gift_number, icon_type, bg_gradient, buyer_name, deal_date, price_ton)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                seed_deals,
            )

        existing_buyers = conn.execute("SELECT COUNT(*) FROM top_buyers").fetchone()[0]
        if existing_buyers == 0:
            seed_buyers = [
                ("Артём Р.", 75, 53582),
                ("Даша", 75, 40745),
                ("Марк", 52, 39089),
                ("Ivan P.", 32, 38133),
                ("Соня К.", 39, 36188),
                ("Тимур Р.", 26, 29478),
                ("Артём К.", 22, 29354),
                ("Марк В.", 36, 28406),
            ]
            conn.executemany(
                """
                INSERT INTO top_buyers (buyer_name, purchases_count, total_ton)
                VALUES (?, ?, ?)
                """,
                seed_buyers,
            )


def upsert_user(
    telegram_id: int,
    username: str = "",
    first_name: str = "User",
    photo_url: str = "",
) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        if row is None:
            memo = _generate_memo(telegram_id)
            conn.execute(
                """
                INSERT INTO users (telegram_id, username, first_name, photo_url, deposit_memo)
                VALUES (?, ?, ?, ?, ?)
                """,
                (telegram_id, username, first_name, photo_url, memo),
            )
        else:
            conn.execute(
                """
                UPDATE users
                SET username = CASE WHEN ? != '' THEN ? ELSE username END,
                    first_name = CASE WHEN ? != '' THEN ? ELSE first_name END,
                    photo_url = CASE WHEN ? != '' THEN ? ELSE photo_url END
                WHERE telegram_id = ?
                """,
                (username, username, first_name, first_name, photo_url, photo_url, telegram_id),
            )
        updated = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        return dict(updated)


def get_user(telegram_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        return dict(row) if row else None


def record_transaction(
    conn: sqlite3.Connection,
    user_id: int,
    tx_type: str,
    title: str,
    subtitle: str = "",
    amount_ton: float = 0.0,
    amount_rub: float = 0.0,
    amount_stars: int = 0,
    status: str = "completed",
    external_ref: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO transactions (
            user_id, tx_type, amount_ton, amount_rub, amount_stars, title, subtitle, status, external_ref
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, tx_type, amount_ton, amount_rub, amount_stars, title, subtitle, status, external_ref),
    )


def credit_user_ton(
    telegram_id: int,
    amount_ton: float,
    tx_type: str,
    title: str,
    subtitle: str = "",
    amount_stars: int = 0,
    external_ref: str = "",
) -> bool:
    with get_conn() as conn:
        if external_ref:
            dup = conn.execute(
                "SELECT id FROM transactions WHERE external_ref = ?", (external_ref,)
            ).fetchone()
            if dup:
                return False
        user = conn.execute(
            "SELECT telegram_id FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        if not user:
            return False
        conn.execute(
            "UPDATE users SET ton_balance = ROUND(ton_balance + ?, 4) WHERE telegram_id = ?",
            (amount_ton, telegram_id),
        )
        record_transaction(
            conn,
            user_id=telegram_id,
            tx_type=tx_type,
            title=title,
            subtitle=subtitle,
            amount_ton=amount_ton,
            amount_stars=amount_stars,
            external_ref=external_ref,
        )
        return True


def admin_adjust_balance(
    target_user_id: int,
    amount: float,
    admin_id: int,
    currency: str = "TON",
) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (target_user_id,)
        ).fetchone()
        if row is None:
            memo = _generate_memo(target_user_id)
            conn.execute(
                "INSERT INTO users (telegram_id, first_name, deposit_memo) VALUES (?, ?, ?)",
                (target_user_id, f"User {target_user_id}", memo),
            )
            current_bal = 0.0
        else:
            current_bal = float(row["ton_balance"])

        if currency.upper() == "STARS":
            delta_ton = round(amount / settings.STARS_PER_TON, 4)
            label_unit = f"{amount:+g} ★ ({delta_ton:+g} TON)"
            stars_val = int(round(amount))
        else:
            delta_ton = round(amount, 4)
            label_unit = f"{delta_ton:+g} TON"
            stars_val = 0

        new_bal = max(0.0, round(current_bal + delta_ton, 4))
        conn.execute(
            "UPDATE users SET ton_balance = ? WHERE telegram_id = ?",
            (new_bal, target_user_id),
        )
        action_label = "Начисление" if delta_ton >= 0 else "Списание"
        record_transaction(
            conn,
            user_id=target_user_id,
            tx_type="admin_adjust",
            title=f"{action_label} администратором ({label_unit})",
            subtitle=f"Admin ID {admin_id}",
            amount_ton=delta_ton,
            amount_stars=stars_val,
        )
        updated = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (target_user_id,)
        ).fetchone()
        return dict(updated)
