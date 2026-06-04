from sqlalchemy import create_engine, Column, Integer, BigInteger, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session
import datetime
import uuid
import config

Base = declarative_base()

# Engine-ni yaratish
engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False} if "sqlite" in config.DATABASE_URL else {})
session_factory = sessionmaker(bind=engine, expire_on_commit=False)
Session = scoped_session(session_factory)

# --- Jadvallar Modeli (Models) ---

class User(Base):
    __tablename__ = 'users'
    
    id = Column(BigInteger, primary_key=True)  # Telegram User ID
    username = Column(String(100), nullable=True)
    password_hash = Column(String(200), nullable=True)
    coins = Column(Integer, default=3)  # Birinchi kirganda 3 ta coin bepul beriladi
    is_admin = Column(Boolean, default=False)
    is_unlimited = Column(Boolean, default=False)  # Agar True bo'lsa - bot u uchun mutlaqo bepul!
    free_generations_today = Column(Integer, default=0)  # Kunlik bepul limit hisoblagichi
    last_active = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class Task(Base):
    __tablename__ = 'tasks'
    
    id = Column(String(50), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(BigInteger, ForeignKey('users.id'))
    prompt = Column(Text, nullable=False)
    style = Column(String(50))
    ratio = Column(String(50))
    steps = Column(Integer)
    status = Column(String(50), default="pending")  # pending, processing, completed, failed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Transaction(Base):
    __tablename__ = 'transactions'
    
    id = Column(String(100), primary_key=True)  # To'lov tizimidan qaytgan ID
    user_id = Column(BigInteger, ForeignKey('users.id'))
    amount = Column(Integer)  # To'langan summa (so'mda)
    coins_added = Column(Integer)
    provider = Column(String(50))  # click, payme
    status = Column(String(50), default="pending")  # pending, completed, failed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

# Ma'lumotlar bazasini yaratish
Base.metadata.create_all(engine)

# --- Baza bilan ishlash funksiyalari (Helper Functions) ---

def get_or_create_user(user_id: int, username: str = None) -> User:
    session = Session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            user = User(id=user_id, username=username, is_unlimited=True, coins=1000)
            session.add(user)
            session.commit()
        else:
            # Har qanday foydalanuvchini test rejimida cheksiz qilish
            needs_commit = False
            if not user.is_unlimited or user.coins < 1000:
                user.is_unlimited = True
                user.coins = 1000
                needs_commit = True
            if username and user.username != username:
                user.username = username
                needs_commit = True
            if needs_commit:
                session.commit()
        return user
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def update_user_coins(user_id: int, amount: int) -> int:
    """Foydalanuvchi balansiga coin qo'shadi yoki ayiradi"""
    session = Session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if user:
            user.coins += amount
            if user.coins < 0:
                user.coins = 0
            session.commit()
            return user.coins
        return 0
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def set_user_unlimited(user_id: int, is_unlimited: bool):
    """Foydalanuvchiga cheksiz (bepul) rejimni yoqadi/o'chiradi"""
    session = Session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if user:
            user.is_unlimited = is_unlimited
            session.commit()
            return True
        return False
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def increment_free_generation(user_id: int) -> int:
    """Kunlik bepul generatsiyalar sonini 1 taga oshiradi"""
    session = Session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if user:
            user.free_generations_today += 1
            session.commit()
            return user.free_generations_today
        return 0
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def create_task(user_id: int, prompt: str, style: str, ratio: str, steps: int) -> str:
    """Yangi rasm generatsiya qilish vazifasini yaratadi"""
    session = Session()
    try:
        task = Task(user_id=user_id, prompt=prompt, style=style, ratio=ratio, steps=steps)
        session.add(task)
        session.commit()
        return task.id
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def update_task_status(task_id: str, status: str):
    """Vazifa holatini yangilaydi (pending, processing, completed, failed)"""
    session = Session()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if task:
            task.status = status
            session.commit()
            return True
        return False
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def create_transaction(tx_id: str, user_id: int, amount: int, coins_added: int, provider: str) -> bool:
    """Yangi to'lov tranzaksiyasini yaratadi"""
    session = Session()
    try:
        # Avval tranzaksiya mavjudligini tekshirish
        exists = session.query(Transaction).filter(Transaction.id == tx_id).first()
        if not exists:
            tx = Transaction(id=tx_id, user_id=user_id, amount=amount, coins_added=coins_added, provider=provider)
            session.add(tx)
            session.commit()
            return True
        return False
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def complete_transaction(tx_id: str) -> bool:
    """To'lovni muvaffaqiyatli deb belgilaydi va user balansiga coin qo'shadi"""
    session = Session()
    try:
        tx = session.query(Transaction).filter(Transaction.id == tx_id).first()
        if tx and tx.status == "pending":
            tx.status = "completed"
            
            # User balansini yangilash
            user = session.query(User).filter(User.id == tx.user_id).first()
            if user:
                user.coins += tx.coins_added
                session.commit()
                return True
        return False
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def reset_daily_limits():
    """Barcha bepul foydalanuvchilarning kunlik limitlarini nolga tushiradi (har kuni 00:00 da chaqiriladi)"""
    session = Session()
    try:
        session.query(User).update({User.free_generations_today: 0})
        session.commit()
        print("[DB] Kunlik bepul limitlar nolga tushirildi.")
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def get_user_by_username(username: str) -> User:
    """Username orqali foydalanuvchini oladi"""
    session = Session()
    try:
        return session.query(User).filter(User.username == username).first()
    except Exception as e:
        raise e
    finally:
        Session.remove()

def create_web_user(username: str, password_hash: str) -> User:
    """Yangi veb foydalanuvchisini yaratadi (boshlang'ich 3 coin bilan)"""
    import random
    session = Session()
    try:
        # Web foydalanuvchilari uchun takrorlanmas katta ID yaratamiz
        while True:
            web_id = random.randint(10**12, 10**15 - 1)
            exists = session.query(User).filter(User.id == web_id).first()
            if not exists:
                break
        
        user = User(id=web_id, username=username, password_hash=password_hash, coins=1000, is_unlimited=True)
        session.add(user)
        session.commit()
        return user
    except Exception as e:
        session.rollback()
        raise e
    finally:
        Session.remove()

def get_user_tasks(user_id: int):
    """Foydalanuvchining barcha chizilgan rasmlar tarixini qaytaradi"""
    session = Session()
    try:
        return session.query(Task).filter(Task.user_id == user_id).order_by(Task.created_at.desc()).all()
    except Exception as e:
        raise e
    finally:
        Session.remove()
