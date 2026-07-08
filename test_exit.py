import pystray
from PIL import Image
import threading
import sys
import os
import time

def create_image():
    return Image.new('RGB', (64, 64), color=(255, 0, 0))

def on_quit(icon, item):
    icon.stop()
    os._exit(0)

icon = pystray.Icon("test", create_image(), menu=pystray.Menu(pystray.MenuItem("Quit", on_quit)))
threading.Thread(target=icon.run, daemon=True).start()

time.sleep(1)
print("exiting via sys.exit")
sys.exit(0)
