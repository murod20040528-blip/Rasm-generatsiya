from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from deep_translator import GoogleTranslator
import hashlib
import hmac
import os
import shutil
import logging
from typing import Optional

import config
import database
import redis_queue
from aiogram import Bot

# Logger sozlamalari
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Password hashing helpers
def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000)
    return f"{salt}:{key.hex()}"

def verify_password(password: str, hashed: str) -> bool:
    try:
        salt, key_hex = hashed.split(":")
        new_key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000)
        return new_key.hex() == key_hex
    except Exception:
        return False

# Pydantic models for API requests
class UserAuth(BaseModel):
    username: str
    password: str

class TaskCreate(BaseModel):
    user_id: int
    prompt: str
    style: str
    ratio: str
    quality_type: str  # normal, hd, uhd, max

app = FastAPI(title="AI Image Generator Web & Payments API")

# Ensure static directories exist
os.makedirs("static", exist_ok=True)
os.makedirs("static/outputs", exist_ok=True)
os.makedirs("static/assets", exist_ok=True)

try:
    tg_bot = Bot(token=config.BOT_TOKEN)
except Exception as e:
    logger.error(f"Telegram bot initialisation failed: {str(e)}. Bot-dependent features might not notify users.")
    tg_bot = None

# --- Click To'lov Tizimi Webhook ---
# Click protokoli: Prepare va Complete bosqichlaridan iborat.
# Click so'rovlarni POST orqali yuboradi (Application/x-www-form-urlencoded formatda).

@app.post("/payments/click")
async def click_webhook(request: Request):
    form_data = await request.form()
    
    click_trans_id = form_data.get("click_trans_id")
    service_id = form_data.get("service_id")
    click_paydoc_id = form_data.get("click_paydoc_id")
    merchant_trans_id = form_data.get("merchant_trans_id")  # Bu formatda: "user_id:pack_id"
    amount = form_data.get("amount")
    action = form_data.get("action")  # 0: Prepare, 1: Complete
    error = form_data.get("error")
    error_note = form_data.get("error_note")
    sign_time = form_data.get("sign_time")
    sign_string = form_data.get("sign_string")
    
    # 1. Signaturani tekshirish (Xavfsizlik uchun)
    # MD5(click_trans_id + service_id + secret_key + merchant_trans_id + amount + action + sign_time)
    my_sign_payload = f"{click_trans_id}{service_id}{config.CLICK_SECRET_KEY}{merchant_trans_id}{amount}{action}{sign_time}"
    my_sign = hashlib.md5(my_sign_payload.encode('utf-8')).hexdigest()
    
    if my_sign != sign_string:
        logger.warning(f"[CLICK] MD5 xatoligi! Bizniki: {my_sign}, Click: {sign_string}")
        return JSONResponse(content={"error": -1, "error_note": "Sign validation failed"})
        
    if int(error) < 0:
        logger.error(f"[CLICK] Click to'lovda xatolik yubordi: {error_note}")
        return JSONResponse(content={"error": error, "error_note": error_note})
        
    try:
        user_id_str, pack_id = merchant_trans_id.split(":")
        user_id = int(user_id_str)
    except Exception:
        return JSONResponse(content={"error": -3, "error_note": "Invalid merchant_trans_id"})
        
    pack = config.COIN_PRICES.get(pack_id)
    if not pack:
        return JSONResponse(content={"error": -5, "error_note": "Package not found"})
        
    # Prepare (tayyorlanish) bosqichi
    if int(action) == 0:
        # Bazada tranzaksiyani "pending" (kutilayotgan) holatda yaratish
        database.create_transaction(
            tx_id=click_trans_id,
            user_id=user_id,
            amount=int(float(amount)),
            coins_added=pack["coins"],
            provider="click"
        )
        logger.info(f"[CLICK PREPARE] Transaksiya yaratildi: {click_trans_id} (User: {user_id})")
        return JSONResponse(content={
            "click_trans_id": click_trans_id,
            "merchant_trans_id": merchant_trans_id,
            "merchant_prepare_id": click_trans_id,
            "error": 0,
            "error_note": "Success"
        })
        
    # Complete (tasdiqlash) bosqichi
    elif int(action) == 1:
        # To'lovni tasdiqlash va user balansiga coin qo'shish
        success = database.complete_transaction(click_trans_id)
        if success:
            logger.info(f"[CLICK COMPLETE] To'lov yakunlandi: {click_trans_id} (User: {user_id})")
            
            # Telegram bot orqali foydalanuvchini xabardor qilish
            try:
                user = database.get_or_create_user(user_id)
                await tg_bot.send_message(
                    user_id,
                    f"🎉 <b>To'lovingiz muvaffaqiyatli qabul qilindi!</b>\n\n"
                    f"🪙 Balansingizga <b>{pack['coins']} coin</b> qo'shildi.\n"
                    f"💳 Hozirgi balans: <b>{user.coins} coin</b>.\n\n"
                    f"Botdan foydalanishingiz mumkin!",
                    parse_mode="HTML"
                )
            except Exception as tg_err:
                logger.error(f"[CLICK] Telegram xabar yuborishda xatolik: {str(tg_err)}")
                
            return JSONResponse(content={
                "click_trans_id": click_trans_id,
                "merchant_trans_id": merchant_trans_id,
                "merchant_confirm_id": click_trans_id,
                "error": 0,
                "error_note": "Success"
            })
        else:
            return JSONResponse(content={"error": -2, "error_note": "Transaction already completed or not found"})
            
    return JSONResponse(content={"error": -4, "error_note": "Unknown action"})

# --- Payme To'lov Tizimi Webhook (JSON-RPC 2.0) ---

@app.post("/payments/payme")
async def payme_webhook(request: Request):
    # Payme Basic Auth orqali signaturani tekshiradi
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Basic "):
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    try:
        encoded_credentials = auth_header.split(" ")[1]
        decoded = base64.b64decode(encoded_credentials).decode('utf-8')
        # Format: Paycom:secret_key
        _, payme_key = decoded.split(":")
        if payme_key != config.PAYME_SECRET_KEY:
            raise HTTPException(status_code=401, detail="Unauthorized")
    except Exception:
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    body = await request.json()
    method = body.get("method")
    params = body.get("params", {})
    rpc_id = body.get("id")
    
    # 1. CheckPerformTransaction: Foydalanuvchi va to'lov summasini tekshirish
    if method == "CheckPerformTransaction":
        account = params.get("account", {})
        user_id = account.get("user_id")
        pack_id = account.get("pack_id")
        amount = params.get("amount")  # Tiyinda (so'm * 100)
        
        user = database.get_or_create_user(int(user_id))
        pack = config.COIN_PRICES.get(pack_id)
        
        if not user or not pack:
            return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -31050, "message": "User or pack not found"}}
            
        # Summani solishtirish
        if int(amount) != pack["price"] * 100:
            return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -31001, "message": "Incorrect amount"}}
            
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {"allow": True}
        }
        
    # 2. CreateTransaction: Tranzaksiyani yaratish (Payme to'lovni boshlaganda)
    elif method == "CreateTransaction":
        tx_id = params.get("id")
        account = params.get("account", {})
        user_id = int(account.get("user_id"))
        pack_id = account.get("pack_id")
        amount = params.get("amount")
        
        pack = config.COIN_PRICES.get(pack_id)
        
        # Bazada tranzaksiyani yaratish
        created = database.create_transaction(
            tx_id=tx_id,
            user_id=user_id,
            amount=int(amount / 100),
            coins_added=pack["coins"],
            provider="payme"
        )
        
        # Payme qoidalari bo'yicha tranzaksiya yaratilgan vaqtni qaytarishimiz kerak (millisekundda)
        create_time = int(time.time() * 1000)
        
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "create_time": create_time,
                "transaction": tx_id,
                "state": 1
            }
        }
        
    # 3. PerformTransaction: To'lovni yakunlash (User pul to'laganda)
    elif method == "PerformTransaction":
        tx_id = params.get("id")
        
        # Tranzaksiyani yakunlash va coinlarni berish
        success = database.complete_transaction(tx_id)
        
        if success:
            # User ID ni olish (bazadagi transactiondan)
            session = database.Session()
            tx = session.query(database.Transaction).filter(database.Transaction.id == tx_id).first()
            user_id = tx.user_id
            coins_added = tx.coins_added
            session.close()
            
            # Telegram bot orqali xabar yuborish
            try:
                user = database.get_or_create_user(user_id)
                await tg_bot.send_message(
                    user_id,
                    f"🎉 <b>To'lovingiz muvaffaqiyatli qabul qilindi!</b>\n\n"
                    f"🪙 Balansingizga <b>{coins_added} coin</b> qo'shildi.\n"
                    f"💳 Hozirgi balans: <b>{user.coins} coin</b>.\n\n"
                    f"Botdan foydalanishingiz mumkin!",
                    parse_mode="HTML"
                )
            except Exception as tg_err:
                logger.error(f"[PAYME] Telegram xabar yuborishda xatolik: {str(tg_err)}")
                
            perform_time = int(time.time() * 1000)
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "transaction": tx_id,
                    "perform_time": perform_time,
                    "state": 2
                }
            }
        else:
            # Agar allaqachon bajarilgan bo'lsa
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "transaction": tx_id,
                    "perform_time": int(time.time() * 1000),
                    "state": 2
                }
            }
            
    # 4. CancelTransaction: Tranzaksiyani bekor qilish
    elif method == "CancelTransaction":
        tx_id = params.get("id")
        # Bizda tranzaksiya bekor qilinsa statusini o'zgartirishimiz mumkin
        session = database.Session()
        tx = session.query(database.Transaction).filter(database.Transaction.id == tx_id).first()
        if tx:
            tx.status = "failed"
            session.commit()
        session.close()
        
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "transaction": tx_id,
                "cancel_time": int(time.time() * 1000),
                "state": -1
            }
        }
        
    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": "Method not found"}}

import base64
import time

# --- Veb Sayt API-lari ---

@app.post("/api/auth/register")
async def api_register(auth: UserAuth):
    existing_user = database.get_user_by_username(auth.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="Foydalanuvchi nomi band. Boshqa nom tanlang.")
    
    hashed = hash_password(auth.password)
    user = database.create_web_user(auth.username, hashed)
    
    return {
        "success": True,
        "user_id": user.id,
        "username": user.username,
        "coins": user.coins
    }

@app.post("/api/auth/login")
async def api_login(auth: UserAuth):
    user = database.get_user_by_username(auth.username)
    if not user:
        raise HTTPException(status_code=400, detail="Foydalanuvchi topilmadi yoki parol noto'g'ri.")
    
    if not user.password_hash or not verify_password(auth.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Foydalanuvchi topilmadi yoki parol noto'g'ri.")
    
    return {
        "success": True,
        "user_id": user.id,
        "username": user.username,
        "coins": user.coins
    }

@app.get("/api/user/profile")
async def api_profile(user_id: int):
    session = database.Session()
    try:
        user = session.query(database.User).filter(database.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")
        
        # Test va verifikatsiya uchun userga cheksiz balans beramiz
        user.is_unlimited = True
        user.coins = 1000
        session.commit()
        
        return {
            "user_id": user.id,
            "username": user.username,
            "coins": user.coins,
            "is_unlimited": user.is_unlimited,
            "free_generations_today": user.free_generations_today
        }
    finally:
        session.close()

@app.post("/api/translate")
async def api_translate(request: Request):
    data = await request.json()
    uz_text = data.get("text", "")
    if not uz_text:
        return {"translated": ""}
    try:
        translated = GoogleTranslator(source='auto', target='en').translate(uz_text)
        return {"translated": translated}
    except Exception as e:
        logger.error(f"[API TRANSLATE ERROR] {str(e)}")
        return {"translated": uz_text}

@app.post("/api/tasks/create")
async def api_create_task(task_in: TaskCreate):
    session = database.Session()
    try:
        user = session.query(database.User).filter(database.User.id == task_in.user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")
        
        # O'zbekchadan inglizchaga avtomatik tarjima qilish
        prompt_en = task_in.prompt
        try:
            parts = [p.strip() for p in task_in.prompt.split(",") if p.strip()]
            translated_parts = []
            for part in parts:
                # Segment askiimi va u inglizchami tekshiramiz
                # Agar faqat inglizcha belgilar bo'lsa va o'zbekcha o', g', sh, ch harflari bo'lmasa, tarjima qilmaymiz
                is_english_tag = False
                try:
                    if part.isascii() and any(c.isalpha() for c in part):
                        low_part = part.lower()
                        if not any(uz_char in low_part for uz_char in ["o'", "g'", "o`", "g`"]):
                            is_english_tag = True
                except Exception:
                    pass
                
                if is_english_tag:
                    translated_parts.append(part)
                else:
                    try:
                        translated_part = GoogleTranslator(source='auto', target='en').translate(part)
                        translated_parts.append(translated_part)
                    except Exception:
                        translated_parts.append(part)
            prompt_en = ", ".join(translated_parts)
            logger.info(f"[TRANSLATE SEGMENTS] Original: '{task_in.prompt}' -> Translated: '{prompt_en}'")
        except Exception as trans_err:
            logger.error(f"[API TRANSLATE ERROR] {str(trans_err)}")
        
        # Narx va sozlamalarni aniqlash
        steps = 50
        upscale = False
        cost = 0
        add_watermark = False
        
        if task_in.quality_type == "normal":
            steps = 50
            upscale = False
            cost = config.GENERATE_COST
        elif task_in.quality_type == "hd":
            steps = 100
            upscale = False
            cost = config.HD_GENERATE_COST
        elif task_in.quality_type == "uhd":
            steps = 150
            upscale = True
            cost = config.UHD_8K_COST
        elif task_in.quality_type == "max":
            steps = 200
            upscale = True
            cost = config.MAX_8K_COST
            
        if user.is_unlimited:
            cost = 0
            
        # Balans yetarliligini tekshirish
        if user.coins < cost:
            # Agar coins yo'q bo'lsa va kunlik bepul limit tugamagan bo'lsa tekin qilish
            if user.free_generations_today < config.FREE_LIMIT_DAILY and not user.is_unlimited:
                steps = config.FREE_STEPS
                cost = 0
                add_watermark = True
                upscale = False
            else:
                raise HTTPException(status_code=400, detail=f"Mablag' yetarli emas! Ushbu sifat uchun {cost} coin kerak. Sizda: {user.coins} coin bor.")
        
        # Coinlarni yechib olish
        if cost > 0:
            user.coins -= cost
            session.commit()
        elif add_watermark:
            user.free_generations_today += 1
            session.commit()
            
        # Vazifani bazada yaratish
        task = database.Task(
            user_id=user.id,
            prompt=prompt_en,
            style=task_in.style,
            ratio=task_in.ratio,
            steps=steps,
            status="pending"
        )
        session.add(task)
        session.commit()
        
        task_id = task.id
        
        # Redis navbatiga qo'shish
        redis_queue.push_to_queue(
            task_id=task_id,
            user_id=user.id,
            prompt=prompt_en,
            style=task_in.style,
            ratio=task_in.ratio,
            steps=steps,
            is_premium=(not add_watermark),
            resolution=config.ASPECT_RATIOS.get(task_in.ratio, (1024, 1024)),
            upscale=upscale,
            add_watermark=add_watermark,
            cost=cost,
            original_prompt=task_in.prompt
        )
        
        return {
            "success": True,
            "task_id": task_id,
            "coins_left": user.coins,
            "cost": cost,
            "free_generation": add_watermark
        }
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()

@app.get("/api/tasks/history")
async def api_task_history(user_id: int):
    tasks = database.get_user_tasks(user_id)
    result = []
    for task in tasks:
        # Rasm mavjudligini tekshirish
        image_url = None
        if task.status == "completed":
            image_url = f"/static/outputs/task_{task.id}.jpg"
            
        result.append({
            "id": task.id,
            "prompt": task.prompt,
            "style": task.style,
            "ratio": task.ratio,
            "steps": task.steps,
            "status": task.status,
            "created_at": task.created_at.isoformat(),
            "image_url": image_url
        })
    return result

@app.get("/api/tasks/{task_id}/status")
async def api_task_status(task_id: str):
    session = database.Session()
    try:
        task = session.query(database.Task).filter(database.Task.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Vazifa topilmadi.")
        
        image_url = None
        if task.status == "completed":
            image_url = f"/static/outputs/task_{task.id}.jpg"
            
        # Get progress from Redis
        progress_val = redis_queue.r.get(f"task_progress:{task_id}")
        progress = int(progress_val) if progress_val else 0
            
        return {
            "id": task.id,
            "user_id": task.user_id,
            "prompt": task.prompt,
            "status": task.status,
            "style": task.style,
            "ratio": task.ratio,
            "steps": task.steps,
            "progress": progress,
            "image_url": image_url
        }
    finally:
        session.close()

# --- GPU Worker uchun API Endpointlar ---

@app.post("/api/tasks/{task_id}/status-update")
async def api_task_status_update(task_id: str, request: Request):
    data = await request.json()
    status = data.get("status")
    database.update_task_status(task_id, status)
    return {"success": True}

@app.post("/api/tasks/{task_id}/progress")
async def api_task_progress(task_id: str, request: Request):
    data = await request.json()
    progress = data.get("progress", 0)
    redis_queue.r.set(f"task_progress:{task_id}", progress, ex=120)
    return {"success": True}

@app.post("/api/tasks/{task_id}/refund")
async def api_task_refund(task_id: str, request: Request):
    data = await request.json()
    cost = data.get("cost", 0)
    user_id = data.get("user_id")
    
    database.update_task_status(task_id, "failed")
    if cost > 0:
        database.update_user_coins(user_id, cost)
    return {"success": True}

@app.post("/api/tasks/{task_id}/upload")
async def api_task_upload(task_id: str, file: UploadFile = File(...)):
    output_path = f"static/outputs/task_{task_id}.jpg"
    try:
        with open(output_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Baza holatini completed ga o'tkazish
        database.update_task_status(task_id, "completed")
        logger.info(f"[API] Task {task_id} rasmi muvaffaqiyatli yuklandi: {output_path}")
        
        # Telegram orqali foydalanuvchini xabardor qilish (Agar Telegram Bot token sozlangan bo'lsa)
        session = database.Session()
        task = session.query(database.Task).filter(database.Task.id == task_id).first()
        if task and tg_bot:
            try:
                # Telegramga rasm va tafsilotlarni yuborish
                with open(output_path, "rb") as photo:
                    caption = (
                        f"✨ <b>Rasm tayyor! (Veb-sayt orqali)</b>\n\n"
                        f"📝 <b>Prompt:</b> {task.prompt}\n"
                        f"🎨 <b>Uslub:</b> {task.style}\n"
                        f"📐 <b>O'lcham:</b> {task.ratio}\n"
                    )
                    await tg_bot.send_photo(task.user_id, photo, caption=caption, parse_mode="HTML")
            except Exception as tg_err:
                logger.error(f"[API TG NOTIFY] Telegram xabar yuborishda xatolik: {str(tg_err)}")
        session.close()
        
        return {"success": True, "image_url": f"/static/outputs/task_{task_id}.jpg"}
    except Exception as e:
        logger.error(f"[API UPLOAD ERROR] {str(e)}")
        raise HTTPException(status_code=500, detail=f"Faylni yuklashda xatolik: {str(e)}")

# Mount static folder
app.mount("/static", StaticFiles(directory="static"), name="static")

# Redirection for home page (index.html)
@app.get("/")
async def get_index():
    return FileResponse("static/index.html")
