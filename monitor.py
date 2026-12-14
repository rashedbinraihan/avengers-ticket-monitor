import json
import os
import re
import sys
from pathlib import Path
from datetime import datetime, timezone

import requests
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

SITE_URL = os.getenv("SITE_URL", "https://starcineplex.com/")
MOVIE_TITLE = os.getenv("MOVIE_TITLE", "Avengers: Doomsday")
BOOKING_WORDS = [
    "book tickets", "buy tickets", "book now", "buy now",
    "select show", "showtime", "show times", "choose show",
]
STATE_FILE = Path("state.json")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
FORCE_TEST = os.getenv("TEST_NOTIFICATION", "false").lower() == "true"


def send_telegram(message: str) -> None:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID.")
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    response = requests.post(
        url,
        json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "disable_web_page_preview": False,
        },
        timeout=20,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram API error: {data}")


def read_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"alerted": False, "last_status": "unknown"}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def inspect_site():
    """Look for the target film and booking evidence in the rendered page."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            user_agent="Mozilla/5.0 (compatible; TicketAvailabilityMonitor/1.0)"
        )
        page.goto(SITE_URL, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except PlaywrightTimeoutError:
            pass
        page.wait_for_timeout(2500)

        title = MOVIE_TITLE.lower()
        body_text = page.locator("body").inner_text(timeout=20000)
        body_lower = re.sub(r"\s+", " ", body_text).lower()
        title_present = title in body_lower

        evidence = []
        if title_present:
            # Search the film's nearby card/section rather than relying on global
            # booking buttons, which could belong to another movie.
            title_nodes = page.locator("text=" + MOVIE_TITLE)
            count = min(title_nodes.count(), 10)
            for i in range(count):
                node = title_nodes.nth(i)
                for level in range(1, 7):
                    try:
                        ancestor = node.locator("xpath=" + "/".join([".."] * level))
                        text = re.sub(r"\s+", " ", ancestor.inner_text(timeout=1500)).lower()
                        links = ancestor.locator("a")
                        hrefs = []
                        for j in range(min(links.count(), 20)):
                            href = links.nth(j).get_attribute("href")
                            if href:
                                hrefs.append(href)
                        booking_words_found = [w for w in BOOKING_WORDS if w in text]
                        booking_links = [
                            h for h in hrefs
                            if any(k in h.lower() for k in ["ticket", "booking", "show", "checkout"])
                        ]
                        has_schedule = bool(re.search(r"\b(\d{1,2}:\d{2}\s*(am|pm)?|today|tomorrow|december|january)\b", text))
                        if booking_words_found or booking_links or has_schedule:
                            evidence.append({
                                "text": text[:700],
                                "links": booking_links[:5] or hrefs[:5],
                                "keywords": booking_words_found,
                                "schedule": has_schedule,
                            })
                            break
                    except Exception:
                        continue

        browser.close()

    available = bool(title_present and evidence)
    return {
        "available": available,
        "title_present": title_present,
        "evidence": evidence[:3],
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "page_url": SITE_URL,
    }


def main():
    state = read_state()
    result = inspect_site()

    if FORCE_TEST:
        send_telegram(
            "🧪 TEST ALERT\nAvengers: Doomsday Ticket Alert Bot is connected.\n"
            "Monitoring: " + SITE_URL
        )
        print("Test notification sent.")
        return

    if result["available"] and not state.get("alerted", False):
        details = []
        for item in result["evidence"]:
            if item.get("links"):
                details.extend(item["links"])
        link_text = "\n".join(dict.fromkeys(details)) if details else SITE_URL
        message = (
            "🎟️ AVENGERS: DOOMSDAY — POSSIBLE TICKET RELEASE!\n\n"
            "Star Cineplex-এর সাইটে মুভিটির সঙ্গে বুকিং/শো-সংক্রান্ত তথ্য পাওয়া গেছে। "
            "দ্রুত যাচাই করে টিকিট বুক করুন:\n\n"
            f"{SITE_URL}\n\n"
            f"Detected: {result['checked_at']}"
        )
        send_telegram(message)
        state["alerted"] = True
        state["last_status"] = "possible_ticket_release"
        print("Ticket-release alert sent.")
    else:
        state["last_status"] = (
            "possible_ticket_release" if result["available"]
            else "coming_soon_or_not_detected"
        )
        print(
            f"Checked: title_present={result['title_present']}, "
            f"booking_evidence={len(result['evidence'])}, "
            f"available={result['available']}"
        )

    state["last_checked"] = result["checked_at"]
    save_state(state)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Monitor failed: {exc}", file=sys.stderr)
        raise
