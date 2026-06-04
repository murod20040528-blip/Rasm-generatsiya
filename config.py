import os
from dotenv import load_dotenv

# .env faylini yuklash
load_dotenv()

# --- Telegram Bot ---
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x]

# --- Database & Redis ---
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///database.db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# --- AI Model ---
MODEL_ID = "SG161222/RealVisXL_V5.0"
GUIDANCE_SCALE = 5.5

# --- Free Plan Limitlari ---
FREE_LIMIT_DAILY = 3
FREE_RESOLUTION = (512, 512)
FREE_STEPS = 50  # Bepul foydalanuvchilar uchun ham sifatni 50 qadam qildik!
WATERMARK_TEXT = "@AI_Image_Generator_Bot"

# --- Coin va Tarif Tizimi ---
COIN_PRICES = {
    "pack_1": {"price": 20000, "coins": 200, "label": "🪙 200 Coin - 20 000 so'm"},
    "pack_2": {"price": 50000, "coins": 600, "label": "🪙 600 Coin - 50 000 so'm"},
    "pack_3": {"price": 100000, "coins": 1500, "label": "🪙 1 500 Coin - 100 000 so'm"}
}

# Generatsiya xarajatlari (Coin-larda)
GENERATE_COST = 1    # Oddiy generate (50 qadam)
HD_GENERATE_COST = 3 # Sifatli HD generate (100 qadam)
UHD_8K_COST = 5      # 8K Upscale (150 qadam + Real-ESRGAN)
MAX_8K_COST = 10     # Maksimal sifat (200 qadam + Real-ESRGAN)

# Rasm o'lchamlari (SDXL uchun)
ASPECT_RATIOS = {
    "1:1 (Kvadrat)": (1024, 1024),
    "16:9 (Keng ekran)": (1344, 768),
    "9:16 (Tik ekran / Story)": (768, 1344),
    "4:3 (Klassik)": (1152, 864)
}

# Rasm Uslublari va ularga mos qo'shimcha so'zlar
STYLES = {
    "Realistic 📸": ", hyperrealistic, photorealistic, raw photo, highly detailed, DSLR camera, professional photography, natural lighting, sharp focus, masterpiece, ultra-detailed skin textures",
    "Cyberpunk 🚀": ", cyberpunk style, neon lights, highly detailed, futuristic city, masterpiece, photorealistic, cinematic lighting",
    "Anime 🌸": ", anime style, vibrant colors, detailed, digital painting, anime aesthetic, masterpiece, sharp focus",
    "Fantasy 🦄": ", fantasy painting, magical, mystical environment, oil painting style, highly detailed, masterpiece, stunning lights",
    "Cinematic 🎬": ", dramatic lighting, cinematic view, 35mm film, hyper-realistic, volumetric lighting, masterpiece, detailed textures"
}

# Sifat va Qadamlar (Steps) sozlamalari
STEP_OPTIONS = {
    "🏎 Oddiy (50 qadam)": 50,
    "🏆 Sifatli (100 qadam)": 100,
    "💎 Ultra HD (150 qadam)": 150,
    "🌌 Maksimal (200 qadam)": 200
}

# Negative Prompt (Chizilmasligi kerak bo'lgan narsalar - rasm tiniqligi uchun)
DEFAULT_NEGATIVE_PROMPT = (
    "bad anatomy, deformed, blurry, low quality, distorted, extra limbs, "
    "bad proportions, duplicate, lowres, bad hands, missing fingers, "
    "missing arms, missing legs, cropped, worst quality, out of frame, "
    "pixelated, jpeg artifacts, ugly, draft, drawing, painting, cartoon, "
    "double glasses, overlapping glasses, duplicate frames, double eyes, "
    "floating headset, deformed glasses, extra frames, bad eyes, mutated faces"
)

# Standart sozlamalar
DEFAULT_ASPECT_RATIO = "1:1 (Kvadrat)"
DEFAULT_STYLE = "Realistic 📸"
DEFAULT_STEPS = 50  # Standart qadamlar soni

# Spamga qarshi cheklov (soniyalarda)
RATE_LIMIT_SECONDS = 3.0

# --- Click & Payme Integratsiya Sozlamalari ---
CLICK_SERVICE_ID = os.getenv("CLICK_SERVICE_ID", "")
CLICK_MERCHANT_ID = os.getenv("CLICK_MERCHANT_ID", "")
CLICK_SECRET_KEY = os.getenv("CLICK_SECRET_KEY", "")

PAYME_MERCHANT_ID = os.getenv("PAYME_MERCHANT_ID", "")
PAYME_SECRET_KEY = os.getenv("PAYME_SECRET_KEY", "")
