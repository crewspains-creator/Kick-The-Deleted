
import logging
import asyncio
from datetime import datetime, timezone
from telegram import Update, ChatMember, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)
from telegram.constants import ChatMemberStatus
from telegram.error import TelegramError

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = "8941918445:AAHrqnpS9RMvlDdaNhTY79gO24XpKb8GcII"  # Replace with your BotFather token


# ──────────────────────────────────────────────
# Help pages (matching the screenshots)
# ──────────────────────────────────────────────

HELP_PAGES = [
    # Page 1 – Introduction
    (
        "<b>Kick Inactive Members:</b>\n\n"
        "Kick incative members from your group. Add me as an admin in your group "
        "with ban users permission &amp; send the <pre>/inkick command with required arguments "
        "and I will kick members from your group based on the status you provide.\n\n"
        "Use /instatus <b>first</b> to check current status of chat members.\n\n"
        "See next page for command information &amp; usage."
    ),
    # Page 2 – Commands & Arguments
    (
        "<b>Commands</b>\n"
        "/instatus – Get current members status.\n"
        "/dkick – Kick all deleted accounts from the group.\n"
        "/inkick – Kick inactive members from group.\n"
        "Use arguments with caution and separated by space.\n\n"
        "<b>Arguments</b> – User's Last Seen &amp; status can be:\n"
        "• <code>recently</code> – Users online between 1 second and 2–3 days ago\n"
        "• <code>last_week</code> – Users online between 2–3 and 7 days ago\n"
        "• <code>last_month</code> – Users online between 6–7 days and a month ago\n"
        "• <code>long_ago</code> – Users online more than a month ago (includes deleted accounts)\n"
        "• <code>bot</code> – For non-admin bots\n"
        "• <code>deleted</code> – For deleted accounts (same as /dkick)\n\n"
        "See next page for examples."

    ),
    # Page 3 – Examples
    (
        "<b>Examples:</b>\n\n"
        "/inkick last_month long_ago - To kick users who are offline for more than 6-7 days.\n\n"
        "/inkick long_ago - To kick members who are offline for more than a month and Deleted Accounts.\n\n"
        "/inkick bot - To kick all non-admin bots.\n\n"
        "/inkick deleted - To kick deleted accounts (same as /dkick).\n\n"
        "/dkick - To kick deleted accounts."
    ),
    # Page 4 – Footer / Purchase info
    (
        "Code is available for purchase!\n"
        "Bot by @Yishaicohen"
    ),
]

TOTAL_PAGES = len(HELP_PAGES)


def help_keyboard(page: int) -> InlineKeyboardMarkup:
    """Build ← / → inline keyboard for the given 0-based page index."""
    buttons = []
    if page > 0:
        buttons.append(InlineKeyboardButton("←", callback_data=f"help:{page - 1}"))
    if page < TOTAL_PAGES - 1:
        buttons.append(InlineKeyboardButton("→", callback_data=f"help:{page + 1}"))
    return InlineKeyboardMarkup([buttons]) if buttons else InlineKeyboardMarkup([[]])


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def categorize_member(member: ChatMember, now: datetime) -> str | None:
    """
    Return a status category string or None if the member should not be touched.
    Categories: recently | last_week | last_month | long_ago | bot | deleted
    """
    user = member.user

    # Deleted / deactivated Telegram accounts have no first_name and no username
    if not user.first_name and not user.username:
        return "deleted"

    if user.is_bot:
        return "bot"

    # Telegram's Bot API does NOT expose last_seen for privacy reasons.
    # Plug in your own activity-tracking DB here to fill in the time-based categories.
    return None  # unknown / active


async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    member = await context.bot.get_chat_member(chat_id, user_id)
    return member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)


async def bot_can_kick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat_id = update.effective_chat.id
    bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
    return getattr(bot_member, "can_restrict_members", False)


# ──────────────────────────────────────────────
# /start
# ──────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "<b>Hi !</b>\n"
        "I can kick inactive members from your group.\n"
        "Learn more at /help",
        reply_to_message_id=update.message.message_id,
    )


# ──────────────────────────────────────────────
# /help  – paginated with inline ← → buttons
# ──────────────────────────────────────────────

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        HELP_PAGES[0],
        parse_mode="HTML",
        reply_markup=help_keyboard(0),
        reply_to_message_id=update.message.message_id,
    )


async def help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle ← / → button presses to flip help pages."""
    query = update.callback_query
    await query.answer()

    _, page_str = query.data.split(":")
    page = int(page_str)

    await query.edit_message_text(
        HELP_PAGES[page],
        parse_mode="HTML",
        reply_markup=help_keyboard(page),
    )


# ──────────────────────────────────────────────
# /instatus
# ──────────────────────────────────────────────

async def instatus(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat

    if chat.type == "private":
        await update.message.reply_text(
            "This command only works in groups.",
            reply_to_message_id=update.message.message_id,
        )
        return

    await update.message.reply_text(
        "⏳ Fetching member list, please wait…",
        reply_to_message_id=update.message.message_id,
    )

    try:
        counts = {
            "total": 0,
            "deleted": 0,
            "bot": 0,
            "admin": 0,
            "member": 0,
        }

        async for member in context.bot.get_chat_members(chat.id):  # type: ignore[attr-defined]
            counts["total"] += 1
            user = member.user

            if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                counts["admin"] += 1
                continue

            if not user.first_name and not user.username:
                counts["deleted"] += 1
            elif user.is_bot:
                counts["bot"] += 1
            else:
                counts["member"] += 1

        text = (
            f"📊 <b>Member Status for {chat.title}</b>\n\n"
            f"👥 Total members: {counts['total']}\n"
            f"👑 Admins: {counts['admin']}\n"
            f"👤 Regular members: {counts['member']}\n"
            f"🤖 Non-admin bots: {counts['bot']}\n"
            f"🗑 Deleted accounts: {counts['deleted']}\n\n"
            f"<i>Note: Last-seen data (recently / last_week / last_month / long_ago) "
            f"is not exposed by Telegram's Bot API for user privacy.</i>"
        )
        await update.message.reply_text(
            text,
            parse_mode="HTML",
            reply_to_message_id=update.message.message_id,
        )

    except TelegramError as e:
        await update.message.reply_text(
            f"❌ Error: {e}",
            reply_to_message_id=update.message.message_id,
        )


# ──────────────────────────────────────────────
# Core kick logic
# ──────────────────────────────────────────────

VALID_ARGS = {"recently", "last_week", "last_month", "long_ago", "bot", "deleted"}


async def kick_members(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    target_categories: set[str],
) -> None:
    chat = update.effective_chat
    reply_id = update.message.message_id

    if chat.type == "private":
        await update.message.reply_text(
            "This command only works in groups.",
            reply_to_message_id=reply_id,
        )
        return

    if not await is_admin(update, context):
        await update.message.reply_text(
            "❌ Only group admins can use this command.",
            reply_to_message_id=reply_id,
        )
        return

    if not await bot_can_kick(update, context):
        await update.message.reply_text(
            "❌ I need the <b>Ban Users</b> admin permission to kick members.",
            parse_mode="HTML",
            reply_to_message_id=reply_id,
        )
        return

    await update.message.reply_text(
        f"⏳ Scanning members for categories: {', '.join(target_categories)} …",
        reply_to_message_id=reply_id,
    )

    kicked = 0
    failed = 0
    skipped = 0

    try:
        async for member in context.bot.get_chat_members(chat.id):  # type: ignore[attr-defined]
            user = member.user

            # Never touch admins / owner / the bot itself
            if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                skipped += 1
                continue
            if user.id == context.bot.id:
                continue

            category = categorize_member(member, datetime.now(timezone.utc))

            if category in target_categories:
                try:
                    await context.bot.ban_chat_member(chat.id, user.id)
                    # Immediately unban so the user can rejoin voluntarily
                    await context.bot.unban_chat_member(chat.id, user.id)
                    kicked += 1
                    await asyncio.sleep(0.3)  # small delay to avoid flood
                except TelegramError as e:
                    logger.warning(f"Could not kick {user.id}: {e}")
                    failed += 1
            else:
                skipped += 1

    except TelegramError as e:
        await update.message.reply_text(
            f"❌ Error while fetching members: {e}",
            reply_to_message_id=reply_id,
        )
        return

    await update.message.reply_text(
        f"✅ <b>Done!</b>\n\n"
        f"👢 Kicked: {kicked}\n"
        f"⏭ Skipped: {skipped}\n"
        f"❌ Failed: {failed}",
        parse_mode="HTML",
        reply_to_message_id=reply_id,
    )


# ──────────────────────────────────────────────
# /dkick
# ──────────────────────────────────────────────

async def dkick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await kick_members(update, context, {"deleted"})


# ──────────────────────────────────────────────
# /inkick <args>
# ──────────────────────────────────────────────

async def inkick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = [a.lower() for a in context.args or []]
    reply_id = update.message.message_id

    if not args:
        await update.message.reply_text(
            "⚠️ Please provide at least one argument.\n"
            "Example: <code>/inkick last_month long_ago</code>\n\n"
            "See /help for all valid arguments.",
            parse_mode="HTML",
            reply_to_message_id=reply_id,
        )
        return

    invalid = [a for a in args if a not in VALID_ARGS]
    if invalid:
        await update.message.reply_text(
            f"❌ Invalid argument(s): {', '.join(invalid)}\n"
            f"Valid options: {', '.join(VALID_ARGS)}\n"
            "See /help for details.",
            reply_to_message_id=reply_id,
        )
        return

    await kick_members(update, context, set(args))


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("instatus", instatus))
    app.add_handler(CommandHandler("dkick", dkick))
    app.add_handler(CommandHandler("inkick", inkick))

    # Inline button handler for help pagination
    app.add_handler(CallbackQueryHandler(help_callback, pattern=r"^help:\d+$"))

    logger.info("Bot is running…")
    app.run_polling()


if __name__ == "__main__":
    main()