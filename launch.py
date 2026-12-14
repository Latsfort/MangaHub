import os
import threading
import time
import webbrowser
from urllib.request import urlopen

import uvicorn


def open_when_ready(server, url):
    while not server.started and not server.should_exit:
        time.sleep(0.2)
    if server.started:
        with urlopen(url + "/api/health", timeout=5) as response:
            if response.status == 200:
                webbrowser.open(url)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8787"))
    server = uvicorn.Server(uvicorn.Config("main:app", host="127.0.0.1", port=port))
    threading.Thread(
        target=open_when_ready, args=(server, f"http://127.0.0.1:{port}"), daemon=True
    ).start()
    server.run()
