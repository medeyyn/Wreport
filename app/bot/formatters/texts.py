"""Static bot texts. Owner: Medina."""

START_TEXT = (
    "👋 <b>Welcome to Wreport!</b>\n\n"
    "I send sales and payment analytics right here in Telegram.\n\n"
    "You're now subscribed to the daily report and payment alerts. "
    "Pick a period below or use /help to see all commands."
)

HELP_TEXT = (
    "<b>Commands</b>\n"
    "/start — subscribe and open the main menu\n"
    "/report — sales report (choose a period)\n"
    "/today — report for today\n"
    "/stop — unsubscribe from scheduled reports and alerts\n"
    "/help — this message\n\n"
    "The daily report is sent automatically at {report_time} ({timezone})."
)

STOP_TEXT = "🔕 You've been unsubscribed. Send /start to subscribe again."
CHOOSE_PERIOD_TEXT = "📅 Choose a report period:"
ACCESS_DENIED_TEXT = "⛔ Sorry, you don't have access to this bot."
