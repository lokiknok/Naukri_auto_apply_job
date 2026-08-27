# 🤖 Naukri Automation Control Center

A modern, intelligent automation suite and real-time dark dashboard for applying to jobs on **Naukri.com**. Built with **Python**, **Selenium**, **Flask**, and **Tailwind CSS**, featuring dynamic recruiter questionnaire auto-filling, external application routing, live progress tracking, and instant **Telegram alerts**.

---

## 🖥️ User Interface Overview

```text
┌──────────────────────────────────────────────────────────────────────────┐
│  🤖 Naukri Job Automation Control Center                        ● Ready  │
├───────────────┬──────────────────────────────────────────────────────────┤
│               │   Job Search                                             │
│  📊 Dashboard │   🔍 Keyword: [ Python ]    Target Role: [ Python Dev ]  │
│               │   📄 Pages:   [ 2      ]    Location:    [ Chennai    ]  │
│  👤 Profile   │                                                          │
│               │                    [ 🚀 START AUTOMATION ]               │
│  🔔 Telegram  ├──────────────────────────────────────────────────────────┤
│               │   LIVE STATUS                                            │
│  ⚙️ Settings   │   🔎 Scanned      ✅ Applied      🔗 External    ⚠️ Manual│
│               │       42              18              12             4   │
│  📑 Reports   ├──────────────────────────────────────────────────────────┤
│               │   LIVE ACTIVITY                                          │
│               │   ✅ Python Developer     TCS             Auto Applied   │
│               │   🔗 Backend Engineer     Infosys         External Site  │
│               │   ⚠️ Full Stack Dev       Zoho            Manual Action  │
└───────────────┴──────────────────────────────────────────────────────────┘
```

---

## 🌟 Key Features

- **🎨 Modern Dark Control Center UI:**
  - Sleek glassmorphism aesthetic with glowing green status indicators (`● Ready`, `● Running`, `● Completed`).
  - Real-time animated progress bar showing the exact role, company, and percentage scanned.
  - Live activity feed showing categorized applications with direct links.
  - Controls to **[ ⏸ PAUSE ]**, **[ 🔄 RESUME ]**, and **[ ⛔ STOP ]** automation on the fly.

- **⚡ Intelligent Dynamic Questionnaire Handler:**
  - **Profile Update Bypass:** Automatically clicks *"Apply without updating"*, *"Skip & Apply"*, or *"Proceed anyway"*.
  - **Chatbot Chip Auto-selection:** Selects quick reply chips (*"Yes"*, *"Immediate"*, *"0-15 Days"*, etc.).
  - **Smart Form Auto-fill:** Detects context (CTC, experience, notice period, location, phone, email) and populates values from your candidate profile.
  - **Radio & Dropdown Resolution:** Answers recruiter questions affirmatively to pass pre-screening filters.

- **🔍 True Application Verification:**
  - Never falsely reports an application as submitted. It actively confirms success indicators on Naukri before triggering alerts.
  - If a job contains complex subjective questions or required custom attachments, it flags it as `⚠️ POPUP REQUIRES MANUAL ACTION` with the direct link so you never miss an opportunity.

- **🔔 Instant Telegram Dispatcher:**
  - **✅ Auto-Applied:** Instant notification for completed applications.
  - **🔗 External Apply:** Sends link for jobs that require company portal redirects (Workday, Greenhouse, etc.).
  - **⚠️ Action Required:** Sends direct alert when custom recruiter input is needed.
  - **📊 Document Upload:** Sends full CSV reports directly to your Telegram chat.

- **📑 Triple CSV Reporting:**
  - `naukri_auto_applied_report.csv` — Completed direct applications.
  - `naukri_external_apply_report.csv` — External career website leads.
  - `naukri_manual_action_report.csv` — Questionnaires requiring human touch.

---

## 📁 Project Structure

```
d:\Python life Ai\naukri\
├── app.py                      # Flask web server & REST API controller
├── automation_engine.py        # Thread-safe Selenium engine with pause/stop & callbacks
├── config.json                 # Credentials, Telegram tokens, and candidate profile
├── naukri_auto_apply.py        # Standalone CLI version of the automation script
├── requirements.txt            # Python dependencies
├── templates/
│   └── index.html              # Dark Dashboard web frontend
└── README.md                   # Project documentation
```

---

## 🚀 Quick Start Guide

### 1. Prerequisites
Ensure you have **Python 3.8+** and Google Chrome installed.

Install the required Python packages:
```bash
pip install -r requirements.txt
```
*(Or manually install: `pip install selenium flask requests`)*

---

### 2. Launch the Web Control Center (Recommended)

Start the local server:
```powershell
py app.py
```
- The dashboard automatically opens in your browser at: **`http://127.0.0.1:5000`**
- From the UI, you can:
  1. Click **Candidate Profile** to update your details and click `[ 💾 SAVE PROFILE ]`.
  2. Click **Telegram Alerts** and click `[ Test Telegram ]` to verify bot connectivity.
  3. Enter your search keyword and click **`[ 🚀 START AUTOMATION ]`**.

---

### 3. Run via Command Line (CLI Mode)

If you prefer running directly in the terminal without the web interface:
```powershell
py naukri_auto_apply.py
```

---

## ⚙️ Configuration (`config.json`)

All credentials, search criteria, and candidate answers are stored in `config.json`:

```json
{
  "naukri_email": "your_email@gmail.com",
  "naukri_password": "your_password",
  "telegram_bot_token": "YOUR_TELEGRAM_BOT_TOKEN",
  "telegram_chat_id": "YOUR_TELEGRAM_CHAT_ID",
  "headless_mode": false,
  "search_keyword": "python",
  "target_role": "Python Developer",
  "pages_to_search": 2,
  "location": "Chennai",
  "candidate_profile": {
    "full_name": "Lohith",
    "email": "your_email@gmail.com",
    "phone": "9876543210",
    "experience": "0",
    "notice_period": "0",
    "current_ctc": "0",
    "expected_ctc": "8",
    "city": "Tiruppur"
  }
}
```

> **Tip:** You can edit these settings directly inside the **Settings**, **Profile**, and **Telegram** tabs of the Web Control Center.

---

## 🔔 Setting Up Telegram Alerts

1. Open Telegram and search for **`@BotFather`**.
2. Send `/newbot` and follow the prompts to get your **Bot Token**.
3. Search for **`@userinfobot`** to find your numeric **Chat ID**.
4. Enter both into the Telegram tab of the dashboard and click **`Test Telegram`**.

---

## 🛡️ Anti-Detection & Troubleshooting

- **Google Chrome / Captcha:** If Naukri requests an OTP or Captcha during initial login, the script pauses and allows you to complete verification in the browser window before proceeding.
- **Headless Mode:** In `config.json` (or the Settings tab), toggle `"headless_mode": true` to run Chrome silently in the background once you have logged in.
- **Lazy Loading:** The engine automatically scrolls to force Naukri's dynamic client-side DOM to hydrate all job cards.

---

## 📄 License & Disclaimer

This project is created for personal educational and productivity automation purposes. Please comply with Naukri's Terms of Service when scheduling automated queries.

