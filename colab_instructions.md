# Google Colab-da Veb-sayt va AI Generatorni Yoqish (Variant B - 100% Colab)

Ushbu yo'riqnoma yordamida loyihaning barcha qismlarini (FastAPI backend, Redis navbati, Veb-sayt interfeysi va T4 GPU rasm chizuvchi workerini) **to'liq Google Colab ichida** bepul va oson ishga tushirasiz.

---

## 1-qadam: Loyihani ZIP arxiv shakliga keltirish
1. Kompyuteringizdagi loyiha papkasini (barcha yangilangan `api.py`, `static/`, `database.py` va h.k. fayllar bilan) **ZIP arxiv** holatiga keltiring (masalan: `loyiha.zip` deb nomlang).

---

## 2-qadam: Google Colab sahifasini oching va GPU faollashtiring
1. Brauzerda [colab.research.google.com](https://colab.research.google.com) sahifasini oching va yangi notebook (bloknot) yarating.
2. **Runtime -> Change runtime type -> Hardware accelerator -> T4 GPU** rejimini tanlang va **Save** tugmasini bosing (T4 GPU rasm chizishni 30-40 soniyada tezkor qiladi).

---

## 3-qadam: ZIP arxivni yuklash va ochish
1. Colab interfeysining chap tarafidagi **Fayllar (Papka belgisi)** menyusiga kiring.
2. Kompyuteringizdagi `loyiha.zip` faylini shu bo'limga yuklang (Drag and Drop).
3. Yangi kod katagi (cell) ochib, ZIP arxivni ochish buyrug'ini ishga tushiring:
   ```python
   !unzip loyiha.zip
   ```
4. Fayllar ochilgach, chap paneldagi yangilash tugmasini bosing. `.env` faylini yuklaganingizni tekshiring (ichida Telegram `BOT_TOKEN` bo'lishi lozim).

---

## 4-qadam: Kutubxonalar, Redis va Serverni sozlash
Yangi kod katagi oching va quyidagi buyruqlar orqali tizim kutubxonalari, Redis ma'lumotlar ombori va requirements o'rnatish ishlarini bajaring:

```python
# 1. Tizim paketlarini yangilash va Redis o'rnatish
!apt-get update -y
!apt-get install redis-server -y

# 2. Redis-ni orqa fonda (daemon) ishga tushirish
!redis-server --daemonize yes

# 3. Python kutubxonalarini o'rnatish
!pip install -r requirements.txt
```

---

## 5-qadam: Veb-saytni yoqish va Internetga ochiq Havola yaratish (SSH Tunnel)
Veb-saytingizni kompyuteringiz brauzerida ochib ishlatishingiz uchun uni internetga xavfsiz havola orqali chiqarishimiz kerak. Buning uchun hech qanday ro'yxatdan o'tish yoki token talab qilmaydigan bepul **Pinggy** SSH tunnelidan foydalanamiz.

Yangi kod katagiga quyidagi kodni yozib yoqing:

```python
import subprocess
import time

# 1. FastAPI backend serverni orqa fonda uvicorn orqali ishga tushirish
print("FastAPI Backend ishga tushmoqda...")
subprocess.Popen(["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"])
time.sleep(2)

# 2. Telegram botni orqa fonda ishga tushirish
print("Telegram Bot ishga tushmoqda...")
subprocess.Popen(["python", "bot.py"])
time.sleep(2)

# 3. Pinggy yordamida 8000 portdagi saytni internetga chiqarish
print("SSH Tunnel orqali sayt havolasi yaratilmoqda...")
print("DIQQAT: Quyidagi konsol matnining pastki qismida paydo bo'ladigan 'https://....pinggy.link' havolasini bosing!\n")

!ssh -o StrictHostKeyChecking=no -p 443 -R 80:localhost:8000+subdomain:ozbek-ai a.pinggy.io
```

*Ushbu katak ishlaganda, ekraningizda `https://...pinggy.link` yoki `https://...pinggy.io` ko'rinishidagi havola paydo bo'ladi. Uni kompyuteringiz brauzerida ochsangiz, **premium kiberpank veb-saytingiz** ishga tushganini ko'rasiz!*

---

## 6-qadam: Rasm Chizuvchi GPU Worker-ni yoqish
Veb-saytingiz ishlashni boshladi, endi u yerdan yuborilgan rasm chizish vazifalarini bajaruvchi GPU worker-ni ishga tushirishimiz lozim.

Bunyning uchun Colab-da **Yangi kod katagi** (cell) qo'shing va ishga tushiring:

```python
!python gpu_worker.py
```

*GPU worker ishga tushadi, modelni xotiraga yuklaydi va Redis navbatini kutadi. Saytga o'tib `Register` tugmasi orqali profil yarating (boshlanishiga 3 ta bepul coin beriladi) va prompt yozib **✨ Moʻjizani yaratish** tugmasini bosing! Rasm real-vaqtda neyron scanning animatsiyasi bilan tayyor bo'ladi!*

---

## 🛑 Colab ishini yakunlash
Sinovlar tugagandan so'ng Google Colab menyusidan **Runtime -> Disconnect and delete runtime** tugmasini bosing. Bu sizning GPU resurslaringiz tejalishini ta'minlaydi.
