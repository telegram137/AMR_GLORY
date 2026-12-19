import asyncio
import builtins
import os
import sys

# Fix for the encrypted app expecting asyncio in globals/builtins
builtins.asyncio = asyncio

# The encrypted team coordinator registers an asyncio.Event in shared team
# state and waits for it with asyncio.wait_for(peers_event.wait(), ...). Once
# that event is set it is never cleared, so every loop iteration returns
# immediately and burns 100% CPU. That starves aiohttp (Home/History APIs stop
# responding) and prevents the coordinator from forming the squad and starting
# matchmaking. Clear the event after a successful wake-up so the coordinator
# waits normally for the next peer update.
_orig_wait_for = asyncio.wait_for


async def _amr_wait_for(aw, timeout):
    event = None
    try:
        if (
            getattr(aw, "cr_code", None) is not None
            and aw.cr_code.co_name == "wait"
            and sys._getframe(1).f_code.co_name == "_team_coordinator"
        ):
            frame = getattr(aw, "cr_frame", None)
            candidate = frame.f_locals.get("self") if frame is not None else None
            if isinstance(candidate, asyncio.Event):
                event = candidate
    except Exception:
        event = None

    result = await _orig_wait_for(aw, timeout)

    if event is not None and result is True and event.is_set():
        event.clear()

    return result


asyncio.wait_for = _amr_wait_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_PATH = os.path.join(BASE_DIR, "app.py")

if __name__ == "__main__":
    os.chdir(BASE_DIR)
    sys.argv[0] = APP_PATH

    with open(APP_PATH, "rb") as f:
        source = f.read()

    exec(compile(source, APP_PATH, "exec"), {"__name__": "__main__", "__file__": APP_PATH})
