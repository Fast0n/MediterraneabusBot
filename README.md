# Mediterraneabus Bot
[![Donate](https://img.shields.io/badge/Donate-PayPal-blue?style=flat-square)](https://paypal.me/fast0n) [![License](https://img.shields.io/github/license/Fast0n/MediterraneabusBot)](https://github.com/Fast0n/MediterraneabusBot/blob/master/LICENSE) 

![Mediterraneabus](img/banner.png)

Semplice Bot Telegram per la visualizzazione degli orari della Mediterraneabus S.p.A..

Ora i passeggeri della Mediterraneabus potranno controllare in tempo reale gli orari del bus con un semplice messaggio.

<a href='https://t.me/mediterraneabusbot'><img src='img/telegram_badge.png' alt='Available on Telegram' height='60' /></a>

------------------------------------------------------------------------------------

This bot is realized with [Mediterraneabus-api](https://github.com/fast0n/mediterraneabus-api).

This is an unofficial bot developed to learn. Mediterraneabus S.p.A. is not responsible in any way.

This program comes with ABSOLUTELY NO WARRANTY.
This is free software, and you are welcome to redistribute it.

## Installazione

Requisiti: Python 3.10+ e [Poetry](https://python-poetry.org/).

```bash
git clone https://github.com/Fast0n/MediterraneabusBot.git
cd MediterraneabusBot
cp config-dist.py config.py   # inserisci il token del bot
poetry install
poetry run python run.py
```

In alternativa senza Poetry: `pip install -r requirements.txt`.

L'elenco delle fermate viene salvato in `data.json` e aggiornato al massimo una volta al giorno.
