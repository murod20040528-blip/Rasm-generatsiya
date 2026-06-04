# 🪐 Premium AI Rasm Generator Veb-sayti - Ishga Tushirish Yo'riqnomasi

Ushbu yo'riqnoma loyihaning yangi premium Veb-sayt (Web App) versiyasini sozlash va ishga tushirishga yordam beradi.

---

## 1. Konfiguratsiya (.env fayli)
Loyiha papkasida `.env` nomli fayl yaratib, quyidagi o'zgaruvchilarni kiriting:

```env
BOT_TOKEN=Sizning_Telegram_Bot_Tokeningiz
ADMIN_IDS=Sizning_Telegram_User_IDingiz

# Redis havolasi (Mahalliy yoki Bulutli)
REDIS_URL=redis://localhost:6379/0

# Sayt backendi havolasi (GPU worker ulanishi uchun)
# Mahalliy test qilishda: http://localhost:8000
# Server yoki ngrok ishlatganda: https://sizning-domen.uz
BACKEND_URL=http://localhost:8000

# Ma'lumotlar bazasi (SQLite yoki PostgreSQL)
DATABASE_URL=sqlite:///database.db
```

---

## 2. Ishga Tushirish Usullari

Loyihani ishga tushirishning ikkita qulay usuli mavjud:

### Usul A: Mahalliy Server + Colab GPU (Gibrid rejim)
Bu usulda sayt o'z kompyuteringizda tezkor ishlaydi, rasm chizish esa Google Colab GPU serverida bajariladi.

#### 1-qadam: Mahalliy kutubxonalarni o'rnatish
Kompyuter terminalida (lodiha papkasida) ishga tushiring:
```bash
pip install -r requirements.txt
```

#### 2-qadam: Redis va FastAPI serverni yoqish
1. Kompyuteringizda Redis serverni ishga tushiring (masalan, Docker yoki Windows Redis xizmati).
2. FastAPI sayt serverini yoqing:
   ```bash
   uvicorn api:app --reload --host 0.0.0.0 --port 8000
   ```
   *Sayt brauzeringizda [http://localhost:8000](http://localhost:8000) manzilida ochiladi.*

#### 3-qadam: Saytni internetga chiqarish (ngrok / pinggy)
Colab sizning kompyuteringizga ulanishi uchun ngrok yoki pinggy orqali vaqtinchalik havola yarating:
```bash
ssh -R 80:localhost:8000 a.pinggy.io
```
Paydo bo'lgan `https://...pinggy.link` havolasini nusxalang va Colab-dagi `.env` faylida `BACKEND_URL` sifatida ko'rsating.

#### 4-qadam: Colab GPU Worker-ni yoqish
Google Colab notebookida `gpu_worker.py` ni ishga tushiring. (Batafsil [colab_instructions.md](file:///c:/Users/admin/OneDrive/Desktop/Ai%20project%20new/colab_instructions.md) faylida keltirilgan).

---

### Usul B: 100% Google Colab-da Ishga Tushirish (Tavsiya etiladi)
Hech qanday mahalliy sozlamalarsiz, saytni ham, worker-ni ham to'liq Google Colab-ning o'zida bepul ishga tushiring.

Batafsil bosqichma-bosqich qo'llanma uchun **[Google Colab Qo'llanmasi (colab_instructions.md)](file:///c:/Users/admin/OneDrive/Desktop/Ai%20project%20new/colab_instructions.md)** fayliga kiring va ko'rsatmalarni bajaring.

---

## 3. To'lov Tizimlari Sozlamalari (Click & Payme)
Veb-saytingizdagi to'lovlar ishlashi uchun to'lov tizimlari Merchant kabinetida quyidagi webhook havolalarini ko'rsating:
* **Click webhook URL:** `https://sizning-sayt-havolasi.uz/payments/click`
* **Payme webhook URL:** `https://sizning-sayt-havolasi.uz/payments/payme`

---

## 4. Telegram Bot va Veb-sayt integratsiyasi
Foydalanuvchilar veb-saytda rasm chizganda, uning natijasi avtomatik ravishda ularning Telegram botiga ham yuboriladi. Buning uchun ro'yxatdan o'tishda foydalanuvchilar o'zlarining Telegram ID raqamlarini username sifatida kiritsalar kifoya!
