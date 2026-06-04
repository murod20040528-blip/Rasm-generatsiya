# 🪐 O'zbek AI - Premium Image Generator Web App & Telegram Bot

An advanced, end-to-end AI image generation ecosystem featuring a premium **Canva/Midjourney-style Web Application** and a **Telegram Bot**. The system is powered by **Stable Diffusion XL (SDXL)**, featuring a scalable asynchronous architecture designed for high-performance deployment.

---

## 🎨 Project Overview

This project allows users to describe an image in **Uzbek** (or any other language). The system automatically translates the prompt to English in real-time, enhances it using advanced style chips (Realistic, Cyberpunk, Anime, Fantasy, Cinematic), and generates high-resolution, photorealistic images using **SDXL (RealVisXL V5.0)** with **Real-ESRGAN 4x upscaling**.

### 🌟 Key Features

*   **Canva & Midjourney-style UI:** Deep Dark Mode, neon accents, glassmorphic panels, and a clean left sidebar navigation layout.
*   **Split Workspace Canvas:** Organize controls (Aspect Ratio, Quality, Styles, Negative Prompts) on the left and see the real-time drawing process on the right.
*   **Asynchronous Queue System:** FastAPI handles user requests, database entries, and pushes tasks into a **Redis Queue**.
*   **Decoupled GPU Worker:** The GPU worker (`gpu_worker.py`) runs independently (e.g., in a free Google Colab T4 GPU instance), pulls tasks from Redis, generates images, and uploads the results back to the FastAPI backend.
*   **Real-time Progress Tracker:** Neural scanning loading bar displaying the generation progress from 0% to 100%.
*   **Before/After Comparison Slider:** Interactive vertical split slider comparing prompts directly with generated AI artwork.
*   **Real-time Smart Translator:** Auto-translation from Uzbek to English using Google Translator, with a smart segment-based filter preserving English tags.
*   **Dual-Platform Integration:** Users can generate images from the Web Interface or the Telegram Bot; final generated images are sent directly to their Telegram chat!
*   **Integrated Payment Gateways:** Automated webhooks for Click and Payme billing modules.

---

## 🏗 System Architecture

The project is built with scalability in mind. The frontend, backend, database, queue, and GPU rendering layers are entirely decoupled.

```mermaid
graph TD
    A[Web App Client / Vanilla JS] -->|HTTP REST API| B(FastAPI Backend)
    TG[Telegram Bot / aiogram] -->|HTTP/Database| B
    B -->|User Auth / DB Operations| DB[(SQLite Database)]
    B -->|Enqueue Tasks| R(Redis Queue)
    R -->|Pop Pending Tasks| W[GPU Worker / Diffusers SDXL]
    W -->|4x Upscale Real-ESRGAN| W
    W -->|Upload Image| B
    B -->|Websockets / Polling| A
    B -->|Direct Notification| TG
```

---

## 🛠 Tech Stack

*   **Frontend:** HTML5, Vanilla CSS3 (custom responsive layouts), Vanilla JavaScript (Tab management, 3D tilt, interactive slider).
*   **Backend API:** FastAPI (Uvicorn), Pydantic.
*   **Telegram Library:** Aiogram v3 (Asynchronous framework).
*   **Task Queue:** Redis, python-redis.
*   **AI Frameworks:** PyTorch, Hugging Face Diffusers, Real-ESRGAN.
*   **Database:** SQLite, SQLAlchemy (OR-Mapping).
*   **Deployment Tunnels:** SSH / Pinggy.

---

## 📂 File Structure

```text
├── static/                   # Frontend Web Application Assets
│   ├── css/style.css         # Premium CSS Design System
│   ├── js/app.js             # Real-time UI and API Polling logic
│   ├── assets/               # Local Gallery & UI graphics
│   └── index.html            # Main HTML layout
├── api.py                    # FastAPI Web Server & REST API Webhooks
├── bot.py                    # Telegram Bot Daemon
├── config.py                 # Central configurations & style matrices
├── database.py               # Database schemas and ORM helpers
├── gpu_worker.py             # Asynchronous task processor & SDXL model loader
├── image_generator.py        # Stable Diffusion XL & Real-ESRGAN Pipeline wrapper
├── redis_queue.py            # Redis Queue helper functions
├── colab_instructions.md     # Setup guide for 100% Google Colab deployment
├── startup_guide.md          # Hybrid Local/Colab deployment guide
├── requirements.txt          # Python dependency specifications
└── .env                      # Local Environment Secrets (Tokens & API IDs)
```

---

## 🚀 Deployment & Installation

Detailed instructions for running the project are available in the setup guides:
1.  **Mahalliy (Local) Gibrid Rejim:** [startup_guide.md](startup_guide.md)
2.  **100% Google Colab GPU Rejim:** [colab_instructions.md](colab_instructions.md)

### Quick Run (Local Development)

1.  Clone the repository and install dependencies:
    ```bash
    git clone https://github.com/your-username/ozbek-ai-image-generator.git
    cd ozbek-ai-image-generator
    pip install -r requirements.txt
    ```
2.  Configure `.env` file with your parameters:
    ```env
    BOT_TOKEN=your_telegram_bot_token
    ADMIN_IDS=your_telegram_user_id
    REDIS_URL=redis://localhost:6379/0
    BACKEND_URL=http://localhost:8000
    DATABASE_URL=sqlite:///database.db
    ```
3.  Start your local Redis instance and launch the FastAPI server:
    ```bash
    uvicorn api:app --reload --host 0.0.0.0 --port 8000
    ```
4.  Run the Telegram Bot and GPU Worker in separate terminals:
    ```bash
    python bot.py
    python gpu_worker.py
    ```

---

## 🪐 Portfolio Showcase
This project illustrates a strong understanding of **system architecture**, **asynchronous task queuing**, **decoupled AI inference pipelines**, and **modern premium UI/UX design**. It is an ideal addition to any portfolio focusing on full-stack web development and AI system integrations.

Developed with 💜 by [Murod](https://github.com/your-username).
