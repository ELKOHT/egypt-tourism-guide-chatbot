const PARTICLE_COUNT = 26;

(function () {
  "use strict";

  const THEME_STORAGE_KEY = "egypt_guide_theme";
  const MAX_CHARS = 300;
  const SVG_NS = "http://www.w3.org/2000/svg";

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let prefersReducedMotion = reducedMotionQuery.matches;
  if (typeof reducedMotionQuery.addEventListener === "function") {
    reducedMotionQuery.addEventListener("change", function (e) {
      prefersReducedMotion = e.matches;
      renderParticles();
    });
  }

  // DOM references
  const rootEl = document.documentElement;
  const goldParticlesEl = document.getElementById("goldParticles");
  const chatMessages = document.getElementById("chatMessages");
  const chatForm = document.getElementById("chatForm");
  const inputFrame = document.getElementById("inputFrame");
  const messageInput = document.getElementById("messageInput");
  const charCounter = document.getElementById("charCounter");
  const sendButton = document.getElementById("sendButton");
  const suggestionsBar = document.getElementById("suggestionsBar");
  const scrollBottomBtn = document.getElementById("scrollBottomBtn");
  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const clearChatBtn = document.getElementById("clearChatBtn");
  const clearChatLabel = document.getElementById("clearChatLabel");
  const destinationCards = document.querySelectorAll(".dest-card");

  // App state
  let isWaiting = false;
  let lastSenderRole = null;
  let clearConfirmTimer = null;
  let clearFadeTimer = null;
  let typingTimer = null;
  let activeAbortController = null;
  let activeTypingRow = null;
  let chatSessionId = 0;

  // Contextual follow-up suggestion chips (4 per state)
  const SUGGESTIONS_BY_INTENT = {
    default: [
      "When do the Pyramids open?",
      "Best time to visit Egypt?",
      "What Egyptian food should I try?",
      "Do I need a visa for Egypt?",
    ],
    pyramids_giza: [
      "How much do Pyramids tickets cost?",
      "What are the Pyramids opening hours?",
      "Tell me about the Grand Egyptian Museum",
      "Common safety tips around the Pyramids",
    ],
    cairo_museums: [
      "Tell me about the Pyramids of Giza",
      "What are museum opening hours?",
      "What else should I see in Cairo?",
      "How do I get around Cairo?",
    ],
    luxor_attractions: [
      "Should I take a Nile cruise?",
      "What should I see in Aswan?",
      "When do temples in Luxor open?",
      "Is summer too hot in Luxor?",
    ],
    aswan_attractions: [
      "How long is a Nile cruise?",
      "What is there to see in Luxor?",
      "How do I travel from Cairo to Aswan?",
      "Best months to visit Aswan?",
    ],
    ticket_prices: [
      "What are the Pyramids opening hours?",
      "Should I carry cash or credit cards?",
      "Is there a student discount?",
      "Suggest a 7-day Egypt itinerary",
    ],
    opening_hours: [
      "How much do tickets cost in Egypt?",
      "When is the best time to visit Egypt?",
      "What museums should I visit in Cairo?",
      "How do I get around Cairo?",
    ],
    best_time_to_visit: [
      "Suggest a 7-day Egypt itinerary",
      "What should I pack and wear?",
      "Where are the best Red Sea beaches?",
      "Should I take a Nile cruise?",
    ],
    egyptian_food: [
      "What safety tips should I know?",
      "What currency is used in Egypt?",
      "Top things to do in Cairo?",
      "Useful Arabic phrases to learn",
    ],
    safety_tips: [
      "What currency is used in Egypt?",
      "How do I get around Cairo?",
      "Useful Arabic phrases to learn",
      "What Egyptian food should I try?",
    ],
    visa_entry: [
      "How do I get from Cairo Airport?",
      "What currency is used in Egypt?",
      "Suggest a 7-day Egypt itinerary",
      "Is Egypt safe for tourists?",
    ],
    fallback: [
      "Tell me about the Pyramids of Giza",
      "What is there to see in Luxor?",
      "How much do tickets cost in Egypt?",
      "Is Egypt safe for tourists?",
    ],
  };

  /* =========================================================
     Theme Persistence (localStorage wrapped in try/catch)
     ========================================================= */
  function loadSavedTheme() {
    try {
      const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
      if (saved === "light" || saved === "dark") {
        applyTheme(saved, false);
        return;
      }
    } catch (_) {
      // Ignore storage access errors in private/restricted browsers
    }
    applyTheme("dark", false);
  }

  function applyTheme(theme, persist) {
    rootEl.setAttribute("data-theme", theme);
    themeToggleBtn.setAttribute(
      "aria-label",
      theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
    );
    if (persist) {
      try {
        window.localStorage.setItem(THEME_STORAGE_KEY, theme);
      } catch (_) {
        // Ignore storage write errors
      }
    }
  }

  /* =========================================================
     Gold Dust Particles (driven by PARTICLE_COUNT)
     ========================================================= */
  function renderParticles() {
    if (!goldParticlesEl) return;
    while (goldParticlesEl.firstChild) {
      goldParticlesEl.removeChild(goldParticlesEl.firstChild);
    }
    if (prefersReducedMotion || PARTICLE_COUNT <= 0) return;

    const frag = document.createDocumentFragment();
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const dot = document.createElement("span");
      dot.className = "gold-particle";
      const size = 2 + (i % 3);
      dot.style.width = size + "px";
      dot.style.height = size + "px";
      dot.style.left = ((i * 37 + 7) % 96) + "%";
      dot.style.top = ((i * 53 + 14) % 90) + "%";
      dot.style.animationDuration = (9 + (i % 7) * 2) + "s";
      dot.style.animationDelay = "-" + ((i * 1.7) % 12).toFixed(1) + "s";
      frag.appendChild(dot);
    }
    goldParticlesEl.appendChild(frag);
  }

  /* =========================================================
     Parallax, Magnetic Buttons & Click Ripples (transform/opacity)
     ========================================================= */
  function initParallax() {
    if (prefersReducedMotion || window.matchMedia("(pointer: coarse)").matches) return;
    let rafId = null;
    let targetX = 0;
    let targetY = 0;

    window.addEventListener("mousemove", function (e) {
      if (prefersReducedMotion) return;
      targetX = (e.clientX / window.innerWidth - 0.5) * 2;
      targetY = (e.clientY / window.innerHeight - 0.5) * 2;
      if (rafId !== null) return;
      rafId = window.requestAnimationFrame(function () {
        rootEl.style.setProperty("--parallax-x", (-targetX * 10).toFixed(2) + "px");
        rootEl.style.setProperty("--parallax-y", (-targetY * 8).toFixed(2) + "px");
        rootEl.style.setProperty("--card-parallax-x", (targetX * 3.5).toFixed(2) + "px");
        rootEl.style.setProperty("--card-parallax-y", (targetY * 2.5).toFixed(2) + "px");
        rafId = null;
      });
    });
  }

  function attachMagnetic(el) {
    el.addEventListener("mousemove", function (e) {
      if (prefersReducedMotion || el.disabled) return;
      const rect = el.getBoundingClientRect();
      const dx = ((e.clientX - rect.left) / rect.width - 0.5) * 6;
      const dy = ((e.clientY - rect.top) / rect.height - 0.5) * 4;
      el.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
    });
    el.addEventListener("mouseleave", function () {
      el.style.transform = "";
    });
  }

  function spawnRipple(target, clientX, clientY) {
    if (prefersReducedMotion) return;
    const rect = target.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height);
    const circle = document.createElement("span");
    circle.className = "ripple-circle";
    circle.style.width = size + "px";
    circle.style.height = size + "px";
    const x = (clientX || rect.left + rect.width / 2) - rect.left - size / 2;
    const y = (clientY || rect.top + rect.height / 2) - rect.top - size / 2;
    circle.style.left = x + "px";
    circle.style.top = y + "px";
    target.appendChild(circle);
    circle.addEventListener("animationend", function () {
      circle.remove();
    });
  }

  /* =========================================================
     Helpers: Timestamps, SVG Badges, Ticks, Scrolling
     ========================================================= */
  function formatTime(date) {
    return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }

  function createBadge(role) {
    const badge = document.createElement("div");
    badge.className = "msg-badge";
    badge.setAttribute("aria-hidden", "true");

    if (role === "bot" || role === "error") {
      badge.textContent = "EG";
    } else {
      const svg = document.createElementNS(SVG_NS, "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("class", "line-icon");

      const head = document.createElementNS(SVG_NS, "circle");
      head.setAttribute("cx", "12");
      head.setAttribute("cy", "8");
      head.setAttribute("r", "4");

      const body = document.createElementNS(SVG_NS, "path");
      body.setAttribute("d", "M5 20a7 7 0 0 1 14 0");

      svg.appendChild(head);
      svg.appendChild(body);
      badge.appendChild(svg);
    }
    return badge;
  }

  function createUserTicks() {
    const span = document.createElement("span");
    span.className = "msg-ticks sent";
    span.setAttribute("aria-label", "Message sent");

    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 20 14");
    svg.setAttribute("class", "tick-svg");
    svg.setAttribute("aria-hidden", "true");

    const p1 = document.createElementNS(SVG_NS, "path");
    p1.setAttribute("d", "M1.5 7.5L5.2 11.2L12.5 3");

    const p2 = document.createElementNS(SVG_NS, "path");
    p2.setAttribute("class", "tick-second");
    p2.setAttribute("d", "M7 7.5L10.7 11.2L18 3");

    svg.appendChild(p1);
    svg.appendChild(p2);
    span.appendChild(svg);
    return span;
  }

  function isNearBottom() {
    return chatMessages.scrollHeight - chatMessages.scrollTop - chatMessages.clientHeight < 70;
  }

  function scrollToBottom(force) {
    if (force || isNearBottom()) {
      chatMessages.scrollTop = chatMessages.scrollHeight;
    }
    updateScrollButtonVisibility();
  }

  function updateScrollButtonVisibility() {
    const show = chatMessages.scrollHeight - chatMessages.scrollTop - chatMessages.clientHeight > 120;
    scrollBottomBtn.classList.toggle("visible", show);
  }

  /* =========================================================
     Message Builders (Strict textContent — zero innerHTML)
     ========================================================= */
  function appendUserMessage(text) {
    const row = document.createElement("div");
    row.className = "message-row user" + (lastSenderRole === "user" ? " grouped" : "");
    lastSenderRole = "user";

    const stack = document.createElement("div");
    stack.className = "bubble-stack";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble user-bubble";
    bubble.textContent = text;

    const meta = document.createElement("div");
    meta.className = "msg-meta";

    const time = document.createElement("span");
    time.textContent = formatTime(new Date());

    const ticks = createUserTicks();
    meta.appendChild(time);
    meta.appendChild(ticks);

    stack.appendChild(bubble);
    stack.appendChild(meta);

    row.appendChild(stack);
    row.appendChild(createBadge("user"));

    chatMessages.appendChild(row);
    scrollToBottom(true);

    // Animate sent -> delivered
    window.setTimeout(function () {
      if (ticks.isConnected && !ticks.classList.contains("read")) {
        ticks.classList.remove("sent");
        ticks.classList.add("delivered");
        ticks.setAttribute("aria-label", "Message delivered");
      }
    }, 180);

    return ticks;
  }

  function createTypingIndicator() {
    const row = document.createElement("div");
    row.className = "message-row bot typing-row";
    row.setAttribute("aria-label", "Guide is typing");

    const stack = document.createElement("div");
    stack.className = "bubble-stack";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble bot-bubble";

    const head = document.createElement("div");
    head.className = "typing-head";

    const label = document.createElement("span");
    label.textContent = "Guide is typing";

    const dots = document.createElement("span");
    dots.className = "wave-dots";
    dots.setAttribute("aria-hidden", "true");
    for (let i = 0; i < 3; i++) {
      const dot = document.createElement("span");
      dot.className = "wave-dot";
      dots.appendChild(dot);
    }

    head.appendChild(label);
    head.appendChild(dots);

    const skel = document.createElement("div");
    skel.className = "skeleton-lines";
    skel.setAttribute("aria-hidden", "true");
    const bar1 = document.createElement("div");
    bar1.className = "skeleton-bar";
    const bar2 = document.createElement("div");
    bar2.className = "skeleton-bar short";
    skel.appendChild(bar1);
    skel.appendChild(bar2);

    bubble.appendChild(head);
    bubble.appendChild(skel);
    stack.appendChild(bubble);

    row.appendChild(createBadge("bot"));
    row.appendChild(stack);
    chatMessages.appendChild(row);
    scrollToBottom(true);

    return row;
  }

  function streamWords(bubbleEl, fullText, sessionId, onComplete) {
    if (sessionId !== chatSessionId || !bubbleEl.isConnected) return;
    if (prefersReducedMotion) {
      bubbleEl.textContent = fullText;
      scrollToBottom(false);
      onComplete();
      return;
    }

    const words = fullText.split(/(\s+)/);
    let idx = 0;
    bubbleEl.textContent = "";

    function step() {
      if (sessionId !== chatSessionId || !bubbleEl.isConnected) {
        typingTimer = null;
        return;
      }
      const chunk = words.slice(idx, idx + 2).join("");
      bubbleEl.textContent += chunk;
      idx += 2;
      scrollToBottom(false);

      if (idx < words.length) {
        typingTimer = window.setTimeout(step, 26);
      } else {
        typingTimer = null;
        onComplete();
      }
    }
    step();
  }

  function appendBotMessage(replyText, intent, confidence, isWelcome, sessionId) {
    if (typeof sessionId === "number" && sessionId !== chatSessionId) return;
    const row = document.createElement("div");
    row.className = "message-row bot" + (lastSenderRole === "bot" ? " grouped" : "");
    lastSenderRole = "bot";

    const stack = document.createElement("div");
    stack.className = "bubble-stack";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble bot-bubble";

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const time = document.createElement("span");
    time.textContent = formatTime(new Date());
    meta.appendChild(time);

    stack.appendChild(bubble);
    stack.appendChild(meta);

    let fillEl = null;
    if (!isWelcome && typeof intent === "string" && typeof confidence === "number") {
      const intentRow = document.createElement("div");
      intentRow.className = "intent-meta";

      const intentLabel = document.createElement("span");
      const pct = Math.round(confidence * 100);
      intentLabel.textContent = `Intent: ${intent} · ${pct}%`;

      const track = document.createElement("div");
      track.className = "confidence-track";
      track.setAttribute("aria-hidden", "true");

      fillEl = document.createElement("div");
      fillEl.className = "confidence-fill";

      track.appendChild(fillEl);
      intentRow.appendChild(intentLabel);
      intentRow.appendChild(track);
      stack.appendChild(intentRow);
    }

    row.appendChild(createBadge("bot"));
    row.appendChild(stack);
    chatMessages.appendChild(row);
    scrollToBottom(true);

    const clampedConfidence =
      typeof confidence === "number" ? Math.max(0, Math.min(1, confidence)) : 0;

    if (isWelcome) {
      bubble.textContent = replyText;
      return;
    }

    streamWords(bubble, replyText, sessionId, function () {
      if (typeof sessionId === "number" && sessionId !== chatSessionId) return;
      if (fillEl) {
        window.requestAnimationFrame(function () {
          fillEl.style.transform = `scaleX(${clampedConfidence.toFixed(3)})`;
        });
      }
    });
  }

  function appendErrorBubble(failedQuestion) {
    const row = document.createElement("div");
    row.className = "message-row bot" + (lastSenderRole === "error" ? " grouped" : "");
    lastSenderRole = "error";

    const stack = document.createElement("div");
    stack.className = "bubble-stack";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble error-bubble";

    const msg = document.createElement("span");
    msg.textContent = "Unable to reach the Egypt Tourism Guide server right now.";

    const retryBtn = document.createElement("button");
    retryBtn.type = "button";
    retryBtn.className = "retry-btn";
    retryBtn.setAttribute("aria-label", "Retry sending last message");

    const icon = document.createElementNS(SVG_NS, "svg");
    icon.setAttribute("viewBox", "0 0 24 24");
    icon.setAttribute("class", "line-icon");
    icon.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", "M23 4v6h-6M1 20v-6h6M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15");
    icon.appendChild(path);

    const label = document.createElement("span");
    label.textContent = "Retry";

    retryBtn.appendChild(icon);
    retryBtn.appendChild(label);
    retryBtn.addEventListener("click", function (e) {
      spawnRipple(retryBtn, e.clientX, e.clientY);
      row.remove();
      sendQuestion(failedQuestion, true);
    });

    bubble.appendChild(msg);
    bubble.appendChild(retryBtn);

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const time = document.createElement("span");
    time.textContent = formatTime(new Date());
    meta.appendChild(time);

    stack.appendChild(bubble);
    stack.appendChild(meta);

    row.appendChild(createBadge("error"));
    row.appendChild(stack);
    chatMessages.appendChild(row);
    scrollToBottom(true);
  }

  /* =========================================================
     Suggestion Chips
     ========================================================= */
  function renderSuggestions(intentKey) {
    const chips = SUGGESTIONS_BY_INTENT[intentKey] || SUGGESTIONS_BY_INTENT.default;
    while (suggestionsBar.firstChild) {
      suggestionsBar.removeChild(suggestionsBar.firstChild);
    }

    chips.slice(0, 4).forEach(function (questionText, index) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "suggestion-chip";
      btn.textContent = questionText;
      btn.style.animationDelay = (index * 65) + "ms";
      btn.addEventListener("click", function (e) {
        spawnRipple(btn, e.clientX, e.clientY);
        sendQuestion(questionText, false);
      });
      suggestionsBar.appendChild(btn);
    });
  }

  /* =========================================================
     Send Flow & API Integration (/chat)
     ========================================================= */
  function updateComposerState() {
    const len = messageInput.value.length;
    charCounter.textContent = `${len}/${MAX_CHARS}`;
    charCounter.classList.toggle("near-limit", len >= 260);
    const hasText = messageInput.value.trim().length > 0;
    sendButton.disabled = isWaiting || !hasText;
    sendButton.classList.toggle("ready", !isWaiting && hasText);
  }

  function delay(ms) {
    return new Promise(function (resolve) {
      window.setTimeout(resolve, ms);
    });
  }

  async function sendQuestion(rawText, isRetry) {
    const trimmed = rawText.trim().slice(0, MAX_CHARS);
    if (!trimmed || isWaiting) return;

    if (clearFadeTimer) {
      window.clearTimeout(clearFadeTimer);
      clearFadeTimer = null;
      resetMessagesToWelcome();
    }

    const requestSessionId = chatSessionId;
    isWaiting = true;
    sendButton.classList.add("sending");
    updateComposerState();

    let ticksEl = null;
    if (!isRetry) {
      ticksEl = appendUserMessage(trimmed);
      messageInput.value = "";
      updateComposerState();
    }

    const typingRow = createTypingIndicator();
    activeTypingRow = typingRow;
    const minTypingDelay = prefersReducedMotion ? 0 : 750;

    const controller = new AbortController();
    activeAbortController = controller;

    try {
      const fetchPromise = fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: trimmed }),
        signal: controller.signal,
      }).then(async function (res) {
        const data = await res.json();
        return { ok: res.ok, data: data };
      });

      const results = await Promise.all([fetchPromise, delay(minTypingDelay)]);
      if (requestSessionId !== chatSessionId) return;

      const responseObj = results[0];
      if (activeAbortController === controller) {
        activeAbortController = null;
      }
      if (activeTypingRow === typingRow) {
        activeTypingRow = null;
      }
      typingRow.remove();

      if (ticksEl && ticksEl.isConnected) {
        ticksEl.classList.remove("sent", "delivered");
        ticksEl.classList.add("read");
        ticksEl.setAttribute("aria-label", "Message read");
      }

      if (responseObj.ok && responseObj.data && responseObj.data.reply) {
        const intent = responseObj.data.intent || "fallback";
        const confidence =
          typeof responseObj.data.confidence === "number" ? responseObj.data.confidence : 0;
        appendBotMessage(responseObj.data.reply, intent, confidence, false, requestSessionId);
        renderSuggestions(intent);
      } else {
        appendErrorBubble(trimmed);
      }
    } catch (err) {
      if (requestSessionId !== chatSessionId || (err && err.name === "AbortError")) {
        return;
      }
      if (activeTypingRow === typingRow) {
        activeTypingRow = null;
      }
      typingRow.remove();
      appendErrorBubble(trimmed);
    } finally {
      if (requestSessionId === chatSessionId) {
        if (activeAbortController === controller) {
          activeAbortController = null;
        }
        isWaiting = false;
        sendButton.classList.remove("sending");
        updateComposerState();
        messageInput.focus();
      }
    }
  }

  /* =========================================================
     Welcome & Clear Chat with Confirm Animation
     ========================================================= */
  function showWelcomeMessage() {
    lastSenderRole = null;
    appendBotMessage(
      "Welcome to the Egypt Tourism Guide. Ask me about the Pyramids of Giza, Luxor temples, Aswan, museums, ticket prices, opening hours, Egyptian cuisine, visas, or travel safety.",
      null,
      null,
      true,
      chatSessionId
    );
    renderSuggestions("default");
  }

  function resetMessagesToWelcome() {
    while (chatMessages.firstChild) {
      chatMessages.removeChild(chatMessages.firstChild);
    }
    chatMessages.classList.remove("clearing");
    showWelcomeMessage();
    updateScrollButtonVisibility();
  }

  function resetClearConfirm() {
    clearChatBtn.classList.remove("confirming");
    clearChatLabel.textContent = "Clear";
    clearChatBtn.setAttribute("aria-label", "Clear chat history");
    if (clearConfirmTimer) {
      window.clearTimeout(clearConfirmTimer);
      clearConfirmTimer = null;
    }
  }

  function handleClearClick(e) {
    spawnRipple(clearChatBtn, e.clientX, e.clientY);

    if (!clearChatBtn.classList.contains("confirming")) {
      clearChatBtn.classList.add("confirming");
      clearChatLabel.textContent = "Confirm?";
      clearChatBtn.setAttribute("aria-label", "Click again to confirm clearing chat");
      clearConfirmTimer = window.setTimeout(resetClearConfirm, 3000);
      return;
    }

    resetClearConfirm();
    chatSessionId += 1;

    if (activeAbortController) {
      activeAbortController.abort();
      activeAbortController = null;
    }
    if (typingTimer) {
      window.clearTimeout(typingTimer);
      typingTimer = null;
    }
    if (activeTypingRow) {
      activeTypingRow.remove();
      activeTypingRow = null;
    }
    if (clearFadeTimer) {
      window.clearTimeout(clearFadeTimer);
      clearFadeTimer = null;
    }

    isWaiting = false;
    sendButton.classList.remove("sending");
    updateComposerState();

    chatMessages.classList.add("clearing");
    clearFadeTimer = window.setTimeout(function () {
      clearFadeTimer = null;
      resetMessagesToWelcome();
      messageInput.focus();
    }, prefersReducedMotion ? 0 : 180);
  }

  /* =========================================================
     Event Bindings & Init
     ========================================================= */
  chatForm.addEventListener("submit", function (e) {
    e.preventDefault();
    spawnRipple(sendButton);
    sendQuestion(messageInput.value, false);
  });

  messageInput.addEventListener("input", updateComposerState);
  messageInput.addEventListener("focus", function () {
    inputFrame.classList.add("focused");
  });
  messageInput.addEventListener("blur", function () {
    inputFrame.classList.remove("focused");
  });

  chatMessages.addEventListener("scroll", updateScrollButtonVisibility);
  scrollBottomBtn.addEventListener("click", function () {
    scrollToBottom(true);
  });

  themeToggleBtn.addEventListener("click", function (e) {
    spawnRipple(themeToggleBtn, e.clientX, e.clientY);
    const nextTheme = rootEl.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(nextTheme, true);
  });

  clearChatBtn.addEventListener("click", handleClearClick);

  destinationCards.forEach(function (card) {
    card.addEventListener("click", function (e) {
      spawnRipple(card, e.clientX, e.clientY);
      const question = card.getAttribute("data-question");
      if (question) {
        sendQuestion(question, false);
      }
    });
  });

  document.querySelectorAll(".magnetic-btn").forEach(attachMagnetic);

  // Initialize
  loadSavedTheme();
  renderParticles();
  initParallax();
  showWelcomeMessage();
  updateComposerState();
  messageInput.focus();
})();
