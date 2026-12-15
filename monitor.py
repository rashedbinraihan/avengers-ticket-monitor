import json, os, re, sys
from pathlib import Path
from datetime import datetime, timezone
import requests
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

SITE_URL = os.getenv("SITE_URL", "https://starcineplex.com/")
MOVIE_TITLE = os.getenv("MOVIE_TITLE", "Avengers: Doomsday")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
STATE = Path("state.json")
BOOKING_WORDS = ["book tickets", "buy tickets", "book now", "buy now", "select show", "showtime", "show times", "choose show"]
PROBE_URLS = [
    "https://starcineplex.com/",
    "https://starcineplex.com/movies/avengers-endgame-encore",
]


def send(msg):
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Missing Telegram secrets")
    r = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": msg},
        timeout=20,
    )
    r.raise_for_status()
    if not r.json().get("ok"):
        raise RuntimeError(r.text)


def probe():
    """Temporary diagnostic: prints what the site returns to this server."""
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(user_agent="Mozilla/5.0 TicketAvailabilityMonitor/1.0")
        for url in PROBE_URLS:
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except PlaywrightTimeoutError:
                    pass
                page.wait_for_timeout(1500)
                body = re.sub(r"\s+", " ", page.locator("body").inner_text(timeout=20000)).lower()
                words = [w for w in BOOKING_WORDS if w in body]
                blocked = [w for w in ("captcha", "access denied", "blocked", "cloudflare", "verify you are human", "forbidden") if w in body]
                print(f"PROBE url={url}")
                print(f"PROBE status={resp.status if resp else None} title={page.title()!r}")
                print(f"PROBE body_len={len(body)} endgame={'endgame' in body} doomsday={'doomsday' in body}")
                print(f"PROBE booking_words={words} blocked_words={blocked}")
                print(f"PROBE snippet={body[:300]!r}")
            except Exception as e:
                print(f"PROBE url={url} error={e}")
        b.close()


def inspect():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(user_agent="Mozilla/5.0 TicketAvailabilityMonitor/1.0")
        page.goto(SITE_URL, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except PlaywrightTimeoutError:
            pass
        page.wait_for_timeout(1000)
        body = re.sub(r"\s+", " ", page.locator("body").inner_text(timeout=20000)).lower()
        present = MOVIE_TITLE.lower() in body
        evidence = []
        if present:
            nodes = page.get_by_text(MOVIE_TITLE, exact=False)
            for i in range(min(nodes.count(), 10)):
                node = nodes.nth(i)
                for level in range(1, 7):
                    try:
                        section = node.locator("xpath=" + "/".join([".."] * level))
                        txt = re.sub(r"\s+", " ", section.inner_text(timeout=1200)).lower()
                        links = section.locator("a")
                        hrefs = [links.nth(j).get_attribute("href") for j in range(min(links.count(), 20))]
                        hrefs = [h for h in hrefs if h]
                        words = [w for w in BOOKING_WORDS if w in txt]
                        booklinks = [h for h in hrefs if any(k in h.lower() for k in ("ticket", "booking", "show", "checkout"))]
                        if words or booklinks:
                            evidence.append({"text": txt[:300], "words": words, "links": booklinks[:5] or hrefs[:5]})
                            break
                    except Exception:
                        pass
        b.close()
    return present, evidence


def main():
    if os.getenv("TEST_NOTIFICATION", "false").lower() == "true":
        send("🧪 TEST ALERT\nAvengers: Doomsday Telegram bot connected.\n" + SITE_URL)
        print("Test sent")
        return

    if os.getenv("PROBE", "1") == "1":
        probe()

    try:
        state = json.loads(STATE.read_text())
    except Exception:
        state = {"alerted": False}

    present, evidence = inspect()
    now = datetime.now(timezone.utc).isoformat()
    available = bool(present and evidence)
    changed = False

    if available and not state.get("alerted", False):
        ev = evidence[0]
        send(
            "🎟️ AVENGERS: DOOMSDAY — POSSIBLE TICKET RELEASE!\n\n"
            "Star Cineplex-এ মুভিটির সঙ্গে বুকিং/শো-সংক্রান্ত তথ্য পাওয়া গেছে। দ্রুত যাচাই করুন:\n"
            + SITE_URL
            + "\n\nধরা পড়া শব্দ: " + ", ".join(ev["words"])
            + "\nলিংক: " + ", ".join(ev["links"])
            + "\n\nDetected: " + now
        )
        state["alerted"] = True
        changed = True
        print("Alert sent")
    else:
        print(f"Checked: title={present}, booking evidence={len(evidence)}")

    status = "possible_ticket_release" if available else "not_detected"
    if state.get("last_status") != status:
        state["last_status"] = status
        state["last_changed"] = now
        changed = True

    if changed:
        STATE.write_text(json.dumps(state, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Monitor failed: {e}", file=sys.stderr)
        raise
