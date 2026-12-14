# Avengers Doomsday Telegram Alert (GitHub Actions, ~1 minute checks)

Public repo + Secrets: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID.
Workflow runs every 5 minutes and checks 5 times per run (55 seconds apart).
Test: Actions -> Run workflow -> test_notification = true.
