# AMR GLORY — Live Indexer & Control Center

AMR GLORY ব্র্যান্ডে কাস্টমাইজ করা Python web application। এই রিপোজিটরিতে GitHub ও Railway-তে ডিপ্লয় করার জন্য প্রয়োজনীয় সব ফাইল আছে।

## ব্র্যান্ড ও অ্যাকাউন্ট পরিবর্তন

- **ব্র্যান্ড নাম:** `AMR` / `AMR GLORY`
- **লোগো ও আইকন:** `assets/guild-emblem.png` ও অন্যান্য AMR আইকন সব জায়গায় ব্যবহার করা হয়েছে
- **নতুন গেস্ট অ্যাকাউন্ট নাম:** `♡ᎷᎪΝΝᎪΝ♡` + ৪টি English letter/number (মোট ১২ character)
- **পাসওয়ার্ড ফরম্যাট:** `AMR` প্রিফিক্সসহ ১৬ ক্যারেক্টার uppercase letter/number (যেমন `AMR8752C1BCC1C04`)
- **অ্যাকাউন্ট তৈরির পদ্ধতি:** দ্রুত সরাসরি গেস্ট রেজিস্ট্রেশন ও অটো-অ্যাক্টিভেশন ইঞ্জিন (`guest_generator.py`)
  - Guest Register (HMAC-SHA256 signed JSON) → Token Grant → MajorRegister → MajorLogin → GetLoginData → Newbie Onboarding
  - একাধিক region profile ও device profile fallback
  - প্রয়োজন হলে `proxy.txt` / `proxies.txt` সাপোর্ট; না থাকলে direct mode
  - তৈরি হওয়া অ্যাকাউন্ট `accounts.json`-এ সংরক্ষিত হয় এবং বট লঞ্চের জন্য প্রস্তুত থাকে
  - তৈরি না হলে সেই অ্যাকাউন্টের ক্রেডিট স্বয়ংক্রিয়ভাবে ফেরত
- **ওয়েব পোর্টাল:** একই সাইটে লগইন/সাইন-আপ, ইউজার ড্যাশবোর্ড, লাইভ ক্ল্যান ইনডেক্সার, অ্যাডমিন প্যানেল ও স্কোয়াড লঞ্চ
- **অ্যাডমিন/ওনার ডিফল্ট পাসওয়ার্ড:** `AMRGLORY` (`ADMIN_PASSWORD` / `OWNER_PASSWORD` environment variable দিয়ে পরিবর্তন করা যায়)
- **ব্র্যান্ডিং ও ম্যাচমেকিং:** BR Rank Glory ইঞ্জিন ও স্কোয়াড লঞ্চ সিস্টেমের সাথে AMR ব্র্যান্ডিং, অ্যাকাউন্ট নাম ও পাসওয়ার্ড ফরম্যাট যুক্ত করা হয়েছে
- **`run.py`:** `app.py` চালু করার wrapper
- **`PORT`:** environment variable সাপোর্ট করে; ডিফল্ট পোর্ট `20000`

## ইউজার ডাটা ও নিরাপত্তা

- `users.json`, `accounts.json`, `devices.json`, `token_cache.json`-এর মতো রানটাইম ডাটা `.gitignore`-এ রাখা হয়েছে
- অ্যাপ প্রথমবার চালু হলে নিজে থেকেই নতুন `users.json` তৈরি করে নেবে
- Railway-তে ডিপ্লয় করলে **Volume** যোগ করে মাউন্ট পথ `/app` দিন, যাতে ইউজার ও অ্যাকাউন্ট ডাটা রিস্টার্টে মুছে না যায়
- পাবলিক সাইটে ব্যবহারের আগে Railway-এর **Variables**-এ নিজের শক্তিশালী `ADMIN_PASSWORD` / `OWNER_PASSWORD` সেট করা ভালো

## লোকালি চালানোর নিয়ম

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

তারপর ব্রাউজারে খুলুন: `http://localhost:20000`

## GitHub-এ আপলোড করার নিয়ম

```bash
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git branch -M main
git push -u origin main
```

## Railway-তে ডিপ্লয় করার নিয়ম

১. [railway.app](https://railway.app)-তে লগইন করে **New Project** → **Deploy from GitHub repo** সিলেক্ট করুন।

২. `telegram137/AMR_GLORY` রিপোজিটরি সিলেক্ট করুন। Railway `Dockerfile` ও `railway.json` দেখে অটোমেটিক বিল্ড করবে।

৩. **Variables** ট্যাবে গিয়ে যোগ করুন:
   - `PORT=20000` (অথবা Railway যে পোর্ট দেয়)
   - `ADMIN_PASSWORD=<আপনার শক্তিশালী পাসওয়ার্ড>` (ঐচ্ছিক, ডিফল্ট `AMRGLORY`)
   - `OWNER_PASSWORD=<আপনার শক্তিশালী ওনার পাসওয়ার্ড>` (ঐচ্ছিক, ডিফল্ট `AMRGLORY`)

৪. **Settings → Networking → Public Networking → Generate Domain** চাপুন। Target port হিসেবে `20000` দিন (অথবা আপনার সেট করা `PORT`)।

৫. ডিপ্লয় শেষ হলে Railway-র দেওয়া ডোমেইন লিংক দিয়ে অ্যাপ অ্যাক্সেস করা যাবে।

### Railway CLI দিয়ে (বিকল্প)

```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

## অ্যাডমিন প্যানেলে ঢোকার নিয়ম

- URL: `https://<your-domain>/` → **Admin Panel** বাটন, অথবা সরাসরি `https://<your-domain>/admin-panel`
- ডিফল্ট পাসওয়ার্ড: `AMRGLORY` (Railway-তে `ADMIN_PASSWORD` / `OWNER_PASSWORD` সেট করা থাকলে সেটাই প্রযোজ্য)
