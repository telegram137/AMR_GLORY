# AMR GLORY — Live Indexer & Control Center

AMR GLORY ব্র্যান্ডে কাস্টমাইজ করা Python web application। এই রিপোজিটরিতে GitHub ও Railway-তে ডিপ্লয় করার জন্য প্রয়োজনীয় সব ফাইল আছে।

## ব্র্যান্ড ও অ্যাকাউন্ট পরিবর্তন

- **ব্র্যান্ড নাম:** `AMR` / `AMR GLORY`
- **লোগো:** নতুন AMR GOLORY লোগো ও PWA আইকন (`assets/`) সব জায়গায় ব্যবহার করা হয়েছে
- **নতুন গেস্ট অ্যাকাউন্ট নাম:** `♡ᎷᎪΝΝᎪΝ♡` + ৪টি English letter/number (মোট ১২ character)
- **পাসওয়ার্ড ফরম্যাট:** `AMR_<REGION>_XXXXX_XXXXX` (যেমন `AMR_BD_AB12C_9XYZ0`)
- **অ্যাকাউন্ট তৈরির পদ্ধতি:** TZRBHAI-এর সরাসরি গেস্ট রেজিস্ট্রেশন ও টোকেন গ্রান্ট পদ্ধতি (`guest_generator.py`) ব্যবহার করা হয়েছে
  - Guest Register: JSON + HMAC-SHA256 signature
  - Token Grant: form POST
  - সর্বোচ্চ ৫০টি worker একসাথে (কনকারেন্সি)
  - 429 রেট-লিমিটে ৭৫ সেকেন্ড পর্যন্ত backoff ও রিট্রাই
  - তৈরি না হলে সেই অ্যাকাউন্টের ক্রেডিট স্বয়ংক্রিয়ভাবে ফেরত
- **অ্যাডমিন ডিফল্ট পাসওয়ার্ড:** `AMRGLORY` (`ADMIN_PASSWORD` environment variable দিয়ে পরিবর্তন করা যায়)
- **ম্যাচমেকিং লজিক:** V5 অপরিবর্তিত; শুধু ব্র্যান্ডিং, অ্যাকাউন্ট নাম ও পাসওয়ার্ড ফরম্যাট AMR করা হয়েছে
- **`run.py`:** `app.py` চালু করার wrapper
- **`PORT`:** environment variable সাপোর্ট করে; ডিফল্ট পোর্ট `20000`

## ইউজার ডাটা ও নিরাপত্তা

- `users.json` (ইউজার ও পাসওয়ার্ড হ্যাশ) পাবলিক রিপোজিটরিতে রাখা হয় না এবং `.gitignore`-এ যোগ করা আছে
- অ্যাপ প্রথমবার চালু হলে নিজে থেকেই নতুন `users.json` তৈরি করে নেবে
- Railway-তে ডিপ্লয় করলে **Volume** যোগ করে মাউন্ট পথ `/app` দিন, যাতে ইউজার ও অ্যাকাউন্ট ডাটা রিস্টার্টে মুছে না যায়
- পাবলিক সাইটে ব্যবহারের আগে Railway-এর **Variables**-এ নিজের শক্তিশালী `ADMIN_PASSWORD` সেট করা ভালো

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

- URL: `https://<your-domain>/admin-panel`
- ডিফল্ট পাসওয়ার্ড: `AMRGLORY` (Railway-তে `ADMIN_PASSWORD` সেট করা থাকলে সেটাই প্রযোজ্য)
