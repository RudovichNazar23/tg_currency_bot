# 🇵🇱 Polish Currency Exchange Alert Bot

A Telegram bot that monitors EUR/USD exchange rates from Polish kantors and sends you push notifications when rates are favorable.

## 📡 Data Sources

| Source | What it provides |
|---|---|
| **NBP** (Narodowy Bank Polski) | Official mid-rate via free public API |
| **Kantory.pl** | Aggregated buy/sell rates from Warsaw exchange offices |
| **Walutomat.pl** | P2P market rates (often better than kantors) |

If third-party sites are unavailable, the bot falls back to NBP ± 2% estimated spread.

---

## 🚀 Setup (5 minutes)

### 1. Create a Telegram Bot

1. Open Telegram and message **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the **bot token** you receive

### 2. Install dependencies

```bash
cd currency_bot
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
# Edit .env and set your TELEGRAM_BOT_TOKEN
nano .env
```

### 4. Run

```bash
# Load env vars and start
export $(cat .env | xargs)
python bot.py
```

Or with python-dotenv installed:
```bash
pip install python-dotenv
# Add `from dotenv import load_dotenv; load_dotenv()` at top of bot.py
python bot.py
```

---

## 🤖 Bot Commands

| Command | Description |
|---|---|
| `/start` | Register and see help |
| `/rates` | Show current rates from all sources |
| `/thresholds` | View your alert thresholds |
| `/set_buy_eur 4.20` | Alert when EUR is cheaper than 4.20 PLN |
| `/set_buy_usd 3.85` | Alert when USD is cheaper than 3.85 PLN |
| `/set_sell_eur 4.30` | Alert when you can sell EUR above 4.30 PLN |
| `/set_sell_usd 3.98` | Alert when you can sell USD above 3.98 PLN |
| `/status` | Bot status and last check time |

---

## ⚙️ How alerts work

The bot checks rates **every 15 minutes**.

- **Buy alert** (buy_eur/buy_usd): triggers when a kantor's **sell price** is at or below your threshold — meaning you can buy the currency cheaply.
- **Sell alert** (sell_eur/sell_usd): triggers when a kantor's **buy price** is at or above your threshold — meaning you can sell your currency at a good rate.

### Setting good thresholds

Check the current NBP mid-rate first (`/rates`), then:
- **Buy threshold** = NBP mid − 1-2% (you want to buy below mid)
- **Sell threshold** = NBP mid + 1-2% (you want to sell above mid)

Example (if EUR/PLN mid is ~4.25):
```
/set_buy_eur 4.20     ← alert if you can buy EUR at 4.20 or less
/set_sell_eur 4.30    ← alert if you can sell EUR at 4.30 or more
```

---

## 🐳 Running with Docker (optional)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "bot.py"]
```

```bash
docker build -t currency-bot .
docker run -d --env-file .env --name currency-bot currency-bot
```

---

## 🔧 Run as a systemd service (Linux VPS)

```ini
# /etc/systemd/system/currency-bot.service
[Unit]
Description=Polish Currency Alert Bot
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/currency_bot
EnvironmentFile=/path/to/currency_bot/.env
ExecStart=/usr/bin/python3 /path/to/currency_bot/bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable currency-bot
sudo systemctl start currency-bot
sudo journalctl -u currency-bot -f
```

---

## 📁 File structure

```
currency_bot/
├── bot.py          # Main bot logic, commands, scheduled job
├── scraper.py      # Async rate fetcher (NBP, Kantory.pl, Walutomat)
├── alert_engine.py # Threshold evaluation, alert message generation
├── storage.py      # JSON file storage for user prefs
├── config.py       # Environment variable config
├── requirements.txt
├── .env.example    # Template — copy to .env
└── README.md
```
