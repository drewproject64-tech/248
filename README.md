# 248 Telegram bot

**Bot name** 248  
**Username** @X248toolbot  
**Destination** https://t.me/X248toolbot

248 provides three tools directly in a private Telegram chat.

| Button | Example | Result |
| --- | --- | --- |
| Word Counter | `Hello Telegram` | 2 words, 14 characters including the space |
| Calculator | `125 * 4` | 500 |
| Unit Converter | `25 C to F` | 77 F |

## Activate

1. In [@BotFather](https://t.me/BotFather), use `/newbot` with the name **248** and username **X248toolbot**. If you own that username already, use its existing bot token.
2. Set the bot's profile picture in BotFather using the included `profile.png`.
3. Set `TELEGRAM_BOT_TOKEN` as a private environment variable on your host. The bot checks that the token belongs to the intended username and sets its name, About text, description, and commands on startup.
4. Run `python3 bot.py` with Python 3.10 or later. The code uses only Python's standard library. Use one always-on process. For a local test on Bash, enter the token with `read -rsp 'Bot token: ' TELEGRAM_BOT_TOKEN` and then run `export TELEGRAM_BOT_TOKEN` before starting the bot.
5. Open the bot in Telegram on mobile and desktop. Tap **Start**, try all three buttons with the examples above, and verify the profile image and description appear before submitting the ad.

If reusing a bot that already has a running backend or webhook, switch off the previous backend before starting this one. The active tool selection resets when the bot restarts. The bot has no database.

## Telegram Ads copy

**Ad title** 248

**Ad text**

Count words and characters, do quick calculations, and convert length, weight, and temperature units with 248 in Telegram.

**URL** https://t.me/X248toolbot

[Telegram Ad Policies and Guidelines](https://ads.telegram.org/guidelines)
