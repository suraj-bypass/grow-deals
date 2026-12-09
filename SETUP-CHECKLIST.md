# Grow Deals — Setup Checklist ✅

Har step complete hone par `[ ]` ko `[x]` kar do. Copy-paste karke apne notes mein bhi rakh sakte ho.

## Step 1 — Repo Structure Set Karo ✅ (pehle se done)
- [x] `index.html` repo root par hai
- [x] `deal_engine.py` repo root par hai
- [x] `deals.json` repo root par hai
- [x] `.github/workflows/update-deals.yml` sahi path par hai
- [x] `watchlist.json` repo mein hai; boAt ki image remote Amazon URL se aati hai
- [ ] Zip ko GitHub par naye repo mein upload kar diya
- **Verify:** GitHub repo kholo — charon files sahi path par visible hain.

## Step 2 — Watchlist & Images Update Karo
- [x] boAt Airdopes 141 ka real product URL `watchlist.json` mein hai
- [x] boAt ki real image remote Amazon URL (`m.media-amazon.com/.../51HBom8xz7L._SL1500_.jpg`) par hai
- [ ] Apne real products `watchlist.json` mein add kiye (sirf real product URLs + real image URLs)
- **Verify:** Har product ka valid `https://` product_url aur `https://` image_url set hai.
  Demo deals ke placeholder images (`placehold.co`) aur platform-homepage links
  real nahi hain — unhe replace karna hai, engine par bharosa mat karo.

## Step 3 — GitHub Actions Permissions On Karo
- [ ] GitHub repo kholo → **Settings** (upar right)
- [ ] Left menu → **Actions** → **General**
- [ ] Neeche **Workflow permissions** section mein **"Read and write permissions"** select karo
- [ ] **Save** dabao
- **Verify:** Settings → Actions → General mein "Read and write permissions" saved dikh raha hai.
  (Iske bina bot `deals.json` commit/push nahi kar payega.)

## Step 4 — Cron Workflow Test Karo
- [ ] GitHub repo → **Actions** tab kholo
- [ ] Left side **"Update Grow Deals Feed"** workflow select karo
- [ ] **Run workflow** button dabao → **Run workflow** confirm karo
- [ ] Workflow run **green (✓ pass)** hua
- [ ] Uske baad `deals.json` mein naya commit dikh raha hai
- **Verify:** Workflow green pass hua aur `deals.json` commit hua.
  Uske baad cron har **15 minute** (`*/15 * * * *`) mein khud chalega.
- [ ] (Optional) Secrets set kiye: **Settings → Secrets and variables → Actions** →
  `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (alerts ke liye), `SCRAPER_API_KEY` (optional)

## Step 5 — Static Hosting Live Karo (GitHub Pages)
- [ ] GitHub repo → **Settings** → **Pages** (left menu)
- [ ] **Build and deployment → Source:** **Deploy from a branch** select karo
- [ ] **Branch:** `main` + folder `/ (root)` select karke **Save** karo
- [ ] 1–2 minute ruko, phir Pages par dikh raha live URL kholo
- **Verify:** Live URL par footer mein status **"LIVE"** dikh raha hai aur deals render ho rahe hain.
  (Agar "SNAPSHOT" dikhe to `deals.json` abhi fetch nahi ho raha — Step 4 dobara check karo.)

---
**Cron note:** Purani handoff mein 10 min likha tha, latest sheet mein 15 min hai — is repo mein **15 min** use hua hai.
