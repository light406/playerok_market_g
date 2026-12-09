import hashlib
import hmac
import json
import re
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import settings
from database import admin_adjust_balance, export_backup_json, get_conn, import_backup_json, init_db, record_transaction, toggle_favorite, upsert_user

WEBAPP_DIR = Path(__file__).resolve().parent / "webapp"

app = FastAPI(title="Playerok Market API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if WEBAPP_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR)), name="static")


def verify_telegram_init_data(init_data: str) -> dict:
    if not init_data:
        if settings.ALLOW_DEV_AUTH:
            return {
                "id": 100001,
                "username": "zomigod",
                "first_name": "zomi",
                "photo_url": "",
            }
        raise HTTPException(status_code=401, detail="Missing Telegram initData")

    parsed = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)

    if settings.BOT_TOKEN and received_hash:
        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret_key = hmac.new(b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256).digest()
        computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(computed_hash, received_hash):
            raise HTTPException(status_code=401, detail="Invalid Telegram initData signature")
    elif not settings.ALLOW_DEV_AUTH:
        raise HTTPException(status_code=401, detail="Bot token or signature missing")

    user_raw = parsed.get("user")
    if not user_raw:
        return {"id": 100001, "username": "zomigod", "first_name": "zomi", "photo_url": ""}
    user_data = json.loads(user_raw)
    return {
        "id": int(user_data["id"]),
        "username": user_data.get("username", ""),
        "first_name": user_data.get("first_name", "User"),
        "photo_url": user_data.get("photo_url", ""),
    }


def get_current_user(x_telegram_init_data: Optional[str]) -> dict:
    tg_user = verify_telegram_init_data(x_telegram_init_data or "")
    return upsert_user(
        telegram_id=tg_user["id"],
        username=tg_user["username"],
        first_name=tg_user["first_name"],
        photo_url=tg_user["photo_url"],
    )


def _parse_nft_title(nft_input: str) -> str:
    val = nft_input.strip()
    m = re.search(r"t\.me/nft/([A-Za-z0-9_-]+)", val, re.IGNORECASE)
    if m:
        slug = m.group(1)
        if "-" in slug:
            name_part, num_part = slug.rsplit("-", 1)
            spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", name_part)
            return f"{spaced} #{num_part}"
        return slug
    return val


class BuyRequest(BaseModel):
    gift_id: int
    currency: str = "TON"


class FavoriteRequest(BaseModel):
    gift_id: int


class SwapRequest(BaseModel):
    from_currency: str
    amount: float


class DepositStarsRequest(BaseModel):
    stars: int


class WithdrawRequest(BaseModel):
    currency: str
    amount: float
    destination: str


class CreateOfferRequest(BaseModel):
    gift_id: Optional[int] = None
    nft_input: str = ""
    receiver_username: str = ""
    amount_ton: float


class OfferActionRequest(BaseModel):
    action: str


class ListGiftRequest(BaseModel):
    gift_id: int
    price_ton: Optional[float] = None
    action: str = "list"


class SettingsRequest(BaseModel):
    language: Optional[str] = None
    display_currency: Optional[str] = None


class AdminBalanceRequest(BaseModel):
    target_id: int
    amount: float
    currency: str = "TON" 


class AddDemoGiftRequest(BaseModel):
    name: str = "Lunar Snake"
    collection: str = "Lunar Snake"
    icon_type: str = "snake_gold"


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/")
def serve_webapp():
    index_file = WEBAPP_DIR / "index.html"
    if not index_file.exists():
        return {"status": "ok", "message": "Playerok Market API running"}
    return FileResponse(str(index_file))


@app.post("/api/auth")
def api_auth(x_telegram_init_data: Optional[str] = Header(default="")):
    user = get_current_user(x_telegram_init_data)
    return {
        "user": {**user, "is_admin": user["telegram_id"] in settings.ADMIN_IDS},
        "rates": {
            "ton_rub": settings.TON_EXCHANGE_RATE_RUB,
            "stars_per_ton": settings.STARS_PER_TON,
        },
        "deposit_wallet": settings.TON_WALLET_ADDRESS,
    }


@app.get("/api/market")
def api_market(
    collection: str = "all",
    sort: str = "price_asc",
    search: str = "",
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    with get_conn() as conn:
        query = "SELECT * FROM gifts WHERE status = 'listed'"
        params: list = []

        if collection and collection != "all":
            query += " AND collection = ?"
            params.append(collection)

        if search.strip():
            query += " AND (LOWER(name) LIKE ? OR CAST(number AS TEXT) LIKE ?)"
            q = f"%{search.strip().lower()}%"
            params.extend([q, q])

        order_map = {
            "price_asc": "price_ton ASC, id ASC",
            "price_desc": "price_ton DESC, id ASC",
            "newest": "id DESC",
        }
        query += f" ORDER BY {order_map.get(sort, 'price_ton ASC')}"
        lots = [dict(r) for r in conn.execute(query, params).fetchall()]

        fav_rows = conn.execute(
            "SELECT gift_id FROM favorites WHERE user_id = ?", (user["telegram_id"],)
        ).fetchall()
        fav_ids = {r["gift_id"] for r in fav_rows}

        collections = [
            r["collection"]
            for r in conn.execute(
                "SELECT DISTINCT collection FROM gifts WHERE status = 'listed' ORDER BY collection"
            ).fetchall()
        ]

        for lot in lots:
            lot["is_favorite"] = lot["id"] in fav_ids
            lot["price_stars"] = round(lot["price_ton"] * settings.STARS_PER_TON)
            lot["price_rub"] = round(lot["price_ton"] * settings.TON_EXCHANGE_RATE_RUB)

        return {
            "lots": lots,
            "total_count": len(lots),
            "collections": collections,
        }


@app.post("/api/market/favorite")
def api_toggle_favorite(
    payload: FavoriteRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    return {"is_favorite": toggle_favorite(user["telegram_id"], payload.gift_id)}


@app.post("/api/market/buy")
def api_buy_gift(
    payload: BuyRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    with get_conn() as conn:
        gift = conn.execute(
            "SELECT * FROM gifts WHERE id = ? AND status = 'listed'", (payload.gift_id,)
        ).fetchone()
        if not gift:
            raise HTTPException(status_code=404, detail="Лот не найден или уже продан")
        if gift["owner_id"] == user["telegram_id"]:
            raise HTTPException(status_code=400, detail="Нельзя купить собственный подарок")

        price_ton = float(gift["price_ton"])
        price_rub = round(price_ton * settings.TON_EXCHANGE_RATE_RUB, 2)

        if payload.currency == "RUB":
            if user["rub_balance"] < price_rub:
                raise HTTPException(status_code=400, detail="Недостаточно RUB на балансе")
            conn.execute(
                "UPDATE users SET rub_balance = ROUND(rub_balance - ?, 2), bought_count = bought_count + 1, turnover_ton = ROUND(turnover_ton + ?, 4) WHERE telegram_id = ?",
                (price_rub, price_ton, user["telegram_id"]),
            )
        else:
            if user["ton_balance"] < price_ton:
                raise HTTPException(status_code=400, detail="Недостаточно TON на балансе")
            conn.execute(
                "UPDATE users SET ton_balance = ROUND(ton_balance - ?, 4), bought_count = bought_count + 1, turnover_ton = ROUND(turnover_ton + ?, 4) WHERE telegram_id = ?",
                (price_ton, price_ton, user["telegram_id"]),
            )

        seller_id = gift["owner_id"]
        if seller_id and seller_id != 0:
            conn.execute(
                "UPDATE users SET ton_balance = ROUND(ton_balance + ?, 4), sold_count = sold_count + 1, turnover_ton = ROUND(turnover_ton + ?, 4) WHERE telegram_id = ?",
                (price_ton, price_ton, seller_id),
            )
            record_transaction(
                conn,
                user_id=seller_id,
                tx_type="sell",
                title=f"Продажа {gift['name']} #{gift['number']}",
                subtitle="Витрина",
                amount_ton=price_ton,
            )

        conn.execute(
            "UPDATE gifts SET owner_id = ?, status = 'inventory' WHERE id = ?",
            (user["telegram_id"], gift["id"]),
        )
        record_transaction(
            conn,
            user_id=user["telegram_id"],
            tx_type="buy",
            title=f"Покупка {gift['name']} #{gift['number']}",
            subtitle="Витрина",
            amount_ton=-price_ton if payload.currency == "TON" else 0.0,
            amount_rub=-price_rub if payload.currency == "RUB" else 0.0,
        )

        buyer_display = f"@{user['username']}" if user["username"] else user["first_name"]
        conn.execute(
            """
            INSERT INTO top_deals (gift_name, gift_number, icon_type, bg_gradient, buyer_name, deal_date, price_ton)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                gift["name"],
                gift["number"],
                gift["icon_type"],
                gift["bg_gradient"],
                buyer_display,
                datetime.now().strftime("%d.%m.%Y"),
                price_ton,
            ),
        )
        updated_user = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (user["telegram_id"],)
        ).fetchone()
        return {"ok": True, "user": dict(updated_user)}


@app.get("/api/offers")
def api_get_offers(x_telegram_init_data: Optional[str] = Header(default="")):
    user = get_current_user(x_telegram_init_data)
    uid = user["telegram_id"]
    uname = (user.get("username") or "").lstrip("@").lower()
    with get_conn() as conn:
        sent = [
            dict(r)
            for r in conn.execute(
                """
                SELECT o.*, g.name AS gift_name, g.number AS gift_number
                FROM offers o
                LEFT JOIN gifts g ON g.id = o.gift_id
                WHERE o.sender_id = ?
                ORDER BY o.id DESC
                """,
                (uid,),
            ).fetchall()
        ]
        incoming = [
            dict(r)
            for r in conn.execute(
                """
                SELECT o.*, g.name AS gift_name, g.number AS gift_number,
                       u.username AS sender_username, u.first_name AS sender_name
                FROM offers o
                LEFT JOIN gifts g ON g.id = o.gift_id
                JOIN users u ON u.telegram_id = o.sender_id
                WHERE (o.receiver_id = ? AND o.receiver_id != 0)
                   OR (? != '' AND LOWER(o.receiver_username) = ?)
                ORDER BY o.id DESC
                """,
                (uid, uname, uname),
            ).fetchall()
        ]
        return {"sent": sent, "incoming": incoming}


@app.post("/api/offers")
def api_create_offer(
    payload: CreateOfferRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    if payload.amount_ton <= 0:
        raise HTTPException(status_code=400, detail="Сумма оффера должна быть больше 0")
    if user["ton_balance"] < payload.amount_ton:
        raise HTTPException(status_code=400, detail="Недостаточно TON на балансе для оффера")

    with get_conn() as conn:
        if payload.gift_id:
            gift = conn.execute(
                "SELECT * FROM gifts WHERE id = ? AND status = 'listed'", (payload.gift_id,)
            ).fetchone()
            if not gift:
                raise HTTPException(status_code=404, detail="Подарок не найден на витрине")
            if gift["owner_id"] == user["telegram_id"]:
                raise HTTPException(status_code=400, detail="Нельзя сделать оффер на свой подарок")
            cur = conn.execute(
                """
                INSERT INTO offers (sender_id, receiver_id, gift_id, gift_title, amount_ton, status)
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (
                    user["telegram_id"],
                    gift["owner_id"],
                    gift["id"],
                    f"{gift['name']} #{gift['number']}",
                    round(payload.amount_ton, 4),
                ),
            )
            return {"ok": True, "offer_id": cur.lastrowid}

        nft_raw = payload.nft_input.strip()
        if not nft_raw:
            raise HTTPException(status_code=400, detail="Укажите ссылку или название NFT")

        clean_username = payload.receiver_username.strip().lstrip("@")
        if not clean_username:
            raise HTTPException(status_code=400, detail="Укажите @username получателя")

        receiver_id = 0
        target = conn.execute(
            "SELECT telegram_id FROM users WHERE LOWER(username) = ?",
            (clean_username.lower(),),
        ).fetchone()
        if target:
            receiver_id = target["telegram_id"]

        gift_title = _parse_nft_title(nft_raw)
        cur = conn.execute(
            """
            INSERT INTO offers (
                sender_id, receiver_id, receiver_username, nft_link, gift_title, amount_ton, status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                user["telegram_id"],
                receiver_id,
                clean_username,
                nft_raw,
                gift_title,
                round(payload.amount_ton, 4),
            ),
        )
        return {"ok": True, "offer_id": cur.lastrowid}


@app.post("/api/offers/{offer_id}/action")
def api_offer_action(
    offer_id: int,
    payload: OfferActionRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    uid = user["telegram_id"]
    uname = (user.get("username") or "").lstrip("@").lower()
    with get_conn() as conn:
        offer = conn.execute("SELECT * FROM offers WHERE id = ?", (offer_id,)).fetchone()
        if not offer or offer["status"] != "pending":
            raise HTTPException(status_code=404, detail="Активный оффер не найден")

        is_receiver = (offer["receiver_id"] == uid and uid != 0) or (
            uname and (offer["receiver_username"] or "").lower() == uname
        )

        if payload.action == "cancel":
            if offer["sender_id"] != uid:
                raise HTTPException(status_code=403, detail="Нет прав на отмену")
            conn.execute("UPDATE offers SET status = 'cancelled' WHERE id = ?", (offer_id,))
            return {"ok": True}

        if payload.action == "decline":
            if not is_receiver:
                raise HTTPException(status_code=403, detail="Нет прав")
            conn.execute("UPDATE offers SET status = 'declined' WHERE id = ?", (offer_id,))
            return {"ok": True}

        if payload.action == "accept":
            if not is_receiver:
                raise HTTPException(status_code=403, detail="Нет прав")
            sender = conn.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (offer["sender_id"],)
            ).fetchone()
            if not sender or sender["ton_balance"] < offer["amount_ton"]:
                raise HTTPException(status_code=400, detail="У покупателя недостаточно TON")
            amt = float(offer["amount_ton"])
            conn.execute(
                "UPDATE users SET ton_balance = ROUND(ton_balance - ?, 4), bought_count = bought_count + 1, turnover_ton = ROUND(turnover_ton + ?, 4) WHERE telegram_id = ?",
                (amt, amt, offer["sender_id"]),
            )
            conn.execute(
                "UPDATE users SET ton_balance = ROUND(ton_balance + ?, 4), sold_count = sold_count + 1, turnover_ton = ROUND(turnover_ton + ?, 4) WHERE telegram_id = ?",
                (amt, amt, uid),
            )
            if offer["gift_id"]:
                conn.execute(
                    "UPDATE gifts SET owner_id = ?, status = 'inventory' WHERE id = ?",
                    (offer["sender_id"], offer["gift_id"]),
                )
            conn.execute("UPDATE offers SET status = 'accepted' WHERE id = ?", (offer_id,))
            return {"ok": True}

        raise HTTPException(status_code=400, detail="Неизвестное действие")


@app.get("/api/top")
def api_top():
    with get_conn() as conn:
        deals = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM top_deals ORDER BY price_ton DESC, id ASC LIMIT 20"
            ).fetchall()
        ]
        for d in deals:
            d["approx_rub"] = round(d["price_ton"] * settings.TON_EXCHANGE_RATE_RUB)

        buyers = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM top_buyers ORDER BY total_ton DESC, id ASC LIMIT 20"
            ).fetchall()
        ]
        for b in buyers:
            b["approx_rub"] = round(b["total_ton"] * settings.TON_EXCHANGE_RATE_RUB)

        return {"deals": deals, "buyers": buyers}


@app.get("/api/balance")
def api_balance(x_telegram_init_data: Optional[str] = Header(default="")):
    user = get_current_user(x_telegram_init_data)
    with get_conn() as conn:
        history = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT 30",
                (user["telegram_id"],),
            ).fetchall()
        ]
        return {
            "ton_balance": user["ton_balance"],
            "rub_balance": user["rub_balance"],
            "deposit_wallet": settings.TON_WALLET_ADDRESS,
            "deposit_memo": user["deposit_memo"],
            "rate_rub": settings.TON_EXCHANGE_RATE_RUB,
            "stars_per_ton": settings.STARS_PER_TON,
            "history": history,
        }


@app.post("/api/balance/swap")
def api_swap(
    payload: SwapRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Введите сумму больше 0")

    rate = settings.TON_EXCHANGE_RATE_RUB
    with get_conn() as conn:
        if payload.from_currency == "TON":
            if user["ton_balance"] < payload.amount:
                raise HTTPException(status_code=400, detail="Недостаточно TON")
            rub_gain = round(payload.amount * rate, 2)
            conn.execute(
                "UPDATE users SET ton_balance = ROUND(ton_balance - ?, 4), rub_balance = ROUND(rub_balance + ?, 2) WHERE telegram_id = ?",
                (payload.amount, rub_gain, user["telegram_id"]),
            )
            record_transaction(
                conn,
                user_id=user["telegram_id"],
                tx_type="swap",
                title=f"Обмен {payload.amount:g} TON → {rub_gain:g} ₽",
                subtitle=f"Курс 1 TON = {rate} ₽",
                amount_ton=-payload.amount,
                amount_rub=rub_gain,
            )
        elif payload.from_currency == "RUB":
            if user["rub_balance"] < payload.amount:
                raise HTTPException(status_code=400, detail="Недостаточно RUB")
            ton_gain = round(payload.amount / rate, 4)
            conn.execute(
                "UPDATE users SET rub_balance = ROUND(rub_balance - ?, 2), ton_balance = ROUND(ton_balance + ?, 4) WHERE telegram_id = ?",
                (payload.amount, ton_gain, user["telegram_id"]),
            )
            record_transaction(
                conn,
                user_id=user["telegram_id"],
                tx_type="swap",
                title=f"Обмен {payload.amount:g} ₽ → {ton_gain:g} TON",
                subtitle=f"Курс 1 TON = {rate} ₽",
                amount_ton=ton_gain,
                amount_rub=-payload.amount,
            )
        else:
            raise HTTPException(status_code=400, detail="Неверная валюта")

        updated = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (user["telegram_id"],)
        ).fetchone()
        return {"ok": True, "user": dict(updated)}


@app.post("/api/balance/stars-invoice")
async def api_create_stars_invoice(
    payload: DepositStarsRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    if payload.stars < 1:
        raise HTTPException(status_code=400, detail="Минимум 1 Star")

    ton_amount = round(payload.stars / settings.STARS_PER_TON, 4)

    if settings.BOT_TOKEN:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{settings.BOT_TOKEN}/createInvoiceLink",
                json={
                    "title": "Пополнение Playerok Market",
                    "description": f"Зачисление ≈ {ton_amount} TON на баланс маркета",
                    "payload": f"stars_topup:{user['telegram_id']}:{payload.stars}",
                    "currency": "XTR",
                    "prices": [{"label": f"{payload.stars} Stars", "amount": payload.stars}],
                },
            )
            data = resp.json()
            if data.get("ok"):
                return {"mode": "telegram_invoice", "invoice_url": data["result"], "ton_amount": ton_amount}

    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET ton_balance = ROUND(ton_balance + ?, 4) WHERE telegram_id = ?",
            (ton_amount, user["telegram_id"]),
        )
        record_transaction(
            conn,
            user_id=user["telegram_id"],
            tx_type="deposit_stars",
            title=f"Пополнение {payload.stars} ★",
            subtitle="Telegram Stars (демо)",
            amount_ton=ton_amount,
            amount_stars=payload.stars,
        )
    return {"mode": "demo_credited", "ton_amount": ton_amount}


@app.post("/api/balance/withdraw")
def api_withdraw(
    payload: WithdrawRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    if (payload.currency == "TON" and user["ton_balance"] <= 0) or (
        payload.currency == "RUB" and user["rub_balance"] <= 0
    ):
        raise HTTPException(status_code=400, detail="Баланс нулевой")

    if payload.amount <= 0 or not payload.destination.strip():
        raise HTTPException(status_code=400, detail="Укажите сумму и реквизиты")

    with get_conn() as conn:
        if payload.currency == "TON":
            if user["ton_balance"] < payload.amount:
                raise HTTPException(status_code=400, detail="Недостаточно TON")
            conn.execute(
                "UPDATE users SET ton_balance = ROUND(ton_balance - ?, 4) WHERE telegram_id = ?",
                (payload.amount, user["telegram_id"]),
            )
            record_transaction(
                conn,
                user_id=user["telegram_id"],
                tx_type="withdraw",
                title=f"Вывод {payload.amount:g} TON",
                subtitle=payload.destination[:24],
                amount_ton=-payload.amount,
                status="pending",
            )
        elif payload.currency == "RUB":
            if user["rub_balance"] < payload.amount:
                raise HTTPException(status_code=400, detail="Недостаточно RUB")
            conn.execute(
                "UPDATE users SET rub_balance = ROUND(rub_balance - ?, 2) WHERE telegram_id = ?",
                (payload.amount, user["telegram_id"]),
            )
            record_transaction(
                conn,
                user_id=user["telegram_id"],
                tx_type="withdraw",
                title=f"Вывод {payload.amount:g} ₽",
                subtitle=payload.destination[:24],
                amount_rub=-payload.amount,
                status="pending",
            )
        else:
            raise HTTPException(status_code=400, detail="Неверная валюта")

        updated = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (user["telegram_id"],)
        ).fetchone()
        return {"ok": True, "user": dict(updated)}


@app.get("/api/profile")
def api_profile(x_telegram_init_data: Optional[str] = Header(default="")):
    user = get_current_user(x_telegram_init_data)
    uid = user["telegram_id"]
    with get_conn() as conn:
        my_gifts = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM gifts WHERE owner_id = ? AND status = 'inventory' ORDER BY id DESC",
                (uid,),
            ).fetchall()
        ]
        listed_gifts = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM gifts WHERE owner_id = ? AND status = 'listed' ORDER BY id DESC",
                (uid,),
            ).fetchall()
        ]
        favorites = [
            dict(r)
            for r in conn.execute(
                """
                SELECT g.* FROM gifts g
                JOIN favorites f ON f.gift_id = g.id
                WHERE f.user_id = ? AND g.status = 'listed'
                ORDER BY g.id DESC
                """,
                (uid,),
            ).fetchall()
        ]
        for group in (my_gifts, listed_gifts, favorites):
            for item in group:
                item["price_stars"] = round(item["price_ton"] * settings.STARS_PER_TON)
                item["price_rub"] = round(item["price_ton"] * settings.TON_EXCHANGE_RATE_RUB)

        return {
            "user": {**user, "is_admin": user["telegram_id"] in settings.ADMIN_IDS},
            "my_gifts": my_gifts,
            "listed_gifts": listed_gifts,
            "favorites": favorites,
        }


@app.post("/api/profile/gift/list")
def api_list_or_unlist_gift(
    payload: ListGiftRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    uid = user["telegram_id"]
    with get_conn() as conn:
        gift = conn.execute(
            "SELECT * FROM gifts WHERE id = ? AND owner_id = ?", (payload.gift_id, uid)
        ).fetchone()
        if not gift:
            raise HTTPException(status_code=404, detail="Подарок не найден")

        if payload.action == "unlist":
            conn.execute("UPDATE gifts SET status = 'inventory' WHERE id = ?", (gift["id"],))
            return {"ok": True}

        if not payload.price_ton or payload.price_ton <= 0:
            raise HTTPException(status_code=400, detail="Укажите цену в TON больше 0")

        conn.execute(
            "UPDATE gifts SET status = 'listed', price_ton = ? WHERE id = ?",
            (round(payload.price_ton, 2), gift["id"]),
        )
        return {"ok": True}


@app.post("/api/profile/gift/add-demo")
def api_add_demo_gift(
    payload: AddDemoGiftRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    with get_conn() as conn:
        number = int(datetime.now().strftime("%H%M%S"))
        conn.execute(
            """
            INSERT INTO gifts (name, number, collection, price_ton, bg_gradient, pattern_color, icon_type, owner_id, status)
            VALUES (?, ?, ?, 0.0, 'linear-gradient(135deg, #c97a5b 0%, #8e4c36 100%)', '#a95d42', ?, ?, 'inventory')
            """,
            (payload.name, number, payload.collection, payload.icon_type, user["telegram_id"]),
        )
    return {"ok": True}


@app.post("/api/profile/settings")
def api_update_settings(
    payload: SettingsRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    with get_conn() as conn:
        if payload.language:
            conn.execute(
                "UPDATE users SET language = ? WHERE telegram_id = ?",
                (payload.language, user["telegram_id"]),
            )
        if payload.display_currency:
            conn.execute(
                "UPDATE users SET display_currency = ? WHERE telegram_id = ?",
                (payload.display_currency, user["telegram_id"]),
            )
        updated = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (user["telegram_id"],)
        ).fetchone()
        return {"ok": True, "user": dict(updated)}


@app.get("/api/admin/overview")
def api_admin_overview(x_telegram_init_data: Optional[str] = Header(default="")):
    user = get_current_user(x_telegram_init_data)
    if user["telegram_id"] not in settings.ADMIN_IDS:
        raise HTTPException(status_code=403, detail="Доступ только для администраторов")
    with get_conn() as conn:
        users = [
            dict(r)
            for r in conn.execute(
                "SELECT telegram_id, username, first_name, ton_balance, rub_balance FROM users ORDER BY created_at DESC LIMIT 30"
            ).fetchall()
        ]
        offers = [
            dict(r)
            for r in conn.execute(
                "SELECT id, sender_id, receiver_username, gift_title, amount_ton, status, created_at FROM offers ORDER BY id DESC LIMIT 30"
            ).fetchall()
        ]
        return {"users": users, "offers": offers}


@app.post("/api/admin/balance")
def api_admin_balance(
    payload: AdminBalanceRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    if user["telegram_id"] not in settings.ADMIN_IDS:
        raise HTTPException(status_code=403, detail="Доступ только для администраторов")
    updated = admin_adjust_balance(
        target_user_id=payload.target_id,
        amount=payload.amount,
        admin_id=user["telegram_id"],
        currency=payload.currency,
    )
    return {"ok": True, "target_user": updated}


class AdminRestoreRequest(BaseModel):
    backup_json: str


@app.get("/api/admin/backup")
def api_admin_backup(
    init_data: Optional[str] = None,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    auth_header = x_telegram_init_data or init_data or ""
    user = get_current_user(auth_header)
    if user["telegram_id"] not in settings.ADMIN_IDS:
        raise HTTPException(status_code=403, detail="Доступ только для администраторов")
    raw = export_backup_json()
    return Response(
        content=raw.encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="playerok_backup.json"'},
    )


@app.post("/api/admin/restore")
def api_admin_restore(
    payload: AdminRestoreRequest,
    x_telegram_init_data: Optional[str] = Header(default=""),
):
    user = get_current_user(x_telegram_init_data)
    if user["telegram_id"] not in settings.ADMIN_IDS:
        raise HTTPException(status_code=403, detail="Доступ только для администраторов")
    res = import_backup_json(payload.backup_json)
    return {"ok": True, "restored": res}
