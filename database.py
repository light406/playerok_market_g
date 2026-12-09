import hashlib
import json
import random
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from config import settings

_LOCK = threading.RLock()


def _is_postgres() -> bool:
    return settings.DATABASE_URL.startswith(("postgres://", "postgresql://"))


def _ensure_db_dir() -> Path:
    db_path = Path(settings.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


class _CursorWrapper:
    def __init__(self, cur, is_pg: bool):
        self._cur = cur
        self._is_pg = is_pg

    @property
    def lastrowid(self) -> int:
        return getattr(self._cur, "lastrowid", 0) or 0

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


class _ConnWrapper:
    def __init__(self, raw_conn, is_pg: bool):
        self._conn = raw_conn
        self._is_pg = is_pg

    def _adapt_sql(self, sql: str) -> str:
        if not self._is_pg:
            return sql
        return sql.replace("?", "%s")

    def execute(self, sql: str, params: tuple | list = ()) -> _CursorWrapper:
        adapted = self._adapt_sql(sql)
        if self._is_pg:
            cur = self._conn.cursor()
            cur.execute(adapted, params)
            return _CursorWrapper(cur, True)
        cur = self._conn.execute(adapted, params)
        return _CursorWrapper(cur, False)

    def executemany(self, sql: str, seq_of_params) -> None:
        adapted = self._adapt_sql(sql)
        if self._is_pg:
            cur = self._conn.cursor()
            cur.executemany(adapted, seq_of_params)
        else:
            self._conn.executemany(adapted, seq_of_params)

    def executescript(self, script: str) -> None:
        if self._is_pg:
            cur = self._conn.cursor()
            cur.execute(script)
        else:
            self._conn.executescript(script)


@contextmanager
def get_conn():
    if _is_postgres():
        import psycopg2
        import psycopg2.extras

        url = settings.DATABASE_URL
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        with _LOCK:
            raw = psycopg2.connect(url, cursor_factory=psycopg2.extras.RealDictCursor)
            try:
                yield _ConnWrapper(raw, True)
                raw.commit()
            except Exception:
                raw.rollback()
                raise
            finally:
                raw.close()
    else:
        db_path = _ensure_db_dir()
        with _LOCK:
            raw = sqlite3.connect(str(db_path), check_same_thread=False)
            raw.row_factory = sqlite3.Row
            raw.execute("PRAGMA foreign_keys = ON;")
            try:
                yield _ConnWrapper(raw, False)
                raw.commit()
            except Exception:
                raw.rollback()
                raise
            finally:
                raw.close()


def _generate_memo(telegram_id: int) -> str:
    digest = hashlib.sha1(f"playerok:{telegram_id}".encode()).hexdigest().upper()
    return f"GM{digest[:7]}"


def _build_seed_gifts() -> list[tuple]:
    # (name, min_p, max_p, grad, pat, icon, base_num, max_supply)
    collections = [
        ("B-Day Candle", 7.10, 8.90, "linear-gradient(135deg, #d48a5b 0%, #8f4e2a 100%)", "#b06a3f", "candle", 10421, 90000),
        ("Desk Calendar", 7.20, 9.10, "linear-gradient(135deg, #4b749f 0%, #27476e 100%)", "#375e87", "calendar", 4120, 90000),
        ("Candy Cane", 7.30, 9.20, "linear-gradient(135deg, #b85353 0%, #7d2c2c 100%)", "#9b3d3d", "candycane", 12450, 90000),
        ("Cookie Heart", 7.40, 9.30, "linear-gradient(135deg, #c46e8f 0%, #823855 100%)", "#a35170", "cookie", 33190, 80000),
        ("Ginger Cookie", 7.50, 9.40, "linear-gradient(135deg, #b37a4c 0%, #734725 100%)", "#915e37", "ginger", 22104, 70000),
        ("Sleigh Bell", 7.60, 9.50, "linear-gradient(135deg, #c79a44 0%, #825e1e 100%)", "#a37b2f", "bell", 18420, 40000),
        ("Party Sparkler", 7.70, 9.60, "linear-gradient(135deg, #7f60b8 0%, #4b317d 100%)", "#644799", "sparkler", 9812, 60000),
        ("Jester Hat", 7.80, 9.70, "linear-gradient(135deg, #548c8a 0%, #2b5452 100%)", "#3f6e6c", "jester", 14220, 50000),
        ("Star Notepad", 7.90, 9.80, "linear-gradient(135deg, #4d6bb5 0%, #2a407a 100%)", "#3b5496", "notepad", 7721, 30000),
        ("Holiday Drink", 8.00, 9.85, "linear-gradient(135deg, #a84e62 0%, #6b2636 100%)", "#87384a", "drink", 15902, 40000),
        ("Snow Mittens", 8.10, 9.90, "linear-gradient(135deg, #4f8fb8 0%, #295978 100%)", "#3b7296", "mittens", 8410, 30000),
        ("Lunar Snake", 7.20, 9.40, "linear-gradient(135deg, #c97a5b 0%, #8e4c36 100%)", "#a95d42", "snake_gold", 36270, 100000),
        ("Lol Pop", 7.45, 9.60, "linear-gradient(135deg, #9865c4 0%, #5c3386 100%)", "#7a4ca5", "lolpop", 165425, 170000),
        ("Big Year", 7.80, 9.90, "linear-gradient(135deg, #749852 0%, #44622a 100%)", "#5b7d3d", "bigyear", 71531, 80000),
        ("Whip Cupcake", 8.20, 9.95, "linear-gradient(135deg, #ba6e9c 0%, #783a60 100%)", "#99527d", "cupcake", 11205, 60000),
        ("Spiced Wine", 8.40, 10.10, "linear-gradient(135deg, #8f4141 0%, #571e1e 100%)", "#702d2d", "wine", 6432, 40000),
        ("Homemade Cake", 8.60, 10.30, "linear-gradient(135deg, #c78b59 0%, #8a562c 100%)", "#a96e3f", "cake", 8830, 80000),
        ("Easter Egg", 8.90, 10.60, "linear-gradient(135deg, #a678b5 0%, #6d417d 100%)", "#875a99", "egg", 1502, 60000),
        ("Pet Snake", 9.20, 11.20, "linear-gradient(135deg, #5c9963 0%, #325e37 100%)", "#467a4c", "petsnake", 19032, 60000),
        ("Tama Gadget", 8.80, 11.50, "linear-gradient(135deg, #6280c4 0%, #354c82 100%)", "#4a64a1", "tama", 5210, 35000),
        ("Jelly Bunny", 10.50, 14.20, "linear-gradient(135deg, #d16b98 0%, #8c395f 100%)", "#ad4f7a", "bunny", 5412, 35000),
        ("Record Player", 12.80, 16.50, "linear-gradient(135deg, #695449 0%, #3b2d26 100%)", "#524036", "record", 3920, 20000),
        ("Top Hat", 15.20, 19.80, "linear-gradient(135deg, #3c4252 0%, #1d212b 100%)", "#2c313f", "tophat", 3210, 20000),
        ("Witch Hat", 17.50, 22.40, "linear-gradient(135deg, #5d477a 0%, #34234a 100%)", "#483463", "witchhat", 7190, 35000),
        ("Toy Bear", 20.00, 26.00, "linear-gradient(135deg, #a87b56 0%, #6b492e 100%)", "#876040", "bear", 4812, 25000),
        ("Spy Agaric", 23.00, 29.50, "linear-gradient(135deg, #b84a4a 0%, #782525 100%)", "#983636", "agaric", 2150, 25000),
        ("Evil Eye", 29.00, 37.00, "linear-gradient(135deg, #3a6ea5 0%, #1d4066 100%)", "#2b5685", "evileye", 3104, 25000),
        ("Crystal Ball", 36.00, 46.00, "linear-gradient(135deg, #4f63b8 0%, #2b3878 100%)", "#3c4d96", "crystal", 1904, 15000),
        ("Vintage Cigar", 52.00, 68.00, "linear-gradient(135deg, #876445 0%, #523822 100%)", "#6d4e32", "cigar", 4110, 15000),
        ("Signet Ring", 78.00, 96.00, "linear-gradient(135deg, #b39246 0%, #755b1e 100%)", "#947630", "ring", 1122, 10000),
        ("Scared Cat", 115.00, 145.00, "linear-gradient(135deg, #4b5d67 0%, #28343b 100%)", "#384750", "cat", 754, 12000),
        ("Diamond Ring", 175.00, 215.00, "linear-gradient(135deg, #4b89ac 0%, #265470 100%)", "#386e8f", "diamond", 612, 12000),
        ("Astral Shard", 240.00, 295.00, "linear-gradient(135deg, #6441a5 0%, #381f66 100%)", "#4e2f85", "shard", 318, 4500),
        ("Precious Peach", 420.00, 510.00, "linear-gradient(135deg, #d17c62 0%, #8a432d 100%)", "#ad5e45", "peach", 290, 2500),
        ("Sakura Flower", 620.00, 760.00, "linear-gradient(135deg, #333538 0%, #1c1d1f 100%)", "#28292c", "sakura", 49643, 55000),
        ("Algorithm Cup", 820.00, 990.00, "linear-gradient(135deg, #8c8a83 0%, #5b5954 100%)", "#73716b", "cup", 64, 400),
        ("Low Rider", 920.00, 1120.00, "linear-gradient(135deg, #6d3d4a 0%, #44212b 100%)", "#572f3a", "lowrider", 16593, 20000),
        ("Loot Bag", 1350.00, 1650.00, "linear-gradient(135deg, #7f7b72 0%, #524f49 100%)", "#68645d", "lootbag", 5888, 10000),
        ("Durov's Cap", 1780.00, 2150.00, "linear-gradient(135deg, #655ee0 0%, #3d36a3 100%)", "#5049c2", "cap", 1896, 3800),
        ("Plush Pepe", 4600.00, 5600.00, "linear-gradient(135deg, #4f7b82 0%, #2b4a50 100%)", "#3b6168", "pepe", 934, 2400),
    ]

    rng = random.Random(20261205)
    rows: list[tuple] = [
        ("Lunar Snake", 36270, "Lunar Snake", 7.20, "linear-gradient(135deg, #c97a5b 0%, #8e4c36 100%)", "#a95d42", "snake_gold", 0, "listed"),
        ("Lunar Snake", 82893, "Lunar Snake", 7.20, "linear-gradient(135deg, #52a49c 0%, #2a6864 100%)", "#3c857e", "snake_purple", 0, "listed"),
        ("Lol Pop", 165425, "Lol Pop", 7.45, "linear-gradient(135deg, #9865c4 0%, #5c3386 100%)", "#7a4ca5", "lolpop", 0, "listed"),
        ("Big Year", 71531, "Big Year", 7.80, "linear-gradient(135deg, #749852 0%, #44622a 100%)", "#5b7d3d", "bigyear", 0, "listed"),
    ]

    for name, min_p, max_p, grad, pat, icon, base_num, max_sup in collections:
        for i in range(13):
            num = base_num if i == 0 else rng.randint(1, max_sup)
            price = min_p if i == 0 else round(rng.uniform(min_p, max_p), 2)
            rows.append((name, num, name, price, grad, pat, icon, 0, "listed"))

    return rows


def init_db() -> None:
    is_pg = _is_postgres()
    pk_auto = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    big_int = "BIGINT" if is_pg else "INTEGER"

    with get_conn() as conn:
        conn.executescript(
            f"""
            CREATE TABLE IF NOT EXISTS users (
                telegram_id {big_int} PRIMARY KEY,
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
                id {pk_auto},
                name TEXT NOT NULL,
                number INTEGER NOT NULL,
                collection TEXT NOT NULL,
                price_ton REAL NOT NULL DEFAULT 0.0,
                bg_gradient TEXT NOT NULL,
                pattern_color TEXT NOT NULL,
                icon_type TEXT NOT NULL,
                owner_id {big_int} DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'listed',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS favorites (
                user_id {big_int} NOT NULL,
                gift_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, gift_id)
            );

            CREATE TABLE IF NOT EXISTS offers (
                id {pk_auto},
                sender_id {big_int} NOT NULL,
                receiver_id {big_int} DEFAULT 0,
                receiver_username TEXT DEFAULT '',
                gift_id INTEGER,
                nft_link TEXT DEFAULT '',
                gift_title TEXT NOT NULL DEFAULT '',
                amount_ton REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id {pk_auto},
                user_id {big_int} NOT NULL,
                tx_type TEXT NOT NULL,
                amount_ton REAL DEFAULT 0.0,
                amount_rub REAL DEFAULT 0.0,
                amount_stars INTEGER DEFAULT 0,
                title TEXT NOT NULL,
                subtitle TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'completed',
                external_ref TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS top_deals (
                id {pk_auto},
                gift_name TEXT NOT NULL,
                gift_number INTEGER NOT NULL,
                icon_type TEXT NOT NULL,
                bg_gradient TEXT NOT NULL,
                buyer_name TEXT NOT NULL,
                deal_date TEXT NOT NULL,
                price_ton REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS top_buyers (
                id {pk_auto},
                buyer_name TEXT NOT NULL,
                purchases_count INTEGER NOT NULL,
                total_ton REAL NOT NULL
            );
            """
        )

        if not is_pg:
            offer_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(offers)").fetchall()
            }
            if "nft_link" not in offer_cols:
                conn.execute("ALTER TABLE offers ADD COLUMN nft_link TEXT DEFAULT ''")
            if "gift_title" not in offer_cols:
                conn.execute("ALTER TABLE offers ADD COLUMN gift_title TEXT DEFAULT ''")
            if "receiver_username" not in offer_cols:
                conn.execute("ALTER TABLE offers ADD COLUMN receiver_username TEXT DEFAULT ''")

        row_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM gifts").fetchone()
        existing_gifts = row_cnt["cnt"] if isinstance(row_cnt, dict) else row_cnt[0]
        if existing_gifts == 0:
            conn.executemany(
                """
                INSERT INTO gifts (name, number, collection, price_ton, bg_gradient, pattern_color, icon_type, owner_id, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _build_seed_gifts(),
            )

        deal_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM top_deals").fetchone()
        existing_deals = deal_cnt["cnt"] if isinstance(deal_cnt, dict) else deal_cnt[0]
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

        buyer_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM top_buyers").fetchone()
        existing_buyers = buyer_cnt["cnt"] if isinstance(buyer_cnt, dict) else buyer_cnt[0]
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


def toggle_favorite(user_id: int, gift_id: int) -> bool:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND gift_id = ?",
            (user_id, gift_id),
        ).fetchone()
        if existing:
            conn.execute(
                "DELETE FROM favorites WHERE user_id = ? AND gift_id = ?",
                (user_id, gift_id),
            )
            return False
        if _is_postgres():
            conn.execute(
                "INSERT INTO favorites (user_id, gift_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (user_id, gift_id),
            )
        else:
            conn.execute(
                "INSERT OR IGNORE INTO favorites (user_id, gift_id) VALUES (?, ?)",
                (user_id, gift_id),
            )
        return True


def record_transaction(
    conn: _ConnWrapper,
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
            "UPDATE users SET ton_balance = ROUND(CAST(ton_balance + ? AS NUMERIC), 4) WHERE telegram_id = ?"
            if _is_postgres()
            else "UPDATE users SET ton_balance = ROUND(ton_balance + ?, 4) WHERE telegram_id = ?",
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


def export_backup_json() -> str:
    with get_conn() as conn:
        users = [dict(r) for r in conn.execute("SELECT * FROM users").fetchall()]
        gifts = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM gifts WHERE owner_id > 0"
            ).fetchall()
        ]
        offers = [dict(r) for r in conn.execute("SELECT * FROM offers").fetchall()]
        transactions = [dict(r) for r in conn.execute("SELECT * FROM transactions").fetchall()]
        favorites = [dict(r) for r in conn.execute("SELECT * FROM favorites").fetchall()]
    return json.dumps(
        {
            "version": 2,
            "users": users,
            "gifts": gifts,
            "offers": offers,
            "transactions": transactions,
            "favorites": favorites,
        },
        ensure_ascii=False,
        indent=2,
        default=str,
    )


def import_backup_json(raw_json: str) -> dict[str, int]:
    data = json.loads(raw_json)
    users = data.get("users", [])
    gifts = data.get("gifts", [])
    offers = data.get("offers", [])
    transactions = data.get("transactions", [])
    favorites = data.get("favorites", [])

    restored_users = 0
    restored_gifts = 0
    restored_offers = 0
    restored_tx = 0

    with get_conn() as conn:
        for u in users:
            tid = int(u["telegram_id"])
            existing = conn.execute(
                "SELECT telegram_id FROM users WHERE telegram_id = ?", (tid,)
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE users
                    SET username = ?, first_name = ?, photo_url = ?,
                        ton_balance = ?, rub_balance = ?, bought_count = ?, sold_count = ?, turnover_ton = ?,
                        language = ?, display_currency = ?
                    WHERE telegram_id = ?
                    """,
                    (
                        u.get("username", ""),
                        u.get("first_name", "User"),
                        u.get("photo_url", ""),
                        float(u.get("ton_balance", 0)),
                        float(u.get("rub_balance", 0)),
                        int(u.get("bought_count", 0)),
                        int(u.get("sold_count", 0)),
                        float(u.get("turnover_ton", 0)),
                        u.get("language", "ru"),
                        u.get("display_currency", "TON"),
                        tid,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO users (
                        telegram_id, username, first_name, photo_url,
                        ton_balance, rub_balance, bought_count, sold_count, turnover_ton,
                        deposit_memo, language, display_currency
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tid,
                        u.get("username", ""),
                        u.get("first_name", "User"),
                        u.get("photo_url", ""),
                        float(u.get("ton_balance", 0)),
                        float(u.get("rub_balance", 0)),
                        int(u.get("bought_count", 0)),
                        int(u.get("sold_count", 0)),
                        float(u.get("turnover_ton", 0)),
                        u.get("deposit_memo") or _generate_memo(tid),
                        u.get("language", "ru"),
                        u.get("display_currency", "TON"),
                    ),
                )
            restored_users += 1

        for g in gifts:
            g_name = g.get("name")
            g_num = int(g.get("number", 1))
            g_owner = int(g.get("owner_id", 0))
            if not g_name or g_owner <= 0:
                continue
            existing_g = conn.execute(
                "SELECT id FROM gifts WHERE name = ? AND number = ? AND owner_id = ?",
                (g_name, g_num, g_owner),
            ).fetchone()
            if existing_g:
                conn.execute(
                    "UPDATE gifts SET price_ton = ?, status = ? WHERE id = ?",
                    (float(g.get("price_ton", 0.0)), g.get("status", "inventory"), existing_g["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO gifts (
                        name, number, collection, price_ton, bg_gradient, pattern_color, icon_type, owner_id, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        g_name,
                        g_num,
                        g.get("collection", g_name),
                        float(g.get("price_ton", 0.0)),
                        g.get("bg_gradient", "linear-gradient(135deg, #2563EB 0%, #38BDF8 100%)"),
                        g.get("pattern_color", "#93C5FD"),
                        g.get("icon_type", "pepe"),
                        g_owner,
                        g.get("status", "inventory"),
                    ),
                )
            restored_gifts += 1

        existing_tx_count = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        if existing_tx_count == 0:
            for t in transactions:
                conn.execute(
                    """
                    INSERT INTO transactions (user_id, tx_type, amount, currency, details, external_hash)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(t["user_id"]),
                        t.get("tx_type", "info"),
                        float(t.get("amount", 0)),
                        t.get("currency", "TON"),
                        t.get("details", ""),
                        t.get("external_hash"),
                    ),
                )
                restored_tx += 1

        existing_offers_count = conn.execute("SELECT COUNT(*) AS c FROM offers").fetchone()["c"]
        if existing_offers_count == 0:
            for o in offers:
                conn.execute(
                    """
                    INSERT INTO offers (sender_id, receiver_username, gift_id, gift_title, amount_ton, status)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(o["sender_id"]),
                        o.get("receiver_username", ""),
                        o.get("gift_id"),
                        o.get("gift_title", ""),
                        float(o.get("amount_ton", 0)),
                        o.get("status", "pending"),
                    ),
                )
                restored_offers += 1

        for fv in favorites:
            try:
                conn.execute(
                    "INSERT INTO favorites (user_id, gift_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
                    (int(fv["user_id"]), int(fv["gift_id"])),
                )
            except Exception:
                pass

    return {
        "users": restored_users,
        "gifts": restored_gifts,
        "offers": restored_offers,
        "transactions": restored_tx,
    }


def admin_add_nft(target_user_id: int, nft_link: str) -> dict[str, Any]:
    import re as _re
    raw = nft_link.strip()
    m = _re.search(r"t\.me/nft/([A-Za-z0-9_-]+)", raw, _re.IGNORECASE)
    if m:
        slug = m.group(1)
        if "-" in slug:
            name_part, num_part = slug.rsplit("-", 1)
            name = _re.sub(r"([a-z])([A-Z])", r"\1 \2", name_part)
            number = int(num_part) if num_part.isdigit() else 1
        else:
            name = slug
            number = 1
    else:
        m2 = _re.match(r"^(.+?)\s*#(\d+)$", raw)
        if m2:
            name = m2.group(1).strip()
            number = int(m2.group(2))
        else:
            name = raw or "Lunar Snake"
            number = 36270

    upsert_user(telegram_id=target_user_id)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO gifts (name, number, collection, price_ton, bg_gradient, pattern_color, icon_type, owner_id, status)
            VALUES (?, ?, ?, 0.0, 'linear-gradient(135deg, #4b749f 0%, #27476e 100%)', '#375e87', 'custom', ?, 'inventory')
            """,
            (name, number, name, target_user_id),
        )
    return {"name": name, "number": number, "owner_id": target_user_id}
