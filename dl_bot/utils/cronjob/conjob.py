from dl_bot.configs import Configs
from dl_bot.utils.app.logger import console
from dl_bot.cli.dl_telegram import dl_telegram

from time import sleep
from requests import get


def self_ping():
    sleep(10)
    while True:
        if url_server := Configs.RENDER_EXTERNAL_URL:
            try:
                get(f"{url_server}/ping", timeout=10)
            except Exception as e:
                console.error(e)
        sleep(10 * 60)


def my_daily_task():
    try:
        dl_telegram()
    except Exception as e:
        console.error(e)
