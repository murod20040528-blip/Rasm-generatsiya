import torch
from diffusers import DiffusionPipeline
import shutil
import huggingface_hub
from PIL import Image, ImageDraw, ImageFont
import config
import os

# --- Hugging Face Deprecation Monkey Patch ---
if not hasattr(huggingface_hub, "cached_download"):
    huggingface_hub.cached_download = huggingface_hub.hf_hub_download

# --- PyTorch Autocast Monkey Patch for Real-ESRGAN ---
import torch.cuda.amp
class DummyAutocast:
    def __init__(self, *args, **kwargs):
        pass
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass
    def __call__(self, fn):
        return fn

torch.cuda.amp.autocast = DummyAutocast

from RealESRGAN import RealESRGAN

class ImageGenerator:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.pipe = None
        self.upscaler = None
        print(f"[INFO] Tizim aniqlandi. Qurilma: {self.device.upper()}")

    def load_model(self):
        """Modelni xotiraga yuklaydi"""
        if self.pipe is None:
            print(f"[INFO] '{config.MODEL_ID}' SDXL modeli yuklanmoqda...")
            torch_dtype = torch.float16 if self.device == "cuda" else torch.float32
            
            try:
                self.pipe = DiffusionPipeline.from_pretrained(
                    config.MODEL_ID,
                    torch_dtype=torch_dtype,
                    use_safetensors=True,
                    variant="fp16" if self.device == "cuda" else None,
                    safety_checker=None,
                    requires_safety_checker=False
                )
                
                if self.device == "cuda":
                    self.pipe.enable_model_cpu_offload()
                    self.pipe.enable_attention_slicing()
                    self.pipe.enable_vae_slicing()
                    print("[INFO] GPU uchun VAE, Attention va CPU Offload optimallashtirishlari faollashtirildi.")
                else:
                    self.pipe.to(self.device)
                
                print("[INFO] SDXL modeli muvaffaqiyatli yuklandi!")
            except Exception as e:
                print(f"[ERROR] Modelni yuklashda xatolik: {str(e)}")
                raise e

    def load_upscaler(self):
        """Real-ESRGAN 4x upscaler modelini yuklaydi"""
        if self.upscaler is None:
            print("[INFO] Real-ESRGAN 4x upscaler yuklanmoqda...")
            try:
                os.makedirs("weights", exist_ok=True)
                weights_path = os.path.abspath('weights/RealESRGAN_x4.pth')
                
                if not os.path.exists(weights_path):
                    print(f"[INFO] Upscaler og'irliklari yuklab olinmoqda: {weights_path}...")
                    cached_file = huggingface_hub.hf_hub_download(
                        repo_id="ai-forever/Real-ESRGAN", 
                        filename="RealESRGAN_x4.pth"
                    )
                    shutil.copy(cached_file, weights_path)
                    print(f"[SUCCESS] Upscaler fayli saqlandi: {weights_path}")
                
                self.upscaler = RealESRGAN(self.device, scale=4)
                self.upscaler.load_weights(weights_path, download=False)
                print("[INFO] Real-ESRGAN upscaler muvaffaqiyatli yuklandi!")
            except Exception as e:
                print(f"[ERROR] Upscaler yuklashda xatolik: {str(e)}")
                raise e

    def apply_watermark(self, image: Image.Image, text: str = config.WATERMARK_TEXT) -> Image.Image:
        """Bepul foydalanuvchilar uchun rasm o'ng pastki burchagiga yarim shaffof watermark qo'yadi"""
        draw = ImageDraw.Draw(image)
        width, height = image.size
        
        # Standart PIL shrifti
        font = ImageFont.load_default()
        
        # Matn o'lchamini hisoblash
        try:
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
        except AttributeError:
            text_width, text_height = draw.textsize(text, font=font) if hasattr(draw, "textsize") else (160, 15)
            
        margin = 15
        x = width - text_width - margin
        y = height - text_height - margin
        
        # Orqa fonga qora rangli yarim shaffof to'rtburchak chizish
        overlay = Image.new('RGBA', image.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.rectangle(
            [x - 8, y - 6, width - margin + 8, height - margin + 6],
            fill=(0, 0, 0, 160)
        )
        
        # Asosiy rasm bilan qoplamani birlashtirish
        image = Image.alpha_composite(image.convert('RGBA'), overlay).convert('RGB')
        
        # Matnni oq rangda yozish
        draw = ImageDraw.Draw(image)
        draw.text((x, y), text, fill=(255, 255, 255), font=font)
        return image

    def generate(self, prompt: str, style_name: str, ratio_name: str, steps: int = 30, 
                 resolution: tuple = None, upscale: bool = False, add_watermark: bool = False, 
                 output_path: str = "output.jpg", callback=None, callback_steps=1) -> str:
        """Rasm generatsiya qilish, upscaling va watermark logikasi"""
        self.load_model()
        
        # Uslubni qo'shish
        style_suffix = config.STYLES.get(style_name, "")
        full_prompt = f"{prompt}{style_suffix}"
        
        # O'lchamni belgilash
        if resolution:
            width, height = resolution
        else:
            width, height = config.ASPECT_RATIOS.get(ratio_name, (1024, 1024))
            
        print(f"[WORKER] Generatsiya boshlandi: '{full_prompt}' | O'lcham: {width}x{height} | Qadamlar: {steps}")
        
        import random
        seed = random.randint(0, 2**32 - 1)
        generator = torch.Generator(device=self.device).manual_seed(seed)
        print(f"[WORKER] Seed yaratildi: {seed} (Qurilma: {self.device.upper()})")
        
        try:
            # Rasm chizish
            neg_prompt = getattr(config, "DEFAULT_NEGATIVE_PROMPT", "bad anatomy, deformed, blurry, low quality, distorted, extra limbs, bad proportions, duplicate, lowres, worst quality")
            result = self.pipe(
                prompt=full_prompt,
                negative_prompt=neg_prompt,
                num_inference_steps=steps,
                guidance_scale=getattr(config, "GUIDANCE_SCALE", 10.5),
                width=width,
                height=height,
                generator=generator,
                callback=callback,
                callback_steps=callback_steps
            )
            
            image = result.images[0].convert('RGB')
            
            # Sifatni 4x oshirish (faqat buyurtma berilgan bo'lsa)
            if upscale:
                print("[WORKER] Real-ESRGAN orqali 4x upscaling boshlandi...")
                self.load_upscaler()
                if self.device == "cuda":
                    torch.cuda.empty_cache()
                image = self.upscaler.predict(image)
                print("[WORKER] Upscaling tugallandi.")
                
            # Watermark qo'yish (bepul plan uchun)
            if add_watermark:
                print("[WORKER] Bepul plan uchun rasmga watermark qo'yilmoqda...")
                image = self.apply_watermark(image)
                
            # Rasmni saqlash
            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            image.save(output_path, "JPEG", quality=90, optimize=True)
            
            print(f"[WORKER SUCCESS] Rasm saqlandi: {output_path}")
            return output_path
        except Exception as e:
            print(f"[WORKER ERROR] Xatolik: {str(e)}")
            raise e
        finally:
            if self.device == "cuda":
                torch.cuda.empty_cache()
