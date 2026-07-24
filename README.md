# KickBot – Telegram Inactive Member Remover

A Telegram bot similar to @KickTheDeletedBot that removes deleted accounts and inactive members from your groups.

---

## Setup

### 1. Create a Bot via BotFather

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the **token** you receive

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Add your token

Open `bot.py` and replace:
```python
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
```
with your actual token.

### 4. Run the bot

```bash
python bot.py
```

---

## Add Bot to Your Group

1. Add the bot to your Telegram group
2. Promote it as **Admin** with the **Ban Users** permission enabled
3. Use the commands below

---

## Commands

| Command | Description |
|---|---|
| `/start` | Check if bot is alive |
| `/help` | Show help & usage |
| `/instatus` | Show member status counts in the group |
| `/dkick` | Kick all deleted accounts |
| `/inkick <args>` | Kick members by status category |

### `/inkick` Arguments

| Argument | Meaning |
|---|---|
| `recently` | Online 1 second – 2-3 days ago |
| `last_week` | Online 2-3 to 7 days ago |
| `last_month` | Online 6-7 days to a month ago |
| `long_ago` | Offline more than a month (+ deleted) |
| `bot` | Non-admin bots |
| `deleted` | Deleted Telegram accounts |

### Examples

```
/inkick last_month long_ago   → Kick users offline > 6-7 days
/inkick long_ago              → Kick members offline > 1 month + deleted accounts
/inkick bot                   → Kick all non-admin bots
/inkick deleted               → Kick deleted accounts (same as /dkick)
/dkick                        → Kick deleted accounts
```

---

## Important Notes

- **Telegram's Bot API does NOT expose last-seen timestamps** for regular users (privacy policy). The `recently`, `last_week`, `last_month`, and `long_ago` categories require you to track activity yourself (e.g., log message timestamps in a database).
- The bot **can** detect: deleted accounts, bots, and admins out of the box.
- To track inactivity, add a `MessageHandler` that logs `{user_id: last_seen_datetime}` to a local SQLite or Redis database, then update `categorize_member()` accordingly.

---

## License

MIT – free to use and modify.
