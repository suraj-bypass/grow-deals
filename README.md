# Grow Deals — Live Price-Drop Tracker

Amazon India, Flipkart, Meesho, Myntra aur Ajio par real price drops detect karke
live dikhane wala tracker. Dashboard har 2 minute mein `deals.json` fetch karta hai
aur footer mein **LIVE / SNAPSHOT** status dikhata hai.

## Repo mein kya hai

| File | Kaam |
|---|---|
| `index.html` | Mobile-first live deals dashboard (filters, search, dark/light, Copy Post) |
| `deals.json` | Live feed — `{last_updated, total_deals, deals: [...]}` |
| `deal_engine.py` | Price-drop checker — watchlist padhta hai, live price nikaalta hai, deals.json update karta hai, Telegram alert bhejta hai |
| `watchlist.json` | Jin products par nazar rakhni hai (abhi sirf verified boAt Airdopes 141) |
| `alerted_state.json` | Engine banata hai — ek hi price par dobara alert nahi bhejta |
| `.github/workflows/update-deals.yml` | Har 15 minute mein engine chalane wala GitHub Actions cron |
| boAt image (remote Amazon URL) | boAt Airdopes 141 ki real product image — `https://m.media-amazon.com/images/I/51HBom8xz7L._SL1500_.jpg` |

## Setup — 5 steps (kram se)

### Step 1 — Repo structure ✅ (ye package mein ho gaya)
`index.html`, `deal_engine.py`, `deals.json` repo root par hain aur
`.github/workflows/update-deals.yml` sahi path par hai. Is zip ko GitHub par
naye repo mein upload kar do.

### Step 2 — Watchlist & Images ✅ (boAt ho gaya, baaki aapko karna hai)
`watchlist.json` mein abhi sirf **ek verified product** hai — boAt Airdopes 141
(₹1,299 normal → deal price live check hoga), uski real Amazon image
remote Amazon URL par hai (local copy zip mein `assets/` folder mein bhi hai).
- Naye products `watchlist.json` mein add karo — sirf **real product URLs**
  (Amazon/Flipkart product page ka link) aur **real image URLs** daalo.
- `deals.json` ki baaki 12 demo deals ke `image_url` abhi **placeholder**
  (`placehold.co`) hain aur unke `product_url` sirf platform homepage hain —
  ye demo ke liye hain, inhe real product links **mat samjho**. Engine jab
  real deals detect karega, tab ye demo deals dheere-dheere feed se hatengi
  (engine max 50 deals rakhta hai, naye upar aate hain).

### Step 3 — GitHub Actions permissions (aapko karna hai)
Repo ke **Settings → Actions → General → Workflow permissions** mein
**"Read and write permissions"** select karke Save karo — taaki bot
`deals.json` commit aur push kar sake.

### Step 4 — Cron workflow test (aapko karna hai)
**Actions tab → "Update Grow Deals Feed" → Run workflow** manually chalao.
Workflow green pass hona chahiye aur `deals.json` mein naya commit dikhna
chahiye. Uske baad cron har 15 minute mein khud chalega.

### Step 5 — Static hosting / GitHub Pages (aapko karna hai)
**Settings → Pages → Deploy from branch** (main branch, root `/`) select karo.
Live URL kholo aur verify karo ki footer mein status **"LIVE"** dikh raha hai
aur deals render ho rahe hain.

## Secrets (env vars)

Repo ke **Settings → Secrets and variables → Actions** mein add karo:

| Secret | Zaroori? | Kaam |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Haan (alerts ke liye) | Telegram bot token |
| `TELEGRAM_CHAT_ID` | Haan (alerts ke liye) | Channel/group/chat ID jahan alert jaye |
| `SCRAPER_API_KEY` | Nahi (optional) | ScraperAPI key — set ho to scraping usse hoga |

Secrets set nahi hain to engine phir bhi chalega — Telegram alerts bas skip ho jayenge.

## Deal scoring (fake-MRP filter)

Engine sirf tabhi deal maanta hai jab discount **≥ 25%** ho:
**Good ≥ 25% · Hot ≥ 40% · Loot ≥ 60%**. Isse kam discount wali deals drop ho jaati hain.

## Cron note — 15 min vs 10 min

⚠️ Ek purani handoff sheet mein cron **10 minute** (`*/10`) likha tha, lekin
latest setup sheet (PDF) mein **15 minute** (`*/15 * * * *`) likha hai.
Is repo mein **15 minute** use kiya gaya hai — latest sheet ko final maana gaya hai.
Agar 10 minute chahiye to `.github/workflows/update-deals.yml` mein cron line badal do.

## Steps 3–5 aapko kyun karne hain

Ye steps aapke **apne GitHub account** mein karne hote hain (permissions,
manual workflow run, Pages deploy) — ye yahan se nahi kiye ja sakte.
Upar diye gaye exact click paths follow karo, aur `SETUP-CHECKLIST.md`
mein har step ko tick karte jao.
