#!/usr/bin/env python3
"""Grow Deals — price-drop checker engine.

Watchlist (watchlist.json) ke har product ka live price fetch karta hai,
normal_price se discount nikaalta hai, aur sirf genuine deals (>= 25%
discount) ko deals.json mein likhta hai. Naye deals par Telegram alert bhejta hai.

Usage:
    python deal_engine.py            # normal run: deals.json + alerted_state.json update karega
    python deal_engine.py --dry-run  # kuch bhi write/send nahi karega, sirf batayega kya karta

Environment variables (GitHub repo: Settings > Secrets and variables > Actions):
    TELEGRAM_BOT_TOKEN   Telegram bot ka token (alerts ke liye; na ho to alerts skip)
    TELEGRAM_CHAT_ID     Telegram channel/group/chat ki ID (alerts ke liye)
    SCRAPER_API_KEY      (optional) ScraperAPI key — set ho to requests ScraperAPI
                         ke through jaayengi, warna seedha product page fetch hoga

Files:
    watchlist.json       input — [{id, title, platform, category, product_url,
                         image_url, normal_price}]
    deals.json           output — {last_updated, total_deals, deals: [...]}
    alerted_state.json   state — {deal_id: deal_price} (ek hi price par dobara alert nahi)

Deal scoring (fake-MRP filter): discount < 25% wali deals drop kar di jaati hain.
    Good >= 25%, Hot >= 40%, Loot >= 60%.

Dependencies: requests, beautifulsoup4 (pip install requests beautifulsoup4)
Python 3.11+ (stdlib ke alawa sirf ye do packages).
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_PATH = BASE_DIR / "watchlist.json"
DEALS_PATH = BASE_DIR / "deals.json"
STATE_PATH = BASE_DIR / "alerted_state.json"

IST = timezone(timedelta(hours=5, minutes=30))
MAX_DEALS = 50
TIMEOUT = 15
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# Price nikaalne ke common selectors — pehle JSON-LD, phir site-specific, phir generic.
PRICE_SELECTORS = [
    "#priceblock_ourprice", "#priceblock_dealprice", ".a-price .a-offscreen",
    "span.a-price-whole",
    "._30jeq3", "._16Jk6d", ".Nx9bqj",  # Flipkart
    ".pdp-price", ".pdp-selling-price",  # Myntra
    "._1Z5y8e",  # Ajio (approx; JSON-LD usually wins)
    "[data-testid='product-price']",
    ".price", "[itemprop='price']",
]


def now_ist_iso() -> str:
    return datetime.now(IST).isoformat()


def deal_score(discount_percent: int) -> str:
    if discount_percent >= 60:
        return "Loot"
    if discount_percent >= 40:
        return "Hot"
    return "Good"


def load_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[warn] {path.name} load nahi hua ({e}); default use kar raha hoon.", file=sys.stderr)
        return default


def save_json(path: Path, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def parse_price_text(text: str):
    """'₹1,299.00' / 'Rs. 499' / '1,299' -> float, ya None."""
    if not text:
        return None
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    # Indian format "1,29,900" -> commas hataane ke baad theek ho jaata hai
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if value > 0 else None


def extract_price_from_json_ld(soup: BeautifulSoup):
    """JSON-LD <script type='application/ld+json'> mein offers.price dhoondho."""
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        candidates = data if isinstance(data, list) else [data]
        for item in candidates:
            if not isinstance(item, dict):
                continue
            offers = item.get("offers")
            if isinstance(offers, dict):
                price = parse_price_text(str(offers.get("price", "")))
                if price:
                    return price
            elif isinstance(offers, list):
                for offer in offers:
                    if isinstance(offer, dict):
                        price = parse_price_text(str(offer.get("price", "")))
                        if price:
                            return price
    return None


def extract_price(soup: BeautifulSoup):
    price = extract_price_from_json_ld(soup)
    if price:
        return price
    for selector in PRICE_SELECTORS:
        el = soup.select_one(selector)
        if el:
            price = parse_price_text(el.get("content") or el.get_text(" ", strip=True))
            if price:
                return price
    # Last resort: poore page mein pehla bada ₹ amount
    text = soup.get_text(" ", strip=True)
    for m in re.finditer(r"₹\s*([\d,]+(?:\.\d{1,2})?)", text):
        price = parse_price_text(m.group(1))
        if price:
            return price
    return None


def fetch_html(url: str):
    """Live page fetch karo. SCRAPER_API_KEY set ho to ScraperAPI se."""
    api_key = os.environ.get("SCRAPER_API_KEY", "").strip()
    target = url
    if api_key:
        target = (
            "http://api.scraperapi.com/?api_key=" + api_key
            + "&url=" + requests.utils.quote(url, safe="")
        )
    resp = requests.get(target, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.text


def send_telegram_alert(deal: dict, dry_run: bool) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("  [telegram] TOKEN/CHAT_ID set nahi hai — alert skip.")
        return False
    message = (
        f"🔥 *{deal['deal_score']} DEAL — {deal['discount_percent']}% OFF*\n\n"
        f"*{deal['title']}*\n"
        f"Platform: {deal['platform']} | {deal['category']}\n"
        f"Normal: ₹{deal['normal_price']:,} → Deal: *₹{deal['deal_price']:,}*\n"
        f"Bachat: ₹{deal['normal_price'] - deal['deal_price']:,}\n\n"
        f"[Check Deal]({deal['product_url']})"
    )
    if dry_run:
        print("  [telegram] DRY-RUN — ye alert bhejta:\n" + message)
        return True
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        print("  [telegram] Alert bhej diya.")
        return True
    except Exception as e:  # noqa: BLE001 — Telegram fail hone par engine nahi rukna chahiye
        print(f"  [telegram] Alert fail: {e}", file=sys.stderr)
        return False


def check_product(product: dict):
    """Ek product ka live price check karo. Deal mile to deal dict, warna None."""
    pid = product.get("id", "?")
    url = product.get("product_url", "")
    normal = product.get("normal_price") or product.get("baseline_normal_price")
    if not url or not normal:
        print(f"[{pid}] skip — product_url ya normal_price missing.")
        return None
    print(f"[{pid}] {product.get('title', '')[:60]} — {url}")
    try:
        html = fetch_html(url)
    except Exception as e:  # noqa: BLE001 — ek product fail ho to baaki chalte rahein
        print(f"  [skip] fetch fail: {e}", file=sys.stderr)
        return None
    try:
        soup = BeautifulSoup(html, "html.parser")
        live_price = extract_price(soup)
    except Exception as e:  # noqa: BLE001
        print(f"  [skip] parse fail: {e}", file=sys.stderr)
        return None
    if live_price is None:
        print("  [skip] price nahi mila page par.")
        return None
    live_price = int(round(live_price))
    discount = round((normal - live_price) / normal * 100)
    print(f"  live ₹{live_price:,} vs normal ₹{normal:,} → {discount}%")
    if discount < 25:
        print("  [drop] 25% se kam discount — fake-MRP filter.")
        return None
    return {
        "id": pid,
        "title": product.get("title", pid),
        "platform": product.get("platform", "Amazon"),
        "category": product.get("category", "General"),
        "image_url": product.get("image_url", ""),
        "normal_price": int(normal),
        "deal_price": live_price,
        "discount_percent": discount,
        "deal_score": deal_score(discount),
        "product_url": url,
        "detected_at": now_ist_iso(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Grow Deals price-drop checker")
    parser.add_argument("--dry-run", action="store_true",
                        help="kuch bhi write/send mat karo, sirf dikhayo kya hota")
    args = parser.parse_args()

    watchlist = load_json(WATCHLIST_PATH, [])
    if not isinstance(watchlist, list) or not watchlist:
        print("[error] watchlist.json khaali hai ya list nahi hai — kuch check nahi karna.")
        return 0

    existing = load_json(DEALS_PATH, {"last_updated": None, "total_deals": 0, "deals": []})
    old_deals = existing.get("deals", []) if isinstance(existing, dict) else []
    alerted = load_json(STATE_PATH, {})
    if not isinstance(alerted, dict):
        alerted = {}

    new_deals = []
    for product in watchlist:
        deal = check_product(product)
        if deal is None:
            continue
        new_deals.append(deal)
        already = alerted.get(deal["id"])
        if already == deal["deal_price"]:
            print(f"  [alert] {deal['id']} isi price par pehle alert ho chuka — dobara nahi.")
        else:
            send_telegram_alert(deal, args.dry_run)
            if not args.dry_run:
                alerted[deal["id"]] = deal["deal_price"]

    # Merge: naye deals upar, purane neeche, id se dedupe, max 50
    merged, seen = [], set()
    for deal in new_deals + old_deals:
        if deal.get("id") in seen:
            continue
        seen.add(deal.get("id"))
        merged.append(deal)
    merged = merged[:MAX_DEALS]

    if args.dry_run:
        print(f"\n[DRY-RUN] {len(new_deals)} nayi deal(s) milti, total {len(merged)} hoti.")
        print("[DRY-RUN] deals.json / alerted_state.json change NAHI hue, Telegram NAHI bheja.")
        return 0

    save_json(DEALS_PATH, {
        "last_updated": now_ist_iso(),
        "total_deals": len(merged),
        "deals": merged,
    })
    save_json(STATE_PATH, alerted)
    print(f"\nDone: {len(new_deals)} nayi deal(s), total {len(merged)} deals deals.json mein.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
