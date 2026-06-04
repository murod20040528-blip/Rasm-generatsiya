import redis
import json
import config

# Redis-ga ulanish
r = redis.Redis.from_url(config.REDIS_URL, decode_responses=True)

def push_to_queue(task_id: str, user_id: int, prompt: str, style: str, ratio: str, steps: int, is_premium: bool,
                  resolution: tuple = None, upscale: bool = False, add_watermark: bool = False, cost: int = 0,
                  original_prompt: str = None):
    """Vazifa ma'lumotlarini saqlaydi va uni premium yoki bepul navbatga qo'shadi"""
    task_data = {
        "task_id": task_id,
        "user_id": user_id,
        "prompt": prompt,
        "style": style,
        "ratio": ratio,
        "steps": steps,
        "is_premium": is_premium,
        "resolution": resolution,
        "upscale": upscale,
        "add_watermark": add_watermark,
        "cost": cost,
        "original_prompt": original_prompt
    }
    
    # 1. Vazifa ma'lumotlarini JSON qilib saqlash (1 kun yashash muddati bilan)
    r.set(f"task:{task_id}", json.dumps(task_data), ex=86400)
    
    # 2. Tegishli navbatga ID ni qo'shish
    if is_premium:
        r.rpush("queue:premium", task_id)
        print(f"[REDIS] Premium vazifa navbatga qo'shildi: {task_id}")
    else:
        r.rpush("queue:free", task_id)
        print(f"[REDIS] Oddiy vazifa navbatga qo'shildi: {task_id}")

def pop_from_queue() -> dict:
    """Navbatdan navbatdagi eng muhim vazifani o'qiydi (Premium birinchi o'rinda)"""
    # Avval premium navbatni tekshiramiz
    task_id = r.lpop("queue:premium")
    
    # Agar premium bo'sh bo'lsa, bepul navbatni tekshiramiz
    if not task_id:
        task_id = r.lpop("queue:free")
        
    if not task_id:
        return None  # Navbatda hech narsa yo'q
        
    # Vazifa tafsilotlarini yuklab olamiz
    task_json = r.get(f"task:{task_id}")
    if task_json:
        # Xotirani tejash uchun o'qilgan ma'lumotni darhol o'chirib tashlaymiz
        r.delete(f"task:{task_id}")
        return json.loads(task_json)
        
    return None

def check_rate_limit(user_id: int) -> bool:
    """
    Spamga qarshi rate-limit tizimi.
    Foydalanuvchi belgilangan vaqt ichida faqat 1 marta murojaat qila oladi.
    Agar cheklov buzilsa True, aks holda False qaytaradi.
    """
    key = f"ratelimit:{user_id}"
    
    # Kalit mavjud bo'lsa, demak cheklov hali faol (spam qilmoqda)
    if r.exists(key):
        return True
        
    # Kalitni millisekund o'lchamidagi TTL bilan yozib qo'yamiz
    rate_limit_sec = getattr(config, "RATE_LIMIT_SECONDS", 3.0)
    r.set(key, "1", px=int(rate_limit_sec * 1000))
    return False

def get_queue_sizes() -> dict:
    """Navbatdagi joriy kutayotgan vazifalar sonini qaytaradi"""
    return {
        "premium": r.llen("queue:premium"),
        "free": r.llen("queue:free")
    }
