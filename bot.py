import asyncio
import logging
from aiogram import Bot, Dispatcher, html, F
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from deep_translator import GoogleTranslator
import base64

import config
import database
import redis_queue

# Logger sozlamalari
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Botni yaratish
bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- FSM States ---
class GenerateStates(StatesGroup):
    waiting_for_prompt = State()
    waiting_for_style = State()
    waiting_for_ratio = State()
    waiting_for_quality = State()

# --- Helper payment links ---
def get_payment_link(user_id: int, pack_id: str, provider: str) -> str:
    pack = config.COIN_PRICES[pack_id]
    amount = pack["price"]
    
    if provider == "click":
        return (
            f"https://my.click.uz/services/pay?"
            f"service_id={config.CLICK_SERVICE_ID}&"
            f"merchant_id={config.CLICK_MERCHANT_ID}&"
            f"amount={amount}&"
            f"transaction_param={user_id}:{pack_id}"
        )
    elif provider == "payme":
        payme_params = f"m={config.PAYME_MERCHANT_ID};ac.user_id={user_id};ac.pack_id={pack_id};a={amount * 100}"
        b64_params = base64.b64encode(payme_params.encode('utf-8')).decode('utf-8')
        return f"https://checkout.paycom.uz/{b64_params}"
    return "#"

# --- Reply Keyboards ---
def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎨 Rasm Chizish")],
            [KeyboardButton(text="👤 Profil va Balans"), KeyboardButton(text="🪙 Coin Sotib Olish")],
            [KeyboardButton(text="ℹ️ Yordam")]
        ],
        resize_keyboard=True
    )

# --- Command Handlers ---

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()  # Start bosilganda FSM holatlarini tozalash
    user_id = message.from_user.id
    username = message.from_user.username
    
    user = database.get_or_create_user(user_id, username)
    
    welcome_text = (
        f"👋 <b>Assalomu alaykum, {html.bold(message.from_user.full_name)}!</b>\n\n"
        f"Men siz yozgan promptlar asosida o'ta yuqori sifatli rasmlar chizuvchi botman.\n\n"
        f"🎁 Sizga boshlanishiga <b>3 ta bepul coin</b> berildi!\n"
        f"Balansingizni tekshirish uchun <b>👤 Profil va Balans</b> tugmasini bosing.\n\n"
        f"Rasm chizishni boshlash uchun quyidagi menyudan <b>🎨 Rasm Chizish</b> tugmasini tanlang."
    )
    await message.answer(welcome_text, parse_mode="HTML", reply_markup=get_main_keyboard())

@dp.message(F.text == "👤 Profil va Balans")
async def show_profile(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    user = database.get_or_create_user(user_id, message.from_user.username)
    
    status_label = "💎 Cheksiz (Admin/Premium)" if user.is_unlimited else "🆓 Bepul foydalanuvchi"
    profile_text = (
        f"👤 <b>Sizning Profilingiz:</b>\n\n"
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n"
        f"🎭 <b>Username:</b> @{html.quote(user.username) if user.username else 'yoq'}\n"
        f"🪙 <b>Coin Balansingiz:</b> {user.coins} coin\n"
        f"⭐ <b>Tizim statusi:</b> {status_label}\n"
    )
    if not user.is_unlimited:
        profile_text += f"📅 <b>Bugungi bepul generatsiyalar:</b> {user.free_generations_today}/{config.FREE_LIMIT_DAILY}"
        
    await message.answer(profile_text, parse_mode="HTML")

@dp.message(F.text == "ℹ️ Yordam")
async def show_help(message: Message, state: FSMContext):
    await state.clear()
    help_text = (
        "💡 <b>Botdan to'g'ri foydalanish qoidalari:</b>\n\n"
        "1️⃣ Promptlarni <b>istalgan tilda</b> yozishingiz mumkin (O'zbek, Rus, Ingliz va h.k.). Bot ularni avtomatik tarzda inglizchaga tarjima qilib rasm chizadi.\n"
        "2️⃣ Rasm chizish menyusida o'zingizga yoqqan uslub (style) va format (aspect ratio)ni tanlang.\n"
        "3️⃣ Bepul foydalanuvchilar kuniga 3 ta bepul rasm chiza oladilar. Ularda rasm ustiga bot watermark'i yoziladi.\n"
        "4️⃣ Premium rejimda rasm o'ta tiniq, watermark'larsiz va 4x upscaler yordamida chiziladi."
    )
    await message.answer(help_text, parse_mode="HTML")

# --- Coin Sotib Olish (Monetization) ---

@dp.message(F.text == "🪙 Coin Sotib Olish")
async def show_shop(message: Message, state: FSMContext):
    await state.clear()
    markup = InlineKeyboardMarkup(row_width=1, inline_keyboard=[])
    for pack_id, pack_info in config.COIN_PRICES.items():
        markup.inline_keyboard.append([
            InlineKeyboardButton(text=pack_info["label"], callback_data=f"buy_pack_{pack_id}")
        ])
    
    await message.answer(
        "🛒 <b>Coinlar sotib olish do'koni:</b>\n\n"
        "Balansingizni to'ldirish uchun quyidagi tariflardan birini tanlang:",
        parse_mode="HTML",
        reply_markup=markup
    )

@dp.callback_query(F.data.startswith("buy_pack_"))
async def process_buy_pack(call: CallbackQuery):
    pack_id = call.data.replace("buy_pack_", "")
    user_id = call.from_user.id
    
    click_url = get_payment_link(user_id, pack_id, "click")
    payme_url = get_payment_link(user_id, pack_id, "payme")
    
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Click orqali to'lash", url=click_url)],
        [InlineKeyboardButton(text="💳 Payme orqali to'lash", url=payme_url)]
    ])
    
    await call.message.edit_text(
        "To'lovni amalga oshirish uchun quyidagi tugmalardan birini bosing:\n"
        "<i>(To'lov tugagandan so'ng coinlar balansingizga avtomatik yuklanadi)</i>",
        reply_markup=markup,
        parse_mode="HTML"
    )

# --- Admin Panel Commands ---

@dp.message(Command("give_coins"))
async def admin_give_coins(message: Message):
    user_id = message.from_user.id
    user = database.get_or_create_user(user_id, message.from_user.username)
    
    if not user.is_admin:
        return
        
    try:
        parts = message.text.split()
        target_id = int(parts[1])
        amount = int(parts[2])
        
        new_balance = database.update_user_coins(target_id, amount)
        await message.answer(f"✅ User <code>{target_id}</code> balansiga {amount} coin qo'shildi. Yangi balans: {new_balance} coin.", parse_mode="HTML")
        await bot.send_message(target_id, f"🪙 Sizning balansingizga admin tomonidan <b>{amount} coin</b> qo'shildi! Hozirgi balans: {new_balance} coin.", parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Xato: `/give_coins <user_id> <amount>` ko'rinishida yozing. Tafsilot: {str(e)}")

@dp.message(Command("set_unlimited"))
async def admin_set_unlimited(message: Message):
    user_id = message.from_user.id
    user = database.get_or_create_user(user_id, message.from_user.username)
    
    if not user.is_admin:
        return
        
    try:
        parts = message.text.split()
        target_id = int(parts[1])
        flag = int(parts[2]) == 1
        
        database.set_user_unlimited(target_id, flag)
        status = "faollashtirildi" if flag else "o'chirildi"
        await message.answer(f"✅ User <code>{target_id}</code> uchun bepul rejim {status}.", parse_mode="HTML")
        await bot.send_message(target_id, f"⭐ Siz uchun botdan bepul foydalanish rejimi admin tomonidan <b>{status.upper()}</b>!", parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Xato: `/set_unlimited <user_id> <1/0>` ko'rinishida yozing. Tafsilot: {str(e)}")

@dp.message(Command("stats"))
async def admin_stats(message: Message):
    user_id = message.from_user.id
    user = database.get_or_create_user(user_id, message.from_user.username)
    
    if not user.is_admin:
        return
        
    sizes = redis_queue.get_queue_sizes()
    await message.answer(
        f"📊 <b>Bot statistikasi:</b>\n\n"
        f"👑 Premium navbatdagi vazifalar: <b>{sizes['premium']} ta</b>\n"
        f"🆓 Bepul navbatdagi vazifalar: <b>{sizes['free']} ta</b>",
        parse_mode="HTML"
    )

# --- Image Generation Flow (FSM) ---

@dp.message(F.text == "🎨 Rasm Chizish")
async def start_generation(message: Message, state: FSMContext):
    user_id = message.from_user.id
    user = database.get_or_create_user(user_id, message.from_user.username)
    
    if redis_queue.check_rate_limit(user_id):
        await message.answer("⚠️ Iltimos, shoshilmang! Sekundiga faqat bitta murojaat qilish mumkin.")
        return
        
    if not user.is_unlimited and user.coins <= 0:
        if user.free_generations_today >= config.FREE_LIMIT_DAILY:
            await message.answer(
                "⚠️ Sizning bugungi bepul limitlaringiz tugadi!\n\n"
                "Rasm chizishni davom ettirish uchun <b>🪙 Coin Sotib Olish</b> menyusiga o'ting.",
                reply_markup=get_main_keyboard(),
                parse_mode="HTML"
            )
            return
            
    await state.set_state(GenerateStates.waiting_for_prompt)
    await message.answer(
        "📝 <b>Rasm uchun prompt (tavsif) yozing:</b>\n\n"
        "Buni <b>istalgan tilda</b> yozishingiz mumkin. Men uni avtomatik inglizchaga tarjima qilaman.\n"
        "Masalan: <code>loy suvida o'ynayotgan multfilm mushukchasi, 3d render, shirin</code>",
        parse_mode="HTML"
    )

# Main menu tugmalari bosilganda FSM prompt qabul qilish jarayonidan chiqib ketish
@dp.message(GenerateStates.waiting_for_prompt, ~F.text.in_({"🎨 Rasm Chizish", "👤 Profil va Balans", "🪙 Coin Sotib Olish", "ℹ️ Yordam"}))
async def process_prompt(message: Message, state: FSMContext):
    original_prompt = message.text
    
    # Avtomatik tarjima qilish (Event loop-ni bloklamaslik uchun alohida thread-da ishlatamiz)
    try:
        loop = asyncio.get_event_loop()
        translated_prompt = await loop.run_in_executor(
            None,
            lambda: GoogleTranslator(source='auto', target='en').translate(original_prompt)
        )
        logger.info(f"[TRANSLATE] {original_prompt} -> {translated_prompt}")
    except Exception as e:
        logger.error(f"[TRANSLATE ERROR] {str(e)}")
        translated_prompt = original_prompt
        
    await state.update_data(prompt=translated_prompt, original_prompt=original_prompt)
    
    # Uslubni tanlash inline klaviaturasi
    markup = InlineKeyboardMarkup(inline_keyboard=[], row_width=2)
    buttons = []
    for style_name in config.STYLES.keys():
        buttons.append(InlineKeyboardButton(text=style_name, callback_data=f"style_{style_name}"))
    markup.inline_keyboard.append(buttons[:2])
    markup.inline_keyboard.append(buttons[2:4])
    markup.inline_keyboard.append([buttons[4]])
    
    await state.set_state(GenerateStates.waiting_for_style)
    
    text = "🎨 <b>Rasm uslubini (Style) tanlang:</b>"
    if original_prompt.lower() != translated_prompt.lower():
        text = f"🌐 <b>Tarjima (EN):</b> <code>{html.quote(translated_prompt)}</code>\n\n" + text
        
    await message.answer(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query(F.data.startswith("style_"), GenerateStates.waiting_for_style)
async def process_style(call: CallbackQuery, state: FSMContext):
    style_name = call.data.replace("style_", "")
    await state.update_data(style=style_name)
    
    markup = InlineKeyboardMarkup(inline_keyboard=[], row_width=2)
    buttons = []
    for ratio_name in config.ASPECT_RATIOS.keys():
        buttons.append(InlineKeyboardButton(text=ratio_name, callback_data=f"ratio_{ratio_name}"))
    markup.inline_keyboard.append(buttons[:2])
    markup.inline_keyboard.append(buttons[2:4])
    
    await state.set_state(GenerateStates.waiting_for_ratio)
    await call.message.edit_text("📐 <b>Rasm o'lchamini (Aspect Ratio) tanlang:</b>", reply_markup=markup, parse_mode="HTML")

@dp.callback_query(F.data.startswith("ratio_"), GenerateStates.waiting_for_ratio)
async def process_ratio(call: CallbackQuery, state: FSMContext):
    ratio_name = call.data.replace("ratio_", "")
    await state.update_data(ratio=ratio_name)
    
    user_id = call.from_user.id
    user = database.get_or_create_user(user_id, call.from_user.username)
    
    if user.is_unlimited:
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏎 Oddiy Rasm (50 qadam) - Tekin", callback_data="quality_normal")],
            [InlineKeyboardButton(text="🏆 Sifatli HD (100 qadam) - Tekin", callback_data="quality_hd")],
            [InlineKeyboardButton(text="💎 8K Ultra HD (150 qadam) - Tekin", callback_data="quality_uhd")],
            [InlineKeyboardButton(text="🌌 Maksimal Sifat (200 qadam) - Tekin", callback_data="quality_max")]
        ])
        await state.set_state(GenerateStates.waiting_for_quality)
        await call.message.edit_text("⚡️ <b>Rasm sifatini tanlang:</b>", reply_markup=markup, parse_mode="HTML")
        
    elif user.coins > 0:
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🏎 Oddiy Rasm (50 qadam) - {config.GENERATE_COST} Coin", callback_data="quality_normal")],
            [InlineKeyboardButton(text=f"🏆 Sifatli HD (100 qadam) - {config.HD_GENERATE_COST} Coin", callback_data="quality_hd")],
            [InlineKeyboardButton(text=f"💎 8K Ultra HD (150 qadam) - {config.UHD_8K_COST} Coin", callback_data="quality_uhd")],
            [InlineKeyboardButton(text=f"🌌 Maksimal Sifat (200 qadam) - {config.MAX_8K_COST} Coin", callback_data="quality_max")]
        ])
        await state.set_state(GenerateStates.waiting_for_quality)
        await call.message.edit_text("⚡️ <b>Rasm sifatini tanlang:</b>", reply_markup=markup, parse_mode="HTML")
        
    else:
        data = await state.get_data()
        await state.clear()
        
        wait_text = "⏳ Vazifa bepul navbatga qo'shildi. Rasm tayyorlanmoqda, iltimos kuting..."
        if data.get("original_prompt") != data["prompt"]:
            wait_text = f"🌐 <b>Tarjima (EN):</b> <code>{html.quote(data['prompt'])}</code>\n\n" + wait_text
            
        await call.message.edit_text(wait_text, parse_mode="HTML")
        
        task_id = database.create_task(user_id, data["prompt"], data["style"], data["ratio"], steps=config.FREE_STEPS)
        database.increment_free_generation(user_id)
        
        redis_queue.push_to_queue(
            task_id=task_id,
            user_id=user_id,
            prompt=data["prompt"],
            style=data["style"],
            ratio=data["ratio"],
            steps=config.FREE_STEPS,
            is_premium=False,
            resolution=config.FREE_RESOLUTION,
            upscale=False,
            add_watermark=True,
            cost=0,
            original_prompt=data.get("original_prompt")
        )

@dp.callback_query(F.data.startswith("quality_"), GenerateStates.waiting_for_quality)
async def process_quality(call: CallbackQuery, state: FSMContext):
    quality_type = call.data.replace("quality_", "")
    user_id = call.from_user.id
    user = database.get_or_create_user(user_id, call.from_user.username)
    
    data = await state.get_data()
    await state.clear()
    
    steps = 50
    upscale = False
    cost = 0
    
    if quality_type == "normal":
        steps = 50
        upscale = False
        cost = config.GENERATE_COST
    elif quality_type == "hd":
        steps = 100
        upscale = False
        cost = config.HD_GENERATE_COST
    elif quality_type == "uhd":
        steps = 150
        upscale = True
        cost = config.UHD_8K_COST
    elif quality_type == "max":
        steps = 200
        upscale = True
        cost = config.MAX_8K_COST
        
    if user.is_unlimited:
        cost = 0
        
    if user.coins < cost:
        await call.message.edit_text(
            f"❌ Balansingizda yetarli mablag' mavjud emas. Ushbu sifat uchun <b>{cost} coin</b> talab qilinadi.\n\n"
            f"Sizda: <b>{user.coins} coin</b> bor.",
            parse_mode="HTML"
        )
        return
        
    if cost > 0:
        database.update_user_coins(user_id, -cost)
        
    task_id = database.create_task(user_id, data["prompt"], data["style"], data["ratio"], steps=steps)
    
    redis_queue.push_to_queue(
        task_id=task_id,
        user_id=user_id,
        prompt=data["prompt"],
        style=data["style"],
        is_premium=True,
        ratio=data["ratio"],
        steps=steps,
        upscale=upscale,
        add_watermark=False,
        cost=cost,
        original_prompt=data.get("original_prompt")
    )
    
    wait_text = (
        f"⏳ Vazifa <b>premium navbatga</b> muvaffaqiyatli qo'shildi!\n\n"
        f"Sizdan yechildi: <b>{cost} coin</b>.\n"
        f"Rasm tayyor bo'lishi bilan bot orqali yuboriladi."
    )
    if data.get("original_prompt") != data["prompt"]:
        wait_text = f"🌐 <b>Tarjima (EN):</b> <code>{html.quote(data['prompt'])}</code>\n\n" + wait_text
        
    await call.message.edit_text(wait_text, parse_mode="HTML")

# --- Umumiy xabarlar handler-i (FSM holatidan tashqarida yozilganda) ---
@dp.message()
async def default_handler(message: Message):
    help_text = (
        "💡 <b>Rasm chizishni boshlash uchun</b> menyudan <b>🎨 Rasm Chizish</b> tugmasini bosing.\n\n"
        "Agar siz allaqachon so'rov yuborgan bo'lsangiz va bot javob bermagan bo'lsa, "
        "bot qayta ishga tushirilganligi sababli sizning jarayoningiz to'xtab qolgan bo'lishi mumkin. "
        "Iltimos, qaytadan <b>🎨 Rasm Chizish</b> tugmasini bosing."
    )
    await message.answer(help_text, parse_mode="HTML", reply_markup=get_main_keyboard())

# --- Botni ishga tushirish (Polling) ---
async def main():
    logger.info("Aiogram Telegram bot polling rejimida ishga tushmoqda...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
