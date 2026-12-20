# AMR GLORY — Live Indexer & Control Center

AMR ব্র্যান্ডে কাস্টমাইজ করা Python web application। এই ফোল্ডারে GitHub ও Railway-তে ডিপ্লয় করার জন্য প্রয়োজনীয় ফাইল আছে।

## পরিবর্তনগুলো

- ব্র্যান্ড নাম: `AMR`
- নতুন একাউন্ট নাম: `♡ᎷᎪΝΝᎪΝ♡` + ৪টি English letter/number (মোট ১২ character)
- Password/brand prefix: `AMR`
- `run.py`: `app.py` চালু করার wrapper
- V5 ম্যাচমেকিং লজিক অপরিবর্তিত; শুধু ব্র্যান্ডিং, অ্যাকাউন্ট নাম ও পাসওয়ার্ড প্রিফিক্স AMR করা হয়েছে
- `PORT` environment variable সাপোর্ট করে; ডিফল্ট পোর্ট `20000`

## লোকালি চালানোর নিয়ম

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

তারপর ব্রাউজারে খুলুন: `http://localhost:20000`

## GitHub-এ আপলোড করার নিয়ম

১. GitHub-এ একটি নতুন empty repository খুলুন (README/gitignore যোগ না করে)।

২. এই ফোল্ডারে নিচের কমান্ড চালান:

```bash
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git branch -M main
git push -u origin main
```

অথবা GitHub CLI ব্যবহার করলে:

```bash
gh auth login
gh repo create amr-glory --public --source=. --remote=origin --push
```

## Railway-তে ডিপ্লয় করার নিয়ম

১. [railway.app](https://railway.app) এ লগইন করে **New Project** → **Deploy from GitHub repo** সিলেক্ট করুন।

২. আপনার GitHub repository সিলেক্ট করুন। Railway `Dockerfile` ও `railway.json` দেখে অটোমেটিক বিল্ড করবে।

৩. **Variables** ট্যাবে গিয়ে যোগ করুন:
   - `PORT=20000` (অথবা Railway যে পোর্ট দেয় সেটা; অ্যাপ `PORT` env পড়ে)

৪. **Settings → Networking → Public Networking → Generate Domain** চাপুন। Target port হিসেবে `20000` দিন (অথবা আপনার সেট করা `PORT`)।

৫. ডিপ্লয় শেষ হলে Railway-র দেওয়া ডোমেইন লিংক দিয়ে অ্যাপ অ্যাক্সেস করা যাবে।

### Railway CLI দিয়ে (বিকল্প)

```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

## নিরাপত্তা নোট

- `users.json` ফাইলে আগের ইউজার/পাসওয়ার্ড হ্যাশ ও ডাটা আছে। পাবলিক রিপোজিটরি করলে এটি দেখা যাবে; ডিপ্লয়ের আগে ডিফল্ট পাসওয়ার্ড বদলে নিন।
- `app.py`, `br_engine.py` এখন প্লেইন সোর্স (V5); ম্যাচমেকিং লজিক পরিবর্তন করা হয়নি।
