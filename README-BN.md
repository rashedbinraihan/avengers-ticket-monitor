# Avengers: Doomsday — Star Cineplex Telegram Ticket Alert

এই প্রজেক্ট Star Cineplex-এর ওয়েবসাইট পর্যবেক্ষণ করে Avengers: Doomsday-এর সঙ্গে শো/বুকিং-সংক্রান্ত তথ্য পাওয়া গেলে Telegram-এ সতর্কবার্তা পাঠায়।

## গুরুত্বপূর্ণ সীমাবদ্ধতা
- এটি অফিসিয়াল Star Cineplex API নয়; ওয়েবপেজের দৃশ্যমান তথ্য পরীক্ষা করে।
- বুকিং-সংক্রান্ত তথ্য শনাক্ত হলেই এটি **সম্ভাব্য টিকিট রিলিজ** হিসেবে সতর্ক করবে। ভুল অ্যালার্ট এড়াতে প্রথম নোটিফিকেশনের লিংকে গিয়ে নিজে যাচাই করুন।
- GitHub Actions প্রতি ৫ মিনিটে চালানোর জন্য নির্ধারিত। GitHub schedule দেরি করতে পারে; তাই এটি সেকেন্ড-টু-সেকেন্ড বা নিশ্চিত instant alert নয়।
- Star Cineplex ওয়েবসাইটের কাঠামো বদলালে monitor.py আপডেট লাগতে পারে।
- এটি কোনো টিকিট স্বয়ংক্রিয়ভাবে কিনবে না এবং আপনার পেমেন্ট তথ্য ব্যবহার করবে না।

## ১. Telegram Bot তৈরি
1. Telegram-এ `@BotFather` খুলুন।
2. `/newbot` পাঠিয়ে নির্দেশনা অনুসরণ করুন।
3. BotFather যে bot token দেবে সেটি গোপন রাখুন। কাউকে পাঠাবেন না।
4. নতুন বটের সঙ্গে Telegram-এ `/start` লিখে মেসেজ দিন।
5. নিজের Telegram Chat ID পেতে `@userinfobot`-এ `/start` পাঠাতে পারেন।

## ২. GitHub-এ প্রজেক্ট আপলোড
1. GitHub-এ নতুন **Private repository** তৈরি করুন।
2. এই ZIP extract করে সব ফাইল repository-তে upload করুন।
3. Repository → Settings → Secrets and variables → Actions → New repository secret-এ যান।
4. নিচের দুটি secret যোগ করুন:
   - `TELEGRAM_BOT_TOKEN` = BotFather-এর token
   - `TELEGRAM_CHAT_ID` = আপনার numeric chat ID

## ৩. Workflow চালু ও পরীক্ষা
1. Repository → Actions → “Avengers Doomsday Ticket Monitor” খুলুন।
2. “Run workflow” চাপুন।
3. `test_notification` হিসেবে `true` নির্বাচন করুন।
4. Telegram-এ test message এলে সংযোগ ঠিক আছে।
5. এরপর `false` দিয়ে workflow চালান। Schedule-ও চালু থাকবে।

## ৪. মনিটরিং
Workflow প্রতি ৫ মিনিটে চালানোর চেষ্টা করবে। GitHub Actions schedule কখনও দেরি করতে পারে। Public repository না করে private repository ব্যবহার করুন এবং GitHub-এর free Actions quota দেখে নিন।

## সেটিংস
`.github/workflows/ticket-monitor.yml`-এ cron পরিবর্তন করা যায়। `monitor.py`-তে `SITE_URL` ও `MOVIE_TITLE` environment variable হিসেবেও দেওয়া যায়।

## নিরাপত্তা
Bot token কখনো source code-এ লিখবেন না বা public repository-তে commit করবেন না। ভুল করে প্রকাশ হলে BotFather দিয়ে token revoke করে নতুন token নিন।
