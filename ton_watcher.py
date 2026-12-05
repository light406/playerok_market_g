import asyncio
import logging
import httpx

from config import settings
from database import credit_user_ton, get_conn

logger = logging.getLogger(__name__)


async def poll_ton_deposits(interval_seconds: int = 20) -> None:
    """
    Периодически проверяет входящие TON-переводы на кошелёк маркета через TonAPI
    и зачисляет баланс пользователю по комментарию (deposit_memo).
    """
    if not settings.TON_WALLET_ADDRESS:
        return

    headers = {}
    if settings.TONAPI_KEY:
        headers["Authorization"] = f"Bearer {settings.TONAPI_KEY}"

    url = f"https://tonapi.io/v2/blockchain/accounts/{settings.TON_WALLET_ADDRESS}/transactions?limit=25"

    while True:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    txs = resp.json().get("transactions", [])
                    for tx in txs:
                        in_msg = tx.get("in_msg") or {}
                        value_nano = int(in_msg.get("value", 0) or 0)
                        if value_nano <= 0:
                            continue
                        decoded = in_msg.get("decoded_body") or {}
                        memo = (decoded.get("text") or "").strip()
                        if not memo:
                            continue
                        tx_hash = tx.get("hash", "")
                        amount_ton = round(value_nano / 1e9, 4)

                        with get_conn() as conn:
                            user = conn.execute(
                                "SELECT telegram_id FROM users WHERE deposit_memo = ?",
                                (memo,),
                            ).fetchone()
                        if user:
                            credit_user_ton(
                                telegram_id=user["telegram_id"],
                                amount_ton=amount_ton,
                                tx_type="deposit_ton",
                                title=f"Пополнение {amount_ton:g} TON",
                                subtitle=f"Комментарий {memo}",
                                external_ref=f"ton:{tx_hash}",
                            )
        except Exception as exc:
            logger.debug("TON poller check skipped: %s", exc)

        await asyncio.sleep(interval_seconds)
