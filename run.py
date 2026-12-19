import asyncio
import builtins
import os
import sys

# Fix for the encrypted app expecting asyncio in globals/builtins
builtins.asyncio = asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_PATH = os.path.join(BASE_DIR, "app.py")

if __name__ == "__main__":
    os.chdir(BASE_DIR)
    sys.argv[0] = APP_PATH

    with open(APP_PATH, "rb") as f:
        source = f.read()

    exec(compile(source, APP_PATH, "exec"), {"__name__": "__main__", "__file__": APP_PATH})
