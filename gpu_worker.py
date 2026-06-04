import time
import telebot
import os
import torch
import json
import html
import requests
import config
import redis_queue
from image_generator import ImageGenerator

# Telegram Bot (rasmni yuborish uchun - zaxira sifatida)
try:
    bot = telebot.TeleBot(config.BOT_TOKEN)
except Exception:
    bot = None

# AI Generator
generator = ImageGenerator()

def update_task_status_via_api(task_id: str, status: str):
    """FastAPI backend orqali vazifa holatini yangilaydi"""
    try:
        url = f"{config.BACKEND_URL}/api/tasks/{task_id}/status-update"
        response = requests.post(url, json={"status": status}, timeout=10)
        if response.status_code == 200:
            print(f"[API] Task {task_id} status yangilandi: {status}")
            return True
        else:
            print(f"[API ERROR] Status yangilashda xato: {response.text}")
    except Exception as e:
        print(f"[API EXCEPTION] Server bilan bog'lanib bo'lmadi: {str(e)}")
    return False

def refund_coins_via_api(task_id: str, user_id: int, cost: int):
    """Xatolik yuz berganda coinlarni backend orqali qaytaradi"""
    try:
        url = f"{config.BACKEND_URL}/api/tasks/{task_id}/refund"
        response = requests.post(url, json={"user_id": user_id, "cost": cost}, timeout=10)
        if response.status_code == 200:
            print(f"[API] Task {task_id} uchun {cost} coin qaytarildi.")
            return True
        else:
            print(f"[API ERROR] Coinlarni qaytarishda xato: {response.text}")
    except Exception as e:
        print(f"[API EXCEPTION] Server bilan bog'lanib bo'lmadi: {str(e)}")
    return False

def upload_image_via_api(task_id: str, file_path: str):
    """Chizilgan rasmni backend serverga yuklaydi"""
    try:
        url = f"{config.BACKEND_URL}/api/tasks/{task_id}/upload"
        with open(file_path, "rb") as f:
            files = {"file": (os.path.basename(file_path), f, "image/jpeg")}
            response = requests.post(url, files=files, timeout=60)
            if response.status_code == 200:
                print(f"[API SUCCESS] Rasm serverga yuklandi: Task {task_id}")
                return True
            else:
                print(f"[API ERROR] Rasmni yuklashda xato: {response.text}")
    except Exception as e:
        print(f"[API EXCEPTION] Rasmni serverga yuklashda xato: {str(e)}")
    return False

def process_task(task: dict):
    task_id = task["task_id"]
    user_id = task["user_id"]
    prompt = task["prompt"]
    style_name = task["style"]
    ratio_name = task["ratio"]
    steps = task.get("steps", 30)
    resolution = task.get("resolution", (1024, 1024))
    upscale = task.get("upscale", False)
    add_watermark = task.get("add_watermark", False)
    cost = task.get("cost", 0)
    
    # 1. Vazifa holatini "processing" ga o'tkazish
    update_task_status_via_api(task_id, "processing")
    
    output_filename = f"outputs/task_{task_id}.jpg"
    
    # Callback to update progress percent via API
    def progress_callback(step, timestep, latents):
        percent = int(((step + 1) / steps) * 100)
        if percent > 100:
            percent = 100
        try:
            url = f"{config.BACKEND_URL}/api/tasks/{task_id}/progress"
            requests.post(url, json={"progress": percent}, timeout=2)
        except Exception:
            pass

    try:
        # Telegram bot orqali foydalanuvchiga harakat yuborish
        if bot:
            try:
                bot.send_chat_action(user_id, 'upload_photo')
            except Exception:
                pass
        
        # 2. Rasm generatsiyasi va post-processing
        generator.generate(
            prompt=prompt,
            style_name=style_name,
            ratio_name=ratio_name,
            steps=steps,
            resolution=resolution,
            upscale=upscale,
            add_watermark=add_watermark,
            output_path=output_filename,
            callback=progress_callback,
            callback_steps=1
        )
        
        # 3. Rasmni API orqali serverga yuklash (Server avtomatik bazani completed qiladi va TGda yuboradi)
        success = upload_image_via_api(task_id, output_filename)
        
        if not success:
            raise Exception("Rasmni backend serverga yuklab bo'lmadi.")
            
    except Exception as e:
        # Xatolik yuz bersa bazada holatni yangilash va pulni qaytarish
        refund_coins_via_api(task_id, user_id, cost)
        print(f"[WORKER ERROR] Vazifa bajarilmadi ({task_id}): {str(e)}")
        
        # Telegram bot orqali xabar yuborish (zaxira sifatida)
        if bot:
            if cost > 0:
                error_msg = (
                    "❌ <b>Rasm chizish jarayonida xatolik yuz berdi.</b>\n\n"
                    f"Sizdan yechilgan <b>{cost} coin</b> balansingizga qaytarildi. "
                    "Iltimos, qaytadan urinib ko'ring."
                )
            else:
                error_msg = (
                    "❌ <b>Rasm chizish jarayonida xatolik yuz berdi.</b>\n\n"
                    "Iltimos, qayta urinib ko'ring."
                )
            try:
                bot.send_message(user_id, error_msg, parse_mode="HTML")
            except Exception as telegram_error:
                print(f"[WORKER ERROR] Userga xabar yuborib bo'lmadi: {str(telegram_error)}")
            
    finally:
        # Chiqindi fayllarni o'chirish
        if os.path.exists(output_filename):
            try:
                os.remove(output_filename)
            except Exception as file_error:
                print(f"[WORKER ERROR] Faylni o'chirishda xatolik: {str(file_error)}")

def main_loop():
    print("[WORKER] GPU Worker ishga tushdi va Redis navbatlarini tinglamoqda...")
    print(f"[WORKER] Ulanish backendi: {config.BACKEND_URL}")
    
    # Model va upscalerni birinchi marta xotiraga yuklash
    try:
        generator.load_model()
    except Exception as e:
        print(f"[FATAL] Modelni yuklab bo'lmadi, worker to'xtatilmoqda: {str(e)}")
        return
        
    while True:
        try:
            # Redis-dan navbatdagi vazifani tortib olish
            task = redis_queue.pop_from_queue()
            
            if task:
                print(f"[WORKER] Yangi vazifa olindi: {task['task_id']}")
                process_task(task)
            else:
                # Navbat bo'sh bo'lsa, 1.5 soniya kutish
                time.sleep(1.5)
                
        except KeyboardInterrupt:
            print("[WORKER] Worker to'xtatilmoqda...")
            break
        except Exception as loop_error:
            print(f"[WORKER LOOP ERROR] Kutilmagan xatolik: {str(loop_error)}")
            time.sleep(3)

if __name__ == "__main__":
    main_loop()
