from threading import Thread
import os

from .utils.cronjob.conjob import self_ping
from .utils.app.flask_cj import create_app
from .cli.dl_telegram import dl_telegram


if __name__ == "__main__":
    app = create_app()

    Thread(target=self_ping, daemon=True).start()
    Thread(target=dl_telegram, daemon=True).start()

    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 2011)))
