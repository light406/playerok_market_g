import html
import logging
from pathlib import Path
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonDefault,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

from config import settings
from database import (
    admin_add_nft,
    admin_adjust_balance,
    credit_user_ton,
    export_backup_json,
    get_conn,
    get_user,
    import_backup_json,
    upsert_user,
)

logger = logging.getLogger(__name__)
router = Router()

BASE_DIR = Path(__file__).resolve().parent
START_BANNER_PATH = BASE_DIR / "assets" / "start_banner.jpg"

# In-memory live support ticket routing
support_waiting_msg: set[int] = set()
active_tickets: dict[int, int] = {}      # user_id -> admin_id
admin_active_user: dict[int, int] = {}   # admin_id -> user_id


def get_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Открыть маркет",
                    web_app=WebAppInfo(url=settings.WEBAPP_URL),
                )
            ],
            [
                InlineKeyboardButton(
                    text="Наш канал (Ptayerok)",
                    url="https://t.me/Ptayerok",
                ),
                InlineKeyboardButton(
                    text="Поддержка",
                    callback_data="support_start",
                ),
            ],
        ]
    )


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = message.from_user
    if not user:
        return

    upsert_user(
        telegram_id=user.id,
        username=user.username or "",
        first_name=user.first_name or "User",
    )

    caption = "Playerok Market · Комиссия 3%"
    if START_BANNER_PATH.exists():
        await message.answer_photo(
            photo=FSInputFile(str(START_BANNER_PATH)),
            caption=caption,
            reply_markup=get_main_keyboard(),
        )
    else:
        await message.answer(caption, reply_markup=get_main_keyboard())


@router.message(Command("balance"))
async def cmd_balance(message: Message) -> None:
    user = message.from_user
    if not user:
        return
    db_user = get_user(user.id) or upsert_user(
        telegram_id=user.id,
        username=user.username or "",
        first_name=user.first_name or "User",
    )
    await message.answer(
        f"💰 <b>Ваш баланс</b>\n\n"
        f"• TON: <b>{db_user['ton_balance']} TON</b>\n"
        f"• Рубли: <b>{db_user['rub_balance']} ₽</b>\n"
        f"• Кошелёк для пополнения:\n<code>{settings.TON_WALLET_ADDRESS}</code>\n"
        f"• Комментарий: <code>{db_user['deposit_memo']}</code>",
        reply_markup=get_main_keyboard(),
        parse_mode="HTML",
    )


@router.message(Command("addbal"))
async def cmd_admin_add_balance(message: Message) -> None:
    user = message.from_user
    if not user or user.id not in settings.ADMIN_IDS:
        return

    parts = (message.text or "").split()
    if len(parts) not in (3, 4):
        await message.answer(
            "Использование:\n"
            "<code>/addbal ID СУММА</code> (в Gram/TON)\n"
            "<code>/addbal ID СУММА stars</code> (в Stars)",
            parse_mode="HTML",
        )
        return

    try:
        target_id = int(parts[1])
        amount = float(parts[2].replace(",", "."))
        currency = "STARS" if len(parts) == 4 and parts[3].lower() in ("stars", "star", "xtr") else "TON"
    except ValueError:
        await message.answer("❌ Неверный формат ID или суммы.")
        return

    updated = admin_adjust_balance(target_id, amount, admin_id=user.id, currency=currency)
    await message.answer(
        f"✅ Баланс пользователя <code>{target_id}</code> обновлён ({amount:+g} {currency}).\n"
        f"Текущий баланс: <b>{updated['ton_balance']} TON</b>",
        parse_mode="HTML",
    )




@router.message(Command("addnft"))
async def cmd_admin_add_nft(message: Message, bot: Bot) -> None:
    user = message.from_user
    if not user or user.id not in settings.ADMIN_IDS:
        return

    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3:
        await message.answer(
            "Использование: <code>/addnft ID ССЫЛКА_НА_NFT</code>\n"
            "Например: <code>/addnft 9280263385 https://t.me/nft/PlushPepe-934</code>",
            parse_mode="HTML",
        )
        return

    try:
        target_id = int(parts[1])
    except ValueError:
        await message.answer("❌ Неверный Telegram ID.")
        return

    nft_link = parts[2].strip()
    gift = admin_add_nft(target_id, nft_link)
    await message.answer(
        f"✅ Подарок <b>{html.escape(gift['name'])} #{gift['number']}</b> добавлен в инвентарь пользователя <code>{target_id}</code>!\n"
        f"Теперь он может выставить его на маркет во вкладке «Профиль».",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            target_id,
            f"🎁 Вам добавлен подарок <b>{html.escape(gift['name'])} #{gift['number']}</b> в инвентарь! Откройте маркет → Профиль, чтобы выставить его на продажу.",
            parse_mode="HTML",
        )
    except Exception:
        pass


@router.message(Command("users"))
async def cmd_admin_users(message: Message) -> None:
    user = message.from_user
    if not user or user.id not in settings.ADMIN_IDS:
        return

    with get_conn() as conn:
        rows = conn.execute(
            "SELECT telegram_id, username, first_name, ton_balance, rub_balance FROM users ORDER BY created_at DESC LIMIT 35"
        ).fetchall()

    if not rows:
        await message.answer("Пользователей пока нет.")
        return

    lines = [f"👥 <b>Пользователи в боте (последние {len(rows)}):</b>"]
    for r in rows:
        uname = f"@{html.escape(r['username'])}" if r["username"] else "без юзернейма"
        fname = html.escape(r["first_name"] or "User")
        lines.append(
            f"• <code>{r['telegram_id']}</code> | {fname} ({uname}) — <b>{r['ton_balance']} TON</b> · {r['rub_balance']} ₽"
        )
    text = "\n".join(lines)
    if len(text) > 3900:
        text = text[:3900] + "\n..."
    await message.answer(text, parse_mode="HTML")


@router.message(Command("logs"))
async def cmd_admin_logs(message: Message) -> None:
    user = message.from_user
    if not user or user.id not in settings.ADMIN_IDS:
        return

    with get_conn() as conn:
        user_stats = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(ton_balance), 0) AS total_ton FROM users"
        ).fetchone()
        recent_users = conn.execute(
            "SELECT telegram_id, username, first_name, ton_balance FROM users ORDER BY created_at DESC LIMIT 10"
        ).fetchall()
        txs = conn.execute(
            """
            SELECT t.user_id, t.title, t.subtitle, t.amount_ton, t.created_at,
                   u.username, u.first_name
            FROM transactions t
            LEFT JOIN users u ON u.telegram_id = t.user_id
            ORDER BY t.id DESC
            LIMIT 12
            """
        ).fetchall()
        offers = conn.execute(
            """
            SELECT o.sender_id, o.receiver_username, o.gift_title, o.amount_ton, o.status,
                   u.username AS sender_username
            FROM offers o
            LEFT JOIN users u ON u.telegram_id = o.sender_id
            ORDER BY o.id DESC
            LIMIT 8
            """
        ).fetchall()

    total_users = user_stats["cnt"] if isinstance(user_stats, dict) else user_stats[0]
    total_ton = round(float(user_stats["total_ton"] if isinstance(user_stats, dict) else user_stats[1]), 2)

    lines = [
        f"📊 <b>Сводка:</b> пользователей: <b>{total_users}</b> | всего TON: <b>{total_ton}</b>\n",
        "👥 <b>Пользователи (последние 10):</b>",
    ]
    if not recent_users:
        lines.append("• Пока нет.")
    else:
        for u in recent_users:
            who_u = f"@{html.escape(u['username'])}" if u["username"] else html.escape(u["first_name"] or "User")
            lines.append(f"• <code>{u['telegram_id']}</code> ({who_u}) — {u['ton_balance']} TON")

    lines.append("\n📋 <b>Последние действия:</b>")
    if not txs:
        lines.append("• Операций пока нет.")
    else:
        for r in txs:
            who_raw = f"@{r['username']}" if r["username"] else (r["first_name"] or str(r["user_id"]))
            who = html.escape(str(who_raw))
            title = html.escape(str(r["title"]))
            sub = html.escape(str(r["subtitle"] or ""))
            lines.append(
                f"• <code>{r['user_id']}</code> ({who}) — <b>{title}</b>"
                + (f" [{sub}]" if sub else "")
            )

    lines.append("\n🤝 <b>Последние офферы:</b>")
    if not offers:
        lines.append("• Офферов пока нет.")
    else:
        for o in offers:
            sender_raw = f"@{o['sender_username']}" if o["sender_username"] else str(o["sender_id"])
            sender = html.escape(str(sender_raw))
            rec = html.escape(str(o["receiver_username"] or "?"))
            gtitle = html.escape(str(o["gift_title"]))
            lines.append(f"• {sender} → @{rec}: <b>{gtitle}</b> за {o['amount_ton']} TON ({o['status']})")

    text = "\n".join(lines)
    if len(text) > 3900:
        text = text[:3900] + "\n..."
    await message.answer(text, parse_mode="HTML")


@router.message(Command("backup"))
async def cmd_admin_backup(message: Message) -> None:
    user = message.from_user
    if not user or user.id not in settings.ADMIN_IDS:
        return
    raw = export_backup_json().encode("utf-8")
    await message.answer_document(
        document=BufferedInputFile(raw, filename="playerok_backup.json"),
        caption="💾 Резервная копия всех балансов и операций.\nЧтобы восстановить на новом хостинге, отправьте этот файл боту с подписью <code>/restore</code>.",
        parse_mode="HTML",
    )


@router.message(F.document, F.caption == "/restore")
async def cmd_admin_restore(message: Message, bot: Bot) -> None:
    user = message.from_user
    if not user or user.id not in settings.ADMIN_IDS or not message.document:
        return
    file = await bot.get_file(message.document.file_id)
    bio = await bot.download_file(file.file_path)
    res = import_backup_json(bio.read().decode("utf-8"))
    await message.answer(
        f"✅ База восстановлена:\n"
        f"• Пользователей: <b>{res['users']}</b>\n"
        f"• Подарков/лотов: <b>{res.get('gifts', 0)}</b>\n"
        f"• Офферов: <b>{res.get('offers', 0)}</b>\n"
        f"• Операций: <b>{res.get('transactions', 0)}</b>",
        parse_mode="HTML",
    )


# --- Live Support Ticket System ---
@router.callback_query(F.data == "support_start")
async def cb_support_start(callback: CallbackQuery) -> None:
    user = callback.from_user
    if not user:
        return
    if user.id in active_tickets:
        await callback.message.answer("💬 Вы уже в чате с оператором поддержки. Просто напишите ваше сообщение сюда.")
        await callback.answer()
        return

    support_waiting_msg.add(user.id)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="support_cancel")]]
    )
    await callback.message.answer(
        "✍️ Опишите вашу проблему или вопрос одним сообщением — мы сразу передадим заявку операторам поддержки.",
        reply_markup=kb,
    )
    await callback.answer()


@router.callback_query(F.data == "support_cancel")
async def cb_support_cancel(callback: CallbackQuery) -> None:
    if callback.from_user:
        support_waiting_msg.discard(callback.from_user.id)
    await callback.message.edit_text("❌ Обращение отменено.")
    await callback.answer()


@router.callback_query(F.data.startswith("take_ticket:"))
async def cb_take_ticket(callback: CallbackQuery, bot: Bot) -> None:
    admin = callback.from_user
    if not admin or admin.id not in settings.ADMIN_IDS:
        await callback.answer("Нет прав", show_alert=True)
        return

    target_user_id = int(callback.data.split(":", 1)[1])
    if target_user_id in active_tickets and active_tickets[target_user_id] != admin.id:
        await callback.answer("Эту заявку уже взял другой администратор!", show_alert=True)
        return

    if admin.id in admin_active_user and admin_active_user[admin.id] != target_user_id:
        old_uid = admin_active_user[admin.id]
        active_tickets.pop(old_uid, None)

    active_tickets[target_user_id] = admin.id
    admin_active_user[admin.id] = target_user_id

    admin_tag = f"@{admin.username}" if admin.username else admin.first_name
    close_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔒 Закрыть заявку", callback_data=f"close_ticket:{target_user_id}")]
        ]
    )
    await callback.message.edit_text(
        f"{callback.message.html_text}\n\n✅ <b>Заявку взял:</b> {html.escape(admin_tag)}\n"
        f"Пишите ответы прямо сюда в бота — они уйдут пользователю.",
        reply_markup=close_kb,
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            target_user_id,
            "👨‍💻 Оператор поддержки подключился к диалогу. Ожидайте ответа или пишите сюда.",
        )
    except Exception:
        pass
    await callback.answer("Заявка закреплена за вами!")


@router.callback_query(F.data.startswith("close_ticket:"))
async def cb_close_ticket(callback: CallbackQuery, bot: Bot) -> None:
    admin = callback.from_user
    if not admin or admin.id not in settings.ADMIN_IDS:
        return
    target_user_id = int(callback.data.split(":", 1)[1])
    active_tickets.pop(target_user_id, None)
    if admin_active_user.get(admin.id) == target_user_id:
        admin_active_user.pop(admin.id, None)

    await callback.message.edit_text(
        f"{callback.message.html_text}\n\n🔒 <b>Диалог закрыт.</b>",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(target_user_id, "🔒 Обращение в поддержку закрыто оператором.")
    except Exception:
        pass
    await callback.answer("Заявка закрыта")


@router.message(Command("close"))
async def cmd_close_ticket(message: Message, bot: Bot) -> None:
    user = message.from_user
    if not user:
        return
    if user.id in admin_active_user:
        uid = admin_active_user.pop(user.id)
        active_tickets.pop(uid, None)
        await message.answer("🔒 Диалог с пользователем закрыт.")
        try:
            await bot.send_message(uid, "🔒 Обращение в поддержку закрыто оператором.")
        except Exception:
            pass


@router.message(F.text & ~F.text.startswith("/"))
async def handle_support_messages(message: Message, bot: Bot) -> None:
    user = message.from_user
    if not user:
        return

    # 1. Admin replying to an active user ticket
    if user.id in admin_active_user:
        target_uid = admin_active_user[user.id]
        try:
            await bot.send_message(
                target_uid,
                f"👨‍💻 <b>Поддержка:</b>\n{html.escape(message.text or '')}",
                parse_mode="HTML",
            )
        except Exception as exc:
            await message.answer(f"❌ Не удалось отправить сообщение пользователю: {exc}")
        return

    # 2. User already in an active ticket -> forward to assigned admin
    if user.id in active_tickets:
        adm_id = active_tickets[user.id]
        uname = f"@{user.username}" if user.username else user.first_name
        try:
            await bot.send_message(
                adm_id,
                f"💬 <b>Сообщение от {html.escape(uname)}</b> (<code>{user.id}</code>):\n{html.escape(message.text or '')}",
                parse_mode="HTML",
            )
        except Exception:
            pass
        return

    # 3. User creating a new ticket after clicking "Поддержка"
    if user.id in support_waiting_msg:
        support_waiting_msg.discard(user.id)
        uname = f"@{html.escape(user.username)}" if user.username else html.escape(user.first_name or "User")
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="✋ Взять заявку", callback_data=f"take_ticket:{user.id}")]
            ]
        )
        ticket_text = (
            f"🆘 <b>Новая заявка в поддержку</b>\n"
            f"От: {uname} (<code>{user.id}</code>)\n\n"
            f"<b>Сообщение:</b>\n{html.escape(message.text or '')}"
        )
        for adm_id in settings.ADMIN_IDS:
            try:
                await bot.send_message(adm_id, ticket_text, reply_markup=kb, parse_mode="HTML")
            except Exception:
                pass
        await message.answer("✅ Заявка отправлена в поддержку! Как только оператор возьмёт её, вы сможете общаться здесь.")


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery) -> None:
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def process_successful_payment(message: Message) -> None:
    payment = message.successful_payment
    if not payment or not message.from_user:
        return

    stars_amount = payment.total_amount
    ton_amount = round(stars_amount / settings.STARS_PER_TON, 4)

    credited = credit_user_ton(
        telegram_id=message.from_user.id,
        amount_ton=ton_amount,
        tx_type="deposit_stars",
        title=f"Пополнение {stars_amount} ★",
        subtitle="Telegram Stars",
        amount_stars=stars_amount,
        external_ref=payment.telegram_payment_charge_id,
    )

    if credited:
        await message.answer(
            f"✅ Оплата <b>{stars_amount} ★</b> прошла успешно!\n"
            f"На ваш баланс зачислено <b>{ton_amount} TON</b>.",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML",
        )


async def _on_startup(bot: Bot) -> None:
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonDefault())
    except Exception as exc:
        logger.debug("Could not reset menu button: %s", exc)


def create_bot_and_dispatcher() -> tuple[Bot, Dispatcher]:
    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    dp.startup.register(_on_startup)
    return bot, dp
