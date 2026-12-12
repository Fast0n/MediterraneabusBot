import json
import logging
import re
import time
from functools import lru_cache
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from pid.decorator import pidfile
from telegram import (Bot, ParseMode, ReplyKeyboardMarkup, ReplyKeyboardRemove,
                      Update)
from telegram.ext import (CommandHandler, ConversationHandler, Filters,
                          MessageHandler, Updater)

from config import start_msg, token, website_url, api_url

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

DEPARTURE, ARRIVAL, MAKELIST = range(3)

bot = Bot(token)


DATA_FILE = Path(__file__).resolve().parent / "data.json"
DATA_MAX_AGE = 24 * 60 * 60  # aggiorna le fermate al massimo una volta al giorno
REQUEST_TIMEOUT = 15


def generateJsonSelect():
    """Restituisce l'elenco delle fermate, usando data.json come cache."""

    if DATA_FILE.is_file() and time.time() - DATA_FILE.stat().st_mtime < DATA_MAX_AGE:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    url = f"https://{website_url}/"
    response = requests.get(url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, 'html.parser')

    for item in soup.find_all('script'):
        if 'connections[widget_id]' in item.text:
            script = re.findall(
                r"connections\[widget_id\] = \[(.*)\]", str(item))[0]
            data = json.loads("[" + script + "]")
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=3)
            return data

    # Sito cambiato: se esiste una cache vecchia meglio quella che niente
    if DATA_FILE.is_file():
        logger.warning("Fermate non trovate sul sito, uso la cache esistente")
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    raise RuntimeError("Impossibile ricavare l'elenco delle fermate dal sito")


def markup_departure():
    json_list = generateJsonSelect()

    arrs = []
    for i in range(len(json_list)):
        arrs.append(json_list[i]['description'])

    reply_keyboard = []
    while len(arrs) > 3:
        pice = arrs[:3]
        reply_keyboard.append(pice)
        arrs = arrs[3:]
    reply_keyboard.append(arrs)

    return reply_keyboard


markup_departure = ReplyKeyboardMarkup(
    markup_departure(), one_time_keyboard=True, resize_keyboard=True, )


def startHandler(update: Update, _):
    """Send starting message"""
    update.message.reply_text(start_msg,  parse_mode=ParseMode.MARKDOWN)


def departure(update: Update, context):
    context.user_data['last_message'] = bot.send_message(
        chat_id=update.message.chat_id, text="Seleziona la partenza",
        parse_mode=ParseMode.MARKDOWN, reply_markup=markup_departure)
    update.message.delete()
    return ARRIVAL


def arrival(update: Update, context):
    last_message = context.user_data['last_message']
    bot.delete_message(
        chat_id=update.effective_chat.id, message_id=last_message.message_id)
    update.message.delete()

    try:
        context.user_data['departure'] = update.message.text
        json_list = generateJsonSelect()

        arrs = []
        for i in range(len(json_list)):
            if json_list[i]['description'] == context.user_data['departure']:
                for j in range(len(json_list[i]['connections'])):
                    arrs.append(json_list[i]['connections'][j]['description'])
        if len(arrs) < 4:
            n = int(3/len(arrs))
        else:
            n = int(len(arrs)/3)
        reply_keyboard = [[] for _ in range(n)]
        for index, item in enumerate(arrs):
            reply_keyboard[index % n].append(item)

        markup_arrival = ReplyKeyboardMarkup(
            reply_keyboard, one_time_keyboard=True, resize_keyboard=True)

        context.user_data['last_message'] = bot.send_message(
            chat_id=update.message.chat_id,

            text="Seleziona l'arrivo", parse_mode=ParseMode.MARKDOWN,
            reply_markup=markup_arrival
        )

        return MAKELIST
    except Exception as e:
        logger.warning("Partenza non valida: %s", e)
        return DEPARTURE


def makelist(update, context):
    last_message = context.user_data['last_message']
    bot.delete_message(
        chat_id=update.effective_chat.id, message_id=last_message.message_id)
    update.message.delete()

    context.user_data['arrival'] = update.message.text
    # take info from url
    URL = f"https://{api_url}/search/weekly"
    params = {
        "departure": context.user_data['departure'],
        "arrival": context.user_data['arrival'],
        "excludeExternals": "false",
    }

    try:
        response = requests.get(URL, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError) as e:
        logger.error("Errore API orari: %s", e)
        update.message.reply_text("*Servizio orari non raggiungibile, riprova più tardi*",
                                  parse_mode=ParseMode.MARKDOWN, reply_markup=ReplyKeyboardRemove())
        return ConversationHandler.END

    if len(result) == 0:
        update.message.reply_text("*Non è stato trovato nessun risultato*",  parse_mode=ParseMode.MARKDOWN,
                                  reply_markup=ReplyKeyboardRemove())
    else:
        final_message = f"🚏 Fermata *{(context.user_data['departure']).upper()}*\nOrari *solo* feriali da _LUN-SAB_"

        for i in range(len(result)):

            departureName = getNameByID(result[i]['data']['departure'])
            arrivalName = getNameByID(result[i]['data']['arrival'])

            departureTime = f"{str(result[i]['data']['departureTime']['hours']).zfill(2)}:{str(result[i]['data']['departureTime']['minutes']).zfill(2)}"
            arrivalTime = f"{str(result[i]['data']['arrivalTime']['hours']).zfill(2)}:{str(result[i]['data']['arrivalTime']['minutes']).zfill(2)}"

            final_message += f"\n\n🚌{departureName}\n📍{arrivalName}*\n🕜 Orario {departureTime} - {arrivalTime}*"

        bot.send_message(
            chat_id=update.message.chat_id,
            text=final_message + "\n\nDirezione *" + (
                context.user_data['arrival']).upper() + "*",  parse_mode=ParseMode.MARKDOWN, reply_markup=ReplyKeyboardRemove()
        )

    return ConversationHandler.END


def dona(update, context):
    update.message.reply_text("Codice sorgente: \n" +
                              "[MediterraneabusBot](https://github.com/Fast0n/MediterraneabusBot)\n\n" +
                              "Telegram: \n" +
                              "[Fast0n](t.me/Fast0n)\n\n" +
                              "Sviluppato da: \n" +
                              "[Fast0n](https://github.com/Fast0n)\n\n" +
                              "🍺 Se sei soddisfatto offri una birra allo sviluppatore 🍺", parse_mode=ParseMode.MARKDOWN, reply_markup=ReplyKeyboardRemove())


@lru_cache(maxsize=512)
def getNameByID(ID):
    url = f"https://{api_url}/Stops/manyById"

    payload = json.dumps(f"{ID}")

    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }

    response = requests.post(url, headers=headers, data=payload,
                             timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    result = response.json()
    return result[0]["shortDescription"]


@ pidfile('/tmp/Mediterraneabus.pid')
def main():
    print("--- Starting MediterraneabusBot ---")
    # Setup bot

    updater = Updater(token, use_context=True)
    dp = updater.dispatcher

    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(Filters.text & (~Filters.regex(
            '^(/start)$') & (~Filters.regex('^(/dona)$'))), departure)],

        states={

            DEPARTURE: [MessageHandler(Filters.text & (~Filters.regex('^(/start)$') & (~Filters.regex('^(/dona)$'))), departure)],
            ARRIVAL: [MessageHandler(Filters.text & (~Filters.regex('^(/start)$') & (~Filters.regex('^(/dona)$'))), arrival)],
            MAKELIST: [MessageHandler(Filters.text & (~Filters.regex('^(/start)$') & (~Filters.regex('^(/dona)$'))), makelist)],

        },

        fallbacks=[MessageHandler(Filters.text & (
            Filters.regex('^(Stop)$')), startHandler)]

    )

    # Register handlers
    dp.add_handler(conv_handler)
    dp.add_handler(CommandHandler("start", startHandler))
    dp.add_handler(CommandHandler("orari", departure))
    dp.add_handler(CommandHandler("dona", dona))

    # Start the Bot
    updater.start_polling()
    updater.idle()


if __name__ == '__main__':
    main()
