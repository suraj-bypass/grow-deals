#!/usr/bin/env python3
"""
Grow Deals — A-to-Z Automated Price-Drop, Fake-MRP Filter & Telegram Alert Engine
Generates deals.json matching the Grow Deals static dashboard contract and sends
deduplicated Telegram alerts when new deals or deeper price drops are detected.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover
    BeautifulSoup = None  # type: ignore

IST = timezone(timedelta(hours=5, minutes=30))
MIN_DISCOUNT_PERCENT = 25

DEFAULT_WATCHLIST: List[Dict[str, Any]] = [
    {
        "id": "amz-boat-airdopes-141",
        "title": "boAt Airdopes 141 Bluetooth TWS Earbuds",
        "platform": "Amazon",
        "category": "Electronics",
        "product_url": "https://www.amazon.in/dp/B09N3ZNHTY",
        "image_url": "https://m.media-amazon.com/images/I/61KNJav3S9L._SX679_.jpg",
        "baseline_normal_price": 1299,
        "seed_deal_price": 499
    },
    {
        "id": "flp-noise-pulse-2-max",
        "title": "NoiseFit ColorFit Pulse 2 Max 1.85\" Smartwatch",
        "platform": "Flipkart",
        "category": "Electronics",
        "product_url": "https://www.flipkart.com/noisefit-colorfit-pulse-2-max-1-85-tft-display-bluetooth-calling-voice-assistant-smartwatch/p/itmacb353036720d",
        "image_url": "https://rukminim3.flixcart.com/image/480/480/xif0q/smartwatch/y/c/8/47-wrb-sw-colorfitpulse2max-std-blu-mid-blu-android-ios-noisefit-original-imahgz4hn2zgs5jg.jpeg?q=20",
        "baseline_normal_price": 1499
    },
    {
        "id": "flp-boat-stone-352",
        "title": "boAt Stone 352/350 10W Bluetooth Speaker",
        "platform": "Flipkart",
        "category": "Electronics",
        "product_url": "https://www.flipkart.com/boat-stone-352-350-up-12-hours-nonstop-playback-10-w-bluetooth-soundbar/p/itm067c71b511ee3",
        "image_url": "https://rukminim3.flixcart.com/image/480/480/xif0q/speaker/soundbar/v/t/d/stone-352-350-portable-speaker-with-10w-signature-sound-12-hrs-original-imahf7bpnh7e8ghz.jpeg?q=20",
        "baseline_normal_price": 1699
    },
    {
        "id": "flp-prestige-iris-750w",
        "title": "Prestige IRIS 750W Juicer Mixer Grinder (4 Jars)",
        "platform": "Flipkart",
        "category": "Home & Kitchen",
        "product_url": "https://www.flipkart.com/prestige-iris-3-stainless-steel-jar-1-juicer-750-mixer-grinder-3-jars-white-blue/p/itmcaa865f9a93f2",
        "image_url": "https://rukminim2.flixcart.com/image/480/480/xif0q/mixer-grinder-juicer/5/b/9/-original-imahbk3qpxsqbc8f.jpeg?q=80",
        "baseline_normal_price": 3199
    },
    {
        "id": "flp-milton-thermosteel-1000",
        "title": "MILTON Plain Lid 1000 ml Thermosteel Flask",
        "platform": "Flipkart",
        "category": "Home & Kitchen",
        "product_url": "https://www.flipkart.com/milton-plain-lid-1000-thermosteel-water-bottle-isi-certified-24-hr-hot-cold-ml-steel-flask/p/itm2a192e9630eef",
        "image_url": "https://rukminim2.flixcart.com/image/480/480/xif0q/bottle/v/8/k/1000-thermosteel-1-ec-tms-fis-0047-steelplainco-milton-original-imah3zwxxwggtg7z.jpeg?q=20",
        "baseline_normal_price": 1315
    },
    {
        "id": "flp-american-tourister-fizz-32l",
        "title": "AMERICAN TOURISTER Fizz 32L Backpack",
        "platform": "Flipkart",
        "category": "Bags & Luggage",
        "product_url": "https://www.flipkart.com/american-tourister-fizz-greyish-bue-32-l-backpack/p/itma32c3c9a7951a",
        "image_url": "https://rukminim3.flixcart.com/image/480/580/xif0q/backpack/i/0/i/-original-imahfskaqsdrrzjf.jpeg?q=20",
        "baseline_normal_price": 1299
    },
    {
        "id": "flp-campus-hurricane-shoes",
        "title": "CAMPUS HURRICANE Running Shoes For Men",
        "platform": "Flipkart",
        "category": "Footwear",
        "product_url": "https://www.flipkart.com/campus-hurricane-running-shoes-men/p/itm4d0125d9c2c65",
        "image_url": "https://rukminim3.flixcart.com/image/480/640/xif0q/shoe/6/n/g/9-6g-842-9-campus-bt-grn-blk-watermarked-original-imahhdjhbpncmxtz.jpeg?q=20",
        "baseline_normal_price": 1699
    },
    {
        "id": "flp-fastrack-bare-basic-watch",
        "title": "Fastrack Bare Basic Analog Watch For Men",
        "platform": "Flipkart",
        "category": "Watches",
        "product_url": "https://www.flipkart.com/fastrack-bare-basic-analog-watch-men/p/itmf3zhmr65wga32",
        "image_url": "https://rukminim3.flixcart.com/image/480/580/xif0q/watch/0/i/j/-original-imahfsze6gb5gz4u.jpeg?q=20",
        "baseline_normal_price": 2195
    }
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}


def now_ist_iso() -> str:
    return datetime.now(IST).replace(microsecond=0).isoformat()


def score_for_discount(discount_percent: int) -> Optional[str]:
    if discount_percent >= 60:
        return "Loot"
    if discount_percent >= 40:
        return "Hot"
    if discount_percent >= MIN_DISCOUNT_PERCENT:
        return "Good"
    return None


def parse_inr_price(text: str) -> Optional[int]:
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    if not cleaned:
        return None
    try:
        val = int(round(float(cleaned)))
        return val if val > 0 else None
    except ValueError:
        return None


def fetch_html(url: str, timeout: int = 12) -> Optional[str]:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            return resp.read().decode("utf-8", errors="ignore")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def extract_live_price(html: str, platform: str, baseline: Optional[int] = None) -> Optional[int]:
    """Live price nikalo: pehle site selectors, phir JSON-LD, phir meta/itemprop, phir ₹ regex.
    Sirf selectors par bharosa nahi karte — Flipkart/Amazon served HTML mein aksar
    price wale CSS class hi nahi hote, lekin JSON-LD mein offers.price hota hai."""
    if not html or BeautifulSoup is None:
        return None
    soup = BeautifulSoup(html, "html.parser")
    selectors_by_platform = {
        "Amazon": ["span.a-price-whole", "#priceblock_dealprice", "#priceblock_ourprice"],
        "Flipkart": ["div.Nx9bqj.CxhGGd", "div._30jeq3._16Jk6d"],
        "Myntra": ["span.pdp-price strong"],
        "Ajio": ["div.prod-sp"],
        "Meesho": ["h4[class*='Price']"],
    }
    for sel in selectors_by_platform.get(platform, []):
        node = soup.select_one(sel)
        if node and node.get_text(strip=True):
            price = parse_inr_price(node.get_text(strip=True))
            if price:
                return price
    # JSON-LD offers.price
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (ValueError, TypeError):
            continue
        candidates = data if isinstance(data, list) else [data]
        for cand in candidates:
            if not isinstance(cand, dict):
                continue
            offers = cand.get("offers")
            if isinstance(offers, dict):
                price = parse_inr_price(str(offers.get("price", "")))
                if price:
                    return price
            elif isinstance(offers, list):
                for offer in offers:
                    if isinstance(offer, dict):
                        price = parse_inr_price(str(offer.get("price", "")))
                        if price:
                            return price
    # meta / itemprop price
    for el in soup.select("[itemprop='price'], meta[itemprop='price']"):
        price = parse_inr_price(el.get("content") or el.get_text(" ", strip=True))
        if price:
            return price
    # Bounded ₹ scan — sirf Amazon ko chhodkar. Flipkart ke served HTML mein
    # na JSON-LD offers.price hota hai na price wale CSS class, isliye ₹ amounts
    # hi ekmatra source hain. Lekin PEHLA ₹ amount aksar MRP (Prestige: ₹6,295
    # jabki selling ~₹2,899) ya kisi aur size ka price (Campus: ₹759) hota hai.
    # Isliye sirf wahi amount lo jo baseline ke aas-paas ho (50%–105%): MRP,
    # EMI aur dusre variant ke daam reject ho jaate hain, sahi selling price
    # mil jaata hai. Amazon par ye scan bilkul band hai — uske block page par
    # bhi ₹999 jaisa amount mil gaya tha jabki asli price page par tha hi nahi.
    if platform == "Amazon":
        return None
    for m in re.finditer(r"₹\s*([0-9][0-9,]*)", soup.get_text(" ", strip=True)):
        price = parse_inr_price(m.group(1))
        if not price:
            continue
        if baseline:
            if price < 0.5 * baseline or price > 1.05 * baseline:
                continue
        return price
    return None


def load_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path: str, payload: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


def compute_normal_price(
    item: Dict[str, Any],
    live_price: Optional[int],
    history: Dict[str, List[int]],
) -> int:
    """Fake-MRP protection: use median observed price instead of inflated list MRP."""
    item_id = item["id"]
    prices = history.get(item_id, [])
    if live_price:
        prices = (prices + [live_price])[-30:]
        history[item_id] = prices
    baseline = int(item.get("baseline_normal_price") or 0)
    if len(prices) >= 3:
        median_price = int(round(statistics.median(prices)))
        return max(median_price, baseline) if baseline else median_price
    return baseline


def build_deal_entry(
    item: Dict[str, Any],
    deal_price: int,
    normal_price: int,
    detected_at: str,
) -> Optional[Dict[str, Any]]:
    if deal_price <= 0 or normal_price <= deal_price:
        return None
    discount_percent = round((normal_price - deal_price) / normal_price * 100)
    deal_score = score_for_discount(discount_percent)
    if deal_score is None:
        return None
    return {
        "id": str(item["id"]),
        "title": str(item["title"]),
        "platform": str(item["platform"]),
        "category": str(item.get("category", "General")),
        "image_url": str(item.get("image_url", "")),
        "normal_price": int(normal_price),
        "deal_price": int(deal_price),
        "discount_percent": int(discount_percent),
        "deal_score": deal_score,
        "product_url": str(item["product_url"]),
        "detected_at": detected_at,
    }


def format_telegram_message(deal: Dict[str, Any]) -> str:
    tag = (
        "🔥🔥 LOOT DEAL 🔥🔥"
        if deal["deal_score"] == "Loot"
        else ("🔥 HOT DEAL 🔥" if deal["deal_score"] == "Hot" else "✅ GOOD DEAL")
    )
    save = deal["normal_price"] - deal["deal_price"]
    return (
        f"{tag}\n\n"
        f"{deal['title']}\n\n"
        f"Deal Price: ₹{deal['deal_price']:,}\n"
        f"Normal Price: ₹{deal['normal_price']:,}\n"
        f"Bachat: ₹{save:,} ({deal['discount_percent']}% OFF)\n"
        f"Platform: {deal['platform']}\n\n"
        f"Grab Deal: {deal['product_url']}"
    )


def send_telegram_alerts(
    deals: List[Dict[str, Any]],
    alerted_path: str,
    timestamp: str,
) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram secrets not set; skipping alerts.")
        return 0

    alerted: Dict[str, Dict[str, Any]] = load_json(alerted_path, {})
    sent_count = 0
    api_url = f"https://api.telegram.org/bot{token}/sendMessage"

    for deal in deals:
        deal_id = deal["id"]
        prev = alerted.get(deal_id)
        # Alert only if never alerted OR price dropped further since last alert
        if prev and int(prev.get("deal_price", 0)) <= deal["deal_price"]:
            continue

        payload = urllib.parse.urlencode(
            {
                "chat_id": chat_id,
                "text": format_telegram_message(deal),
                "disable_web_page_preview": "false",
            }
        ).encode("utf-8")
        req = urllib.request.Request(api_url, data=payload, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    alerted[deal_id] = {
                        "deal_price": deal["deal_price"],
                        "alerted_at": timestamp,
                    }
                    sent_count += 1
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"Telegram alert failed for {deal_id}: {exc}")

    save_json(alerted_path, alerted)
    return sent_count


def run_engine(
    watchlist_path: str,
    history_path: str,
    output_path: str,
    alerted_path: str,
    seed_only: bool = False,
) -> Dict[str, Any]:
    watchlist = load_json(watchlist_path, DEFAULT_WATCHLIST)
    history: Dict[str, List[int]] = load_json(history_path, {})
    existing_feed = load_json(output_path, {"deals": []})
    existing_by_id = {d.get("id"): d for d in existing_feed.get("deals", []) if isinstance(d, dict)}

    deals: List[Dict[str, Any]] = []
    timestamp = now_ist_iso()

    for item in watchlist:
        live_price: Optional[int] = None
        if not seed_only:
            html = fetch_html(item["product_url"])
            live_price = extract_live_price(html, item["platform"], int(item.get("baseline_normal_price") or 0) or None) if html else None

        normal_price = compute_normal_price(item, live_price, history)

        if live_price is not None:
            prev = existing_by_id.get(item["id"])
            detected_at = (
                prev["detected_at"]
                if prev and prev.get("deal_price") == live_price and prev.get("detected_at")
                else timestamp
            )
            entry = build_deal_entry(item, live_price, normal_price, detected_at)
            if entry:
                deals.append(entry)
        elif seed_only and item.get("seed_deal_price"):
            entry = build_deal_entry(item, int(item["seed_deal_price"]), normal_price, timestamp)
            if entry:
                deals.append(entry)
        elif item["id"] in existing_by_id:
            # Scrape blocked/failed: preserve previous valid deal rather than wiping feed
            prev = existing_by_id[item["id"]]
            entry = build_deal_entry(
                item,
                int(prev.get("deal_price", 0)),
                int(prev.get("normal_price", normal_price)),
                str(prev.get("detected_at", timestamp)),
            )
            if entry:
                deals.append(entry)

    deals.sort(key=lambda d: (d["detected_at"], d["discount_percent"]), reverse=True)
    feed = {
        "last_updated": timestamp,
        "total_deals": len(deals),
        "deals": deals,
    }

    if not seed_only:
        save_json(history_path, history)
        sent = send_telegram_alerts(deals, alerted_path, timestamp)
        print(f"Telegram alerts sent: {sent}")
    save_json(output_path, feed)
    return feed


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Grow Deals deals.json feed and send Telegram alerts")
    parser.add_argument("--watchlist", default="watchlist.json", help="Path to watchlist JSON")
    parser.add_argument("--history", default="price_history.json", help="Path to price history JSON")
    parser.add_argument("--output", default="deals.json", help="Path to output deals.json")
    parser.add_argument("--alerted", default="alerted_deals.json", help="Path to alerted deals state JSON")
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Generate initial deals.json from watchlist seed prices without live scraping",
    )
    args = parser.parse_args()

    feed = run_engine(args.watchlist, args.history, args.output, args.alerted, seed_only=args.seed)
    print(f"Updated {args.output} with {feed['total_deals']} deals at {feed['last_updated']}")


if __name__ == "__main__":
    main()
