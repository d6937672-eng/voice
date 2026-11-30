# Shop Voice 🎙️

> Voice-first quotation prototype for small shop owners in India — speak in Kannada + English, get a formal English email quotation instantly.

**Hackathon prototype** — no database, no login, no API keys required.

---

## ✨ What's New (v2)
- **Shop name + owner name** save automatically in browser — appear in email signature
- **Customer email field** — where the quotation will be sent
- **Fully editable email** — edit the subject and body before sending
- **Quotation history** — every sent quote is saved in the browser (no server needed)
- **New mic UI** — classic microphone with animated sound waves, centered
- **3-color theme** — white, light pink, and black (clean and professional)
- **Parser bugfix** — delivery `tomorrow` and similar words now parse correctly

---

## 🚀 Run with Docker (Recommended — zero setup)

```bash
git clone <your-github-repo-url>
cd shop-voice
docker compose up --build
```

Then open **http://localhost:8000** in Chrome or Edge (for mic support).

> 💡 For judges: the typed text box works in every browser. Voice (mic button) works best in Chrome/Edge over `http://localhost`.

---

## 🧪 Run Tests

```bash
docker compose run --rm shop-voice python -m pytest -v
```

---

## 🖥️ Run Locally (Without Docker)

Requires Python 3.11+.

```bash
# 1. Clone
git clone <your-github-repo-url>
cd shop-voice

# 2. Install
pip install -r requirements.txt

# 3. Start
uvicorn backend.main:app --reload --port 8000
```

Then open **http://localhost:8000**

---

## 🗺️ Core Flow

1. **Enter your shop name + name** in the top strip (auto-saved).
2. **Speak or type** your quotation in Kannada + English:
   > `Sharma avarige 20 purifier quotation kalisbeku, rate 8,500, delivery next week.`
3. If a field is **missing** (e.g. rate), only that question is asked — no guessing.
4. See the **editable quotation card** and **editable email preview** — change any field or the email text.
5. Browser **reads summary aloud in Kannada**: `... ಕಳಿಸಲಿ?`
6. Voice/type a **correction** like `delivery Friday-ge change maadi`.
7. Say or click **"Kalisi"** → see the green **Done card** with mock-send proof.
8. All sent quotations appear in the **History sidebar** (browser localStorage).

---

## 📂 File Guide

| File | Lines | What it does |
|------|-------|--------------|
| `backend/parser.py` | 550 | Rule-based Kanglish + Kannada Unicode parser — no ML, no API |
| `backend/email_template.py` | 140 | INR formatter, formal email template, Kannada summary builder |
| `backend/main.py` | 185 | FastAPI server — `/parse`, `/correct`, `/render`, `/send`, `/health` |
| `frontend/index.html` | 200 | Single-page UI — mic, fields, editable email, history panel |
| `frontend/styles.css` | 490 | White / light pink / black theme, responsive, mobile-ready |
| `frontend/app.js` | 450 | Speech API (kn-IN → en-IN fallback), synthesis, localStorage history |
| `tests/test_parser.py` | 193 | 12 tests — 10 Kanglish/Kannada sentences + correction + email |
| `Dockerfile` | 18 | Python 3.12-slim container |
| `docker-compose.yml` | 14 | One-command startup with health check |

---

## 🔈 Language Support

- **Input:** Kannada script (ಕನ್ನಡ), Kanglish (Kannada in English letters), or English
- **Speech recognition:** `kn-IN` with automatic fallback to `en-IN`
- **Speech output:** Kannada script voice (if `kn` voice installed) or Kanglish read aloud
- **Email output:** Always formal English

---

## 📌 Stack

- **Backend:** FastAPI + Pydantic + Uvicorn
- **Frontend:** Plain HTML / CSS / JavaScript — no framework
- **Speech:** Browser Web Speech API (SpeechRecognition + speechSynthesis)
- **Storage:** Browser `localStorage` only (no database, no server storage)
- **Container:** Docker + Docker Compose
