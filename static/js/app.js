// 🪐 O'zbek AI - Premium Web Application Client Logic

// Application Global State
const state = {
    user: JSON.parse(localStorage.getItem('user')) || null,
    activeRatio: "1:1 (Kvadrat)",
    activeQuality: "normal",
    activeStyle: "Realistic 📸",
    typewriterIndex: 0,
    typewriterWords: [
        "Toshkent koʻchalarida uchib yurgan kelajak mashinasi, kiberpank uslubida...",
        "Chorvoq togʻlari tepasida quyosh botishi, oʻta realistik foto...",
        "Milliy kiyimdagi oʻzbek qizi, studiya chiroqlari ostida, 8k sifat..."
    ],
    isTypingPlaceholder: true,
    pollingIntervalId: null,
    translationDebounceTimer: null
};

// Initialize app when DOM loads
document.addEventListener("DOMContentLoaded", () => {
    initApp();
    setupAuthListeners();
    setupSidebarNavigation();
    setupTypewriter();
    setupSlider();
    setupWorkspaceListeners();
    setupBentoTilt();
    setupShopListeners();
    setupLightbox();
});

// App Initialization
function initApp() {
    if (state.user) {
        showDashboard();
    } else {
        showAuth();
    }
}

function showAuth() {
    document.getElementById("auth-section").classList.add("active");
    document.getElementById("dashboard-section").classList.add("hide");
    document.getElementById("auth-error").classList.add("hide");
}

function showDashboard() {
    document.getElementById("auth-section").classList.remove("active");
    document.getElementById("dashboard-section").classList.remove("hide");
    
    // Update user profile info
    document.getElementById("profile-username").textContent = state.user.username;
    fetchUserProfile();
    fetchUserHistory();
}

// Canva/Midjourney Sidebar Navigation Panel
function setupSidebarNavigation() {
    const menuItems = document.querySelectorAll(".menu-item");
    const panes = document.querySelectorAll(".tab-pane");
    
    menuItems.forEach(item => {
        item.addEventListener("click", () => {
            const tabName = item.getAttribute("data-tab");
            
            // Set active menu item
            menuItems.forEach(i => i.classList.remove("active"));
            item.classList.add("active");
            
            // Set active tab pane
            panes.forEach(pane => {
                pane.classList.remove("active");
                if (pane.id === `pane-${tabName}`) {
                    pane.classList.add("active");
                }
            });
        });
    });
}

// User Profile & history fetching
async function fetchUserProfile() {
    if (!state.user) return;
    try {
        const response = await fetch(`/api/user/profile?user_id=${state.user.user_id}`);
        if (response.ok) {
            const data = await response.json();
            document.getElementById("user-coins").textContent = data.coins;
            // Update cached coins
            state.user.coins = data.coins;
            localStorage.setItem('user', JSON.stringify(state.user));
        }
    } catch (err) {
        console.error("Profil ma'lumotlarini olishda xatolik:", err);
    }
}

async function fetchUserHistory() {
    if (!state.user) return;
    try {
        const response = await fetch(`/api/tasks/history?user_id=${state.user.user_id}`);
        if (response.ok) {
            const tasks = await response.json();
            renderHistory(tasks);
        }
    } catch (err) {
        console.error("Tarixni olishda xatolik:", err);
    }
}

function renderHistory(tasks) {
    const container = document.getElementById("history-container");
    container.innerHTML = "";
    
    if (tasks.length === 0) {
        container.innerHTML = `<div class="empty-history">Sizda hali chizilgan rasmlar mavjud emas. Yuqorida prompt yozib birinchi rasmingizni chizing!</div>`;
        return;
    }
    
    tasks.forEach(task => {
        const card = document.createElement("div");
        card.className = "history-card";
        
        let statusBadge = "";
        let imgTag = "";
        
        if (task.status === "pending") {
            statusBadge = `<span class="history-badge" style="color: #FBBF24;"><i class="fa-solid fa-spinner fa-spin"></i> Kutilmoqda</span>`;
            imgTag = `<i class="fa-solid fa-hourglass-start" style="font-size: 40px; color: var(--text-muted);"></i>`;
        } else if (task.status === "processing") {
            statusBadge = `<span class="history-badge" style="color: #60A5FA;"><i class="fa-solid fa-circle-nodes fa-spin"></i> Chizilmoqda</span>`;
            imgTag = `<i class="fa-solid fa-wand-magic-sparkles fa-pulse" style="font-size: 40px; color: var(--color-blue);"></i>`;
        } else if (task.status === "failed") {
            statusBadge = `<span class="history-badge" style="color: #F87171;"><i class="fa-solid fa-circle-exclamation"></i> Xatolik</span>`;
            imgTag = `<i class="fa-solid fa-triangle-exclamation" style="font-size: 40px; color: #EF4444;"></i>`;
        } else {
            statusBadge = `<span class="history-badge" style="color: #34D399;"><i class="fa-solid fa-circle-check"></i> Tayyor</span>`;
            imgTag = `<img src="${task.image_url}" alt="AI Generated Image" loading="lazy">`;
        }
        
        const createdDate = new Date(task.created_at).toLocaleDateString("uz-UZ", {
            hour: '2-digit',
            minute: '2-digit'
        });
        
        card.innerHTML = `
            <div class="history-thumb-wrapper">
                ${statusBadge}
                ${imgTag}
            </div>
            <div class="history-body">
                <p class="history-prompt" title="${task.prompt}">${task.prompt}</p>
                <div class="history-meta">
                    <span>${createdDate} | ${task.ratio.split(' ')[0]}</span>
                    ${task.status === "completed" ? `
                        <a href="${task.image_url}" download="ai-artwork-${task.id}.jpg" class="btn-history-dl" title="Yuklab olish">
                            <i class="fa-solid fa-download"></i>
                        </a>
                    ` : ""}
                </div>
            </div>
        `;
        container.appendChild(card);
    });
}

// Auth Login & Register tab switcher
function setupAuthListeners() {
    const tabLogin = document.getElementById("tab-login");
    const tabRegister = document.getElementById("tab-register");
    const btnSubmit = document.getElementById("btn-auth-submit");
    const authError = document.getElementById("auth-error");
    let isLoginMode = true;
    
    tabLogin.addEventListener("click", () => {
        isLoginMode = true;
        tabLogin.classList.add("active");
        tabRegister.classList.remove("active");
        btnSubmit.innerHTML = `<span>Kirish <i class="fa-solid fa-arrow-right-to-bracket"></i></span>`;
        authError.classList.add("hide");
    });
    
    tabRegister.addEventListener("click", () => {
        isLoginMode = false;
        tabRegister.classList.add("active");
        tabLogin.classList.remove("active");
        btnSubmit.innerHTML = `<span>Ro'yxatdan o'tish <i class="fa-solid fa-user-plus"></i></span>`;
        authError.classList.add("hide");
    });
    
    // Auth Form submission
    document.getElementById("auth-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const username = document.getElementById("username").value.trim();
        const password = document.getElementById("password").value;
        
        if (!username || !password) return;
        
        authError.classList.add("hide");
        
        const endpoint = isLoginMode ? "/api/auth/login" : "/api/auth/register";
        
        try {
            const response = await fetch(endpoint, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username, password })
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                state.user = {
                    user_id: data.user_id,
                    username: data.username,
                    coins: data.coins
                };
                localStorage.setItem('user', JSON.stringify(state.user));
                
                // Trigger success confetti!
                confetti({
                    particleCount: 100,
                    spread: 70,
                    origin: { y: 0.6 },
                    colors: ['#8B5CF6', '#06B6D4', '#ffffff']
                });
                
                showDashboard();
            } else {
                authError.textContent = data.detail || "Tizimda xatolik yuz berdi. Iltimos qayta urinib ko'ring.";
                authError.classList.remove("hide");
            }
        } catch (err) {
            authError.textContent = "Server bilan bog'lanishda xatolik yuz berdi.";
            authError.classList.remove("hide");
        }
    });
    
    // Log out listener
    document.getElementById("btn-logout").addEventListener("click", () => {
        state.user = null;
        localStorage.removeItem('user');
        showAuth();
    });
}

// ⌨️ Smart prompt Typing Animation & Placeholders
function setupTypewriter() {
    const typewriterText = document.getElementById("typewriter-text");
    const placeholderContainer = document.getElementById("placeholder-container");
    const promptInput = document.getElementById("prompt-input");
    
    let wordIndex = 0;
    let charIndex = 0;
    let isDeleting = false;
    
    function type() {
        if (!state.isTypingPlaceholder) return;
        
        const currentWord = state.typewriterWords[wordIndex];
        
        if (isDeleting) {
            typewriterText.textContent = currentWord.substring(0, charIndex - 1);
            charIndex--;
        } else {
            typewriterText.textContent = currentWord.substring(0, charIndex + 1);
            charIndex++;
        }
        
        let typeSpeed = isDeleting ? 30 : 60;
        
        if (!isDeleting && charIndex === currentWord.length) {
            typeSpeed = 3000; // Pause at full word
            isDeleting = true;
        } else if (isDeleting && charIndex === 0) {
            isDeleting = false;
            wordIndex = (wordIndex + 1) % state.typewriterWords.length;
            typeSpeed = 500; // Pause before typing next word
        }
        
        setTimeout(type, typeSpeed);
    }
    
    // Hide placeholder typewriter when input is focused or typed in
    promptInput.addEventListener("focus", () => {
        state.isTypingPlaceholder = false;
        placeholderContainer.classList.add("hide");
    });
    
    promptInput.addEventListener("blur", () => {
        if (promptInput.value === "") {
            state.isTypingPlaceholder = true;
            placeholderContainer.classList.remove("hide");
            charIndex = 0;
            isDeleting = false;
            type();
        }
    });
    
    // Trigger first typewriter
    type();
}

// 🔄 Drag & Drop Before/After split banner
function setupSlider() {
    const slider = document.getElementById("before-after-slider");
    const handle = document.getElementById("slider-handle");
    const leftSide = slider.querySelector(".left-side");
    
    let isDragging = false;
    
    function moveSlider(x) {
        const rect = slider.getBoundingClientRect();
        let positionRatio = (x - rect.left) / rect.width;
        
        // Boundaries
        if (positionRatio < 0.05) positionRatio = 0.05;
        if (positionRatio > 0.95) positionRatio = 0.95;
        
        const percent = positionRatio * 100;
        handle.style.left = `${percent}%`;
        leftSide.style.width = `${percent}%`;
    }
    
    // Mouse listeners
    handle.addEventListener("mousedown", (e) => {
        isDragging = true;
        e.preventDefault();
    });
    
    window.addEventListener("mouseup", () => {
        isDragging = false;
    });
    
    window.addEventListener("mousemove", (e) => {
        if (!isDragging) return;
        moveSlider(e.clientX);
    });
    
    // Mobile Touch listeners
    handle.addEventListener("touchstart", (e) => {
        isDragging = true;
    });
    
    window.addEventListener("touchend", () => {
        isDragging = false;
    });
    
    window.addEventListener("touchmove", (e) => {
        if (!isDragging) return;
        moveSlider(e.touches[0].clientX);
    });
}

// Workspace Dashboard & Generation Panel Setup
function setupWorkspaceListeners() {
    const promptInput = document.getElementById("prompt-input");
    const translationBox = document.getElementById("translation-box");
    const translatedPromptText = document.getElementById("translated-prompt-text");
    
    // Real-Time Smart melting translation with debounce
    promptInput.addEventListener("input", () => {
        clearTimeout(state.translationDebounceTimer);
        
        const text = promptInput.value.trim();
        if (!text) {
            translationBox.classList.add("hide");
            return;
        }
        
        // Show scanning blur text
        translationBox.classList.remove("hide");
        translatedPromptText.textContent = "Tarjima qilinmoqda...";
        
        state.translationDebounceTimer = setTimeout(async () => {
            try {
                const response = await fetch("/api/translate", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text })
                });
                
                if (response.ok) {
                    const data = await response.json();
                    
                    // Render the translated prompt
                    if (data.translated && data.translated.toLowerCase() !== text.toLowerCase()) {
                        translatedPromptText.textContent = data.translated;
                    } else {
                        // If translation is the same, hide box
                        translationBox.classList.add("hide");
                    }
                }
            } catch (err) {
                console.error("Tarjima qilishda xatolik:", err);
            }
        }, 800); // 800ms debounce delay
    });
    
    // Clickable Aspect Ratio Buttons
    const ratioBtns = document.querySelectorAll(".ratio-btn");
    ratioBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            ratioBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            state.activeRatio = btn.getAttribute("data-ratio");
        });
    });
    
    // Visual Quality Radio Options
    const qualityOptions = document.querySelectorAll(".quality-option");
    qualityOptions.forEach(opt => {
        opt.addEventListener("click", () => {
            qualityOptions.forEach(o => o.classList.remove("active"));
            opt.classList.add("active");
            state.activeQuality = opt.querySelector("input").value;
        });
    });
    
    // Clickable Style Buttons
    const styleBtns = document.querySelectorAll(".style-btn");
    styleBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            styleBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            state.activeStyle = btn.getAttribute("data-style");
        });
    });
    
    // Prompt Builder click chips
    const chips = document.querySelectorAll(".chip");
    chips.forEach(chip => {
        chip.addEventListener("click", () => {
            const tagValue = chip.getAttribute("data-tag");
            const currentValue = promptInput.value.trim();
            
            // Hide typewriter placeholder
            state.isTypingPlaceholder = false;
            document.getElementById("placeholder-container").classList.add("hide");
            
            if (currentValue) {
                promptInput.value = `${currentValue}, ${tagValue}`;
            } else {
                promptInput.value = tagValue;
            }
            
            // Trigger translation input listener manually
            promptInput.dispatchEvent(new Event("input"));
            
            // Glowing micro-animation
            chip.style.transform = "scale(0.9)";
            setTimeout(() => chip.style.transform = "scale(1)", 150);
        });
    });
    
    // Rasm Chizish Click Generator
    const btnGenerate = document.getElementById("btn-generate");
    const generationCanvas = document.getElementById("generation-canvas");
    const previewImg = document.getElementById("generated-image-preview");
    const scannerAnimation = document.getElementById("scanner-animation");
    const canvasActions = document.getElementById("canvas-actions");
    
    btnGenerate.addEventListener("click", async () => {
        const prompt = promptInput.value.trim();
        if (!prompt) {
            alert("Iltimos, rasm tasvirini (prompt) yozing!");
            return;
        }
        
        // Prevent clicking while polling
        btnGenerate.disabled = true;
        
        // Reveal loader canvas screen
        generationCanvas.classList.remove("hide");
        scannerAnimation.classList.remove("hide");
        canvasActions.classList.add("hide");
        
        // Set loading placeholder image or mist blur
        previewImg.src = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1964&auto=format&fit=crop";
        previewImg.classList.add("misty-blur");
        
        // Scroll to the canvas smoothly
        generationCanvas.scrollIntoView({ behavior: "smooth" });
        
        try {
            // Make API request to create task
            const response = await fetch("/api/tasks/create", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    user_id: state.user.user_id,
                    prompt: prompt,
                    style: state.activeStyle,
                    ratio: state.activeRatio,
                    quality_type: state.activeQuality
                })
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                const taskId = data.task_id;
                
                // Start polling status
                pollTaskStatus(taskId);
            } else {
                throw new Error(data.detail || "Server task yaratishni rad etdi.");
            }
            
        } catch (err) {
            alert(`Xatolik yuz berdi: ${err.message}`);
            resetGeneratorUI();
        }
    });
    
    function resetGeneratorUI() {
        btnGenerate.disabled = false;
        generationCanvas.classList.add("hide");
    }
    
    // Poll task status via API
    function pollTaskStatus(taskId) {
        if (state.pollingIntervalId) clearInterval(state.pollingIntervalId);
        
        state.pollingIntervalId = setInterval(async () => {
            try {
                const response = await fetch(`/api/tasks/${taskId}/status`);
                if (response.ok) {
                    const task = await response.json();
                    
                    if (task.status === "completed") {
                        clearInterval(state.pollingIntervalId);
                        
                        // Clean up progress text
                        const progressText = scannerAnimation.querySelector(".progress-text");
                        if (progressText) progressText.textContent = "Tayyor!";
                        
                        // Render final high quality image
                        previewImg.src = task.image_url;
                        previewImg.classList.remove("misty-blur");
                        
                        // Hide scanning overlay bar
                        scannerAnimation.classList.add("hide");
                        
                        // Show download/re-draw buttons
                        canvasActions.classList.remove("hide");
                        document.getElementById("btn-download-image").href = task.image_url;
                        
                        // Trigger victory Confetti!
                        confetti({
                            particleCount: 150,
                            spread: 80,
                            origin: { y: 0.7 },
                            colors: ['#06B6D4', '#8B5CF6', '#ffffff']
                        });
                        
                        // Update global user balance & task list
                        fetchUserProfile();
                        fetchUserHistory();
                        
                        btnGenerate.disabled = false;
                        
                    } else if (task.status === "failed") {
                        clearInterval(state.pollingIntervalId);
                        alert("Afsuski, AI rasm chizish jarayonida xatolik ro'y berdi. Coinlaringiz balansingizga qaytarildi.");
                        resetGeneratorUI();
                        fetchUserProfile();
                        fetchUserHistory();
                    } else {
                        // Update progress bar
                        let progressContainer = scannerAnimation.querySelector(".progress-container");
                        let progressFill = scannerAnimation.querySelector(".progress-fill");
                        let progressText = scannerAnimation.querySelector(".progress-text");
                        
                        if (!progressContainer) {
                            progressContainer = document.createElement("div");
                            progressContainer.className = "progress-container";
                            progressFill = document.createElement("div");
                            progressFill.className = "progress-fill";
                            progressContainer.appendChild(progressFill);
                            
                            progressText = document.createElement("div");
                            progressText.className = "progress-text";
                            
                            scannerAnimation.appendChild(progressContainer);
                            scannerAnimation.appendChild(progressText);
                        }
                        
                        const progress = task.progress || 0;
                        progressFill.style.width = `${progress}%`;
                        progressText.textContent = `Tayyorlanmoqda: ${progress}%`;
                    }
                }
            } catch (err) {
                console.error("Vazifa holatini olishda xatolik:", err);
            }
        }, 2000); // Poll every 2 seconds
    }
    
    // Reuse prompt action button
    document.getElementById("btn-reuse-prompt").addEventListener("click", () => {
        generationCanvas.classList.add("hide");
        promptInput.focus();
    });
}

// 🍱 Cultural Bento Grid Showcase - 3D Mouse Parallax Tilt Animation
function setupBentoTilt() {
    const cards = document.querySelectorAll(".tilt-card");
    
    cards.forEach(card => {
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left; // cursor X inside card
            const y = e.clientY - rect.top;  // cursor Y inside card
            
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;
            
            // Calculate tilt levels (max rotate +/- 8 degrees)
            const rotateX = ((centerY - y) / centerY) * 8;
            const rotateY = ((x - centerX) / centerX) * 8;
            
            card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(1.02)`;
        });
        
        card.addEventListener("mouseleave", () => {
            // Reset position smoothly
            card.style.transform = "perspective(1000px) rotateX(0) rotateY(0) scale(1)";
        });
    });
}

// 🪙 Coin shop purchase modals setup
function setupShopListeners() {
    const modal = document.getElementById("payment-modal");
    const btnClose = document.getElementById("btn-close-modal");
    const linkClick = document.getElementById("link-pay-click");
    const linkPayme = document.getElementById("link-pay-payme");
    
    const buyBtns = document.querySelectorAll(".btn-buy");
    
    buyBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            const packId = btn.getAttribute("data-pack");
            
            // click and payme integration parameters
            const userId = state.user.user_id;
            
            // Click url builder
            let clickPrice = 20000;
            if (packId === "pack_2") clickPrice = 50000;
            if (packId === "pack_3") clickPrice = 100000;
            
            const clickServiceId = "33682"; // Fallback static click service parameter
            const clickMerchantId = "26693";
            
            const clickUrl = `https://my.click.uz/services/pay?service_id=${clickServiceId}&merchant_id=${clickMerchantId}&amount=${clickPrice}&transaction_param=${userId}:${packId}`;
            
            // Payme url builder
            const paymeMerchantId = "64c8d57d54020a6e87f87ea5"; // Fallback static payme merchant ID
            const paymeParams = `m=${paymeMerchantId};ac.user_id=${userId};ac.pack_id=${packId};a=${clickPrice * 100}`;
            const b64Params = btoa(paymeParams);
            const paymeUrl = `https://checkout.paycom.uz/${b64Params}`;
            
            // Update links in the modal
            linkClick.href = clickUrl;
            linkPayme.href = paymeUrl;
            
            // Show modal
            modal.classList.remove("hide");
        });
    });
    
    btnClose.addEventListener("click", () => {
        modal.classList.add("hide");
    });
    
    modal.addEventListener("click", (e) => {
        if (e.target === modal) {
            modal.classList.add("hide");
        }
    });
}

// 🖼 Image Lightbox Fullscreen Modal Setup
function setupLightbox() {
    const modal = document.getElementById("lightbox-modal");
    const btnClose = document.getElementById("btn-close-lightbox");
    const lightboxImage = document.getElementById("lightbox-image");
    const lightboxPrompt = document.getElementById("lightbox-prompt");
    const btnDownload = document.getElementById("btn-download-lightbox");
    
    // Global function to open lightbox
    window.openLightbox = function(imgSrc, promptText) {
        lightboxImage.src = imgSrc;
        lightboxPrompt.textContent = promptText || "AI Chizgan premium san'at asari";
        btnDownload.href = imgSrc;
        modal.classList.remove("hide");
    };
    
    // Close lightbox
    btnClose.addEventListener("click", () => {
        modal.classList.add("hide");
    });
    
    modal.addEventListener("click", (e) => {
        if (e.target === modal) {
            modal.classList.add("hide");
        }
    });
    
    // Bind click on generated preview image
    const previewImg = document.getElementById("generated-image-preview");
    previewImg.addEventListener("click", () => {
        if (!previewImg.classList.contains("misty-blur") && previewImg.src) {
            const prompt = document.getElementById("prompt-input").value.trim();
            window.openLightbox(previewImg.src, prompt);
        }
    });
    
    // Bind click delegation for history items
    const historyContainer = document.getElementById("history-container");
    historyContainer.addEventListener("click", (e) => {
        const cardImg = e.target.closest(".history-card img");
        if (cardImg) {
            const card = cardImg.closest(".history-card");
            const prompt = card.querySelector(".history-prompt").textContent;
            window.openLightbox(cardImg.src, prompt);
        }
    });
    
    // Bind click on bento cards
    const bentoCards = document.querySelectorAll(".bento-card");
    bentoCards.forEach(card => {
        card.addEventListener("click", () => {
            const bgImg = window.getComputedStyle(card).backgroundImage;
            const matches = bgImg.match(/url\("?([^"]*)"?\)/);
            if (matches && matches[1]) {
                const prompt = card.querySelector(".card-prompt").textContent;
                window.openLightbox(matches[1], prompt);
            }
        });
    });
}
