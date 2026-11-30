(() => {
  "use strict";

  // ═══════════════════════════════════════════════
  //  State
  // ═══════════════════════════════════════════════
  const state = {
    fields: { customer: null, product: null, quantity: null, rate: null, delivery: null, total: null },
    missingField: null,
    followUpQuestion: null,
    kannadaSummary: null,
    email: { subject: "", body: "" },
    isComplete: false,
    hasActiveQuote: false,
    isListening: false,
    recognitionLang: "kn-IN",
  };

  // ═══════════════════════════════════════════════
  //  Element references
  // ═══════════════════════════════════════════════
  const $ = (id) => document.getElementById(id);
  const els = {
    // Nav
    historyBtn:        $("historyBtn"),
    historyPanel:      $("historyPanel"),
    historyOverlay:    $("historyOverlay"),
    closeHistoryBtn:   $("closeHistoryBtn"),
    clearHistoryBtn:   $("clearHistoryBtn"),
    historyList:       $("historyList"),
    historyEmpty:      $("historyEmpty"),
    speechLangStatus:  $("speechLangStatus"),
    // Owner / shop
    shopName:          $("shopName"),
    ownerName:         $("ownerName"),
    customerEmail:     $("customerEmail"),
    // Mic + input
    micButton:         $("micButton"),
    micLabel:          $("micLabel"),
    micStatus:         $("micStatus"),
    textInputForm:     $("textInputForm"),
    quoteInput:        $("quoteInput"),
    // Missing banner
    missingBanner:     $("missingBanner"),
    missingFieldBadge: $("missingFieldBadge"),
    missingQuestionText:$("missingQuestionText"),
    speakQuestionBtn:  $("speakQuestionBtn"),
    // Result card
    resultSection:     $("resultSection"),
    correctionNote:    $("correctionNote"),
    resetBtn:          $("resetBtn"),
    fieldCustomer:     $("fieldCustomer"),
    fieldProduct:      $("fieldProduct"),
    fieldQuantity:     $("fieldQuantity"),
    fieldRate:         $("fieldRate"),
    fieldDelivery:     $("fieldDelivery"),
    fieldTotal:        $("fieldTotal"),
    // Kannada summary
    summaryKnScript:   $("summaryKnScript"),
    summaryKnLatin:    $("summaryKnLatin"),
    speakSummaryBtn:   $("speakSummaryBtn"),
    // Correction
    correctionForm:    $("correctionForm"),
    correctionInput:   $("correctionInput"),
    correctionMicBtn:  $("correctionMicBtn"),
    // Editable email
    emailSubjectEdit:  $("emailSubjectEdit"),
    emailBodyEdit:     $("emailBodyEdit"),
    copyEmailBtn:      $("copyEmailBtn"),
    sendButton:        $("sendButton"),
    // Done
    doneCard:          $("doneCard"),
    proofDetails:      $("proofDetails"),
    newQuoteBtn:       $("newQuoteBtn"),
  };

  // ═══════════════════════════════════════════════
  //  Persist owner settings in localStorage
  // ═══════════════════════════════════════════════
  function loadOwnerSettings() {
    els.shopName.value  = localStorage.getItem("sv_shop_name")  || "";
    els.ownerName.value = localStorage.getItem("sv_owner_name") || "";
  }

  function saveOwnerSettings() {
    localStorage.setItem("sv_shop_name",  els.shopName.value.trim());
    localStorage.setItem("sv_owner_name", els.ownerName.value.trim());
  }

  loadOwnerSettings();
  els.shopName.addEventListener("change",  saveOwnerSettings);
  els.ownerName.addEventListener("change", saveOwnerSettings);

  // ═══════════════════════════════════════════════
  //  History (localStorage)
  // ═══════════════════════════════════════════════
  const HISTORY_KEY = "sv_history";
  const MAX_HISTORY = 20;

  function loadHistory() { return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]"); }
  function saveHistory(arr) { localStorage.setItem(HISTORY_KEY, JSON.stringify(arr.slice(0, MAX_HISTORY))); }

  function pushHistory(fields, emailSubject, shopName) {
    const history = loadHistory();
    history.unshift({
      id: Date.now(),
      time: new Date().toLocaleString("en-IN"),
      customer: fields.customer || "—",
      product:  fields.product  || "—",
      quantity: fields.quantity,
      total:    fields.total,
      delivery: fields.delivery || "—",
      subject:  emailSubject,
      shopName: shopName,
    });
    saveHistory(history);
    renderHistory();
  }

  function renderHistory() {
    const history = loadHistory();
    if (!history.length) {
      els.historyList.innerHTML = "";
      els.historyEmpty.classList.remove("hidden");
      return;
    }
    els.historyEmpty.classList.add("hidden");
    els.historyList.innerHTML = history
      .map(
        (h) => `
        <li class="history-item" title="Tap to load back">
          <div class="history-item-header">
            <span class="history-customer">${escape(h.customer)}</span>
            <span class="history-time">${escape(h.time)}</span>
          </div>
          <div class="history-detail">${escape(h.product)} × ${h.quantity ?? "?"}</div>
          <div class="history-total">
            Rs. ${h.total != null ? formatINR(h.total) : "—"}
            &nbsp;· Delivery: ${escape(h.delivery)}
          </div>
        </li>`
      )
      .join("");
  }

  function escape(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function formatINR(value) {
    if (value == null) return "[Pending]";
    const v = Math.floor(value);
    const s = String(v);
    if (s.length <= 3) return s;
    const last3 = s.slice(-3);
    const rest  = s.slice(0, -3);
    return rest.replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + last3;
  }

  // History panel toggle
  els.historyBtn.addEventListener("click", () => {
    renderHistory();
    els.historyPanel.classList.add("open");
    els.historyOverlay.classList.remove("hidden");
  });

  function closeHistory() {
    els.historyPanel.classList.remove("open");
    els.historyOverlay.classList.add("hidden");
  }

  els.closeHistoryBtn.addEventListener("click", closeHistory);
  els.historyOverlay.addEventListener("click", closeHistory);

  els.clearHistoryBtn.addEventListener("click", () => {
    localStorage.removeItem(HISTORY_KEY);
    renderHistory();
  });

  // ═══════════════════════════════════════════════
  //  Speech synthesis
  // ═══════════════════════════════════════════════
  let cachedVoices = [];
  if ("speechSynthesis" in window) {
    cachedVoices = window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => {
      cachedVoices = window.speechSynthesis.getVoices();
    };
  }

  function speakKannada(summaryObj) {
    if (!summaryObj || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const voices = cachedVoices.length ? cachedVoices : window.speechSynthesis.getVoices();
    const knVoice   = voices.find((v) => v.lang.toLowerCase().startsWith("kn"));
    const enInVoice = voices.find((v) => v.lang.toLowerCase().startsWith("en-in"));
    const utt = new SpeechSynthesisUtterance();
    if (knVoice) {
      utt.voice = knVoice;
      utt.lang  = "kn-IN";
      utt.text  = summaryObj.kn_script;
    } else {
      if (enInVoice) utt.voice = enInVoice;
      utt.lang = "en-IN";
      utt.text = summaryObj.kn_latin || summaryObj.en;
    }
    utt.rate = 0.95;
    window.speechSynthesis.speak(utt);
  }

  // ═══════════════════════════════════════════════
  //  API helpers
  // ═══════════════════════════════════════════════
  function getOwnerContext() {
    return {
      shop_name:      els.shopName.value.trim()  || "My Shop",
      owner_name:     els.ownerName.value.trim() || "",
      customer_email: els.customerEmail.value.trim() || "",
    };
  }

  async function postJson(url, payload) {
    const res  = await fetch(url, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      const msg = (data?.detail?.message) || "Request failed.";
      throw new Error(msg);
    }
    return data;
  }

  // ═══════════════════════════════════════════════
  //  Apply API response to UI
  // ═══════════════════════════════════════════════
  function applyApiResponse(data, shouldSpeak = true) {
    state.fields          = data.fields;
    state.missingField    = data.missing_field;
    state.followUpQuestion= data.follow_up_question;
    state.kannadaSummary  = data.kannada_summary;
    state.email           = data.email;
    state.isComplete      = Boolean(data.is_complete);
    state.hasActiveQuote  = true;

    els.doneCard.classList.add("hidden");
    els.resultSection.classList.remove("hidden");

    // Fill editable quotation fields
    els.fieldCustomer.value = data.fields.customer ?? "";
    els.fieldProduct.value  = data.fields.product  ?? "";
    els.fieldQuantity.value = data.fields.quantity  ?? "";
    els.fieldRate.value     = data.fields.rate      ?? "";
    els.fieldDelivery.value = data.fields.delivery  ?? "";
    els.fieldTotal.value    =
      data.fields.total != null
        ? `Rs. ${data.formatted_total}`
        : "Pending";

    // Highlight missing fields
    document.querySelectorAll("[data-field-wrap]").forEach((w) => {
      w.classList.toggle("is-missing", w.dataset.fieldWrap === data.missing_field);
    });

    // Correction note
    if (data.correction_note) {
      els.correctionNote.textContent = data.correction_note;
      els.correctionNote.classList.remove("hidden");
    } else {
      els.correctionNote.classList.add("hidden");
    }

    // Missing banner
    if (data.missing_field && data.follow_up_question) {
      els.missingBanner.classList.remove("hidden");
      els.missingFieldBadge.textContent = `Missing: ${data.missing_field}`;
      els.missingQuestionText.textContent =
        `${data.follow_up_question.kn_latin}  (${data.follow_up_question.en})`;
      els.micLabel.textContent = `Answer: ${data.missing_field}`;
    } else {
      els.missingBanner.classList.add("hidden");
      els.micLabel.textContent = 'Say a change or "Kalisi"';
    }

    // Kannada summary
    els.summaryKnScript.textContent = data.kannada_summary.kn_script;
    els.summaryKnLatin.textContent  = data.kannada_summary.kn_latin;

    // Fill EDITABLE email
    els.emailSubjectEdit.value = data.email.subject;
    els.emailBodyEdit.value    = data.email.body;

    els.sendButton.disabled = !state.isComplete;

    if (shouldSpeak) speakKannada(data.kannada_summary);
  }

  // ═══════════════════════════════════════════════
  //  Parse
  // ═══════════════════════════════════════════════
  async function handleParse(text) {
    const trimmed = text.trim();
    if (!trimmed) return;
    els.micStatus.textContent = "Parsing quotation…";
    try {
      const data = await postJson("/parse", { text: trimmed, ...getOwnerContext() });
      applyApiResponse(data, true);
      els.micStatus.textContent = data.is_complete
        ? 'Done! Edit email above or say "kalisi" to send.'
        : `Waiting for: ${data.missing_field}`;
    } catch (err) {
      els.micStatus.textContent = err.message;
    }
  }

  // ═══════════════════════════════════════════════
  //  Correct
  // ═══════════════════════════════════════════════
  async function handleCorrection(text) {
    const trimmed = text.trim();
    if (!trimmed) return;
    els.micStatus.textContent = "Applying correction…";
    try {
      const data = await postJson("/correct", {
        fields:          state.fields,
        correction_text: trimmed,
        target_field:    state.missingField,
        ...getOwnerContext(),
      });

      if (data.intent === "send") {
        if (data.is_complete) {
          await handleSend();
        } else {
          applyApiResponse(data, true);
          els.micStatus.textContent = `Please provide "${data.missing_field}" before sending.`;
        }
        return;
      }

      applyApiResponse(data, true);
      els.correctionInput.value = "";
      els.micStatus.textContent = data.correction_note || "Updated.";
    } catch (err) {
      els.micStatus.textContent = err.message;
    }
  }

  // ═══════════════════════════════════════════════
  //  Manual field edit — calls /render to recompute total
  //  but preserves the user's hand-edited email body
  // ═══════════════════════════════════════════════
  async function handleManualFieldEdit() {
    if (!state.hasActiveQuote) return;
    const edited = {
      customer: els.fieldCustomer.value.trim() || null,
      product:  els.fieldProduct.value.trim()  || null,
      quantity: els.fieldQuantity.value ? parseInt(els.fieldQuantity.value, 10) : null,
      rate:     els.fieldRate.value     ? parseFloat(els.fieldRate.value)       : null,
      delivery: els.fieldDelivery.value.trim() || null,
      total:    null,
    };
    // Keep any user edits in the email body textarea
    const bodyOverride = els.emailBodyEdit.value || null;
    try {
      const data = await postJson("/render", {
        fields: edited,
        email_body_override: bodyOverride,
        ...getOwnerContext(),
      });
      applyApiResponse(data, false);
    } catch (err) {
      els.micStatus.textContent = err.message;
    }
  }

  // ═══════════════════════════════════════════════
  //  Send
  // ═══════════════════════════════════════════════
  async function handleSend() {
    if (!state.isComplete) {
      els.micStatus.textContent = `Cannot send yet — "${state.missingField}" is missing.`;
      return;
    }
    try {
      const ctx = getOwnerContext();
      const result = await postJson("/send", {
        fields:        state.fields,
        email_subject: els.emailSubjectEdit.value.trim(),
        email_body:    els.emailBodyEdit.value.trim(),
        ...ctx,
      });

      // Save to history
      pushHistory(state.fields, result.proof.subject, ctx.shop_name);

      // Build proof card
      const p = result.proof;
      const rows = [
        ["Status",        result.status],
        ["Reference ID",  p.reference_id],
        ["Recipient",     p.recipient],
        ["Shop",          p.shop],
        ["Sent By",       p.sent_by],
        ["Subject",       p.subject],
        ["Total Amount",  p.total_amount],
        ["Delivery",      p.delivery],
        ["Sent At (UTC)", p.sent_at_utc],
        ["Channel",       p.channel],
      ];
      els.proofDetails.innerHTML = "";
      rows.forEach(([label, value]) => {
        const dt = document.createElement("dt");
        dt.textContent = label;
        const dd = document.createElement("dd");
        dd.textContent = value ?? "—";
        els.proofDetails.appendChild(dt);
        els.proofDetails.appendChild(dd);
      });

      els.resultSection.classList.add("hidden");
      els.missingBanner.classList.add("hidden");
      els.doneCard.classList.remove("hidden");
      els.micStatus.textContent = "Quotation sent! Mock proof generated.";
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    } catch (err) {
      els.micStatus.textContent = err.message;
    }
  }

  // ═══════════════════════════════════════════════
  //  Reset
  // ═══════════════════════════════════════════════
  function resetAll() {
    state.fields          = { customer: null, product: null, quantity: null, rate: null, delivery: null, total: null };
    state.missingField    = null;
    state.followUpQuestion= null;
    state.kannadaSummary  = null;
    state.isComplete      = false;
    state.hasActiveQuote  = false;

    els.quoteInput.value      = "";
    els.correctionInput.value = "";
    els.customerEmail.value   = "";
    els.emailSubjectEdit.value= "";
    els.emailBodyEdit.value   = "";
    els.resultSection.classList.add("hidden");
    els.missingBanner.classList.add("hidden");
    els.doneCard.classList.add("hidden");
    els.micLabel.textContent  = "Tap & Speak";
    els.micStatus.textContent = "Ready — tap mic or type below";
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }

  // ═══════════════════════════════════════════════
  //  Speech recognition
  // ═══════════════════════════════════════════════
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition || null;

  function startSpeechRecognition(mode, langOverride = null) {
    if (!SpeechRecognition) {
      els.micStatus.textContent = "Web Speech API not available here — please type below.";
      return;
    }
    if (state.isListening) return;

    const lang = langOverride || state.recognitionLang;
    const rec  = new SpeechRecognition();
    rec.lang             = lang;
    rec.interimResults   = false;
    rec.maxAlternatives  = 1;

    state.isListening = true;
    els.micButton.classList.add("listening");
    els.micButton.setAttribute("aria-pressed", "true");
    els.micStatus.textContent = `Listening (${lang})… speak now`;

    let fellBack = false;

    rec.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      if (mode === "parse") {
        els.quoteInput.value = transcript;
        handleParse(transcript);
      } else {
        els.correctionInput.value = transcript;
        handleCorrection(transcript);
      }
    };

    rec.onerror = (event) => {
      if ((event.error === "language-not-supported" || event.error === "service-not-allowed") && lang === "kn-IN") {
        fellBack = true;
        state.isListening = false;
        state.recognitionLang = "en-IN";
        els.speechLangStatus.textContent = "en-IN (fallback)";
        els.micStatus.textContent = "kn-IN unavailable, using en-IN…";
        startSpeechRecognition(mode, "en-IN");
        return;
      }
      els.micStatus.textContent = `Voice error (${event.error}). Please type.`;
    };

    rec.onend = () => {
      if (!fellBack) {
        state.isListening = false;
        els.micButton.classList.remove("listening");
        els.micButton.setAttribute("aria-pressed", "false");
      }
    };

    rec.start();
  }

  // ═══════════════════════════════════════════════
  //  Event listeners
  // ═══════════════════════════════════════════════
  els.micButton.addEventListener("click", () => {
    startSpeechRecognition(state.hasActiveQuote ? "correct" : "parse");
  });

  els.correctionMicBtn.addEventListener("click", () => {
    startSpeechRecognition("correct");
  });

  els.textInputForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = els.quoteInput.value.trim();
    if (!text) return;
    if (state.hasActiveQuote) {
      handleCorrection(text);
    } else {
      handleParse(text);
    }
  });

  els.correctionForm.addEventListener("submit", (e) => {
    e.preventDefault();
    handleCorrection(els.correctionInput.value);
  });

  document.querySelectorAll(".chip[data-sample]").forEach((chip) => {
    chip.addEventListener("click", () => {
      els.quoteInput.value = chip.dataset.sample;
      handleParse(chip.dataset.sample);
    });
  });

  [els.fieldCustomer, els.fieldProduct, els.fieldQuantity, els.fieldRate, els.fieldDelivery]
    .forEach((el) => el.addEventListener("change", handleManualFieldEdit));

  els.speakSummaryBtn.addEventListener("click",  () => speakKannada(state.kannadaSummary));
  els.speakQuestionBtn.addEventListener("click", () => speakKannada(state.followUpQuestion));

  els.copyEmailBtn.addEventListener("click", async () => {
    const full = `Subject: ${els.emailSubjectEdit.value}\n\n${els.emailBodyEdit.value}`;
    try {
      await navigator.clipboard.writeText(full);
      els.copyEmailBtn.textContent = "Copied!";
      setTimeout(() => { els.copyEmailBtn.textContent = "Copy"; }, 1600);
    } catch {
      els.micStatus.textContent = "Clipboard blocked by browser.";
    }
  });

  els.sendButton.addEventListener("click", handleSend);
  els.resetBtn.addEventListener("click", resetAll);
  els.newQuoteBtn.addEventListener("click", resetAll);

  // Render history on load
  renderHistory();
})();
