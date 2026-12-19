import asyncio
import builtins
import os
import sys

# Fix for the encrypted app expecting asyncio in globals/builtins
builtins.asyncio = asyncio

# The encrypted team engine stores asyncio.Events in shared team state and
# waits for them with asyncio.wait_for(event.wait(), ...). Once those events
# are set they are never cleared: the team coordinator (peers_event /
# ready_event / confirmed_event) and _member_match_trigger (confirmed_event)
# then return from every wait immediately. That busy-loop burns 100% CPU,
# starves aiohttp (Home/History/API requests time out) and freezes the squad
# rebuild after a match. Clear the event after a successful wake-up in those
# two coroutines so they wait normally for the next update again.
_orig_wait_for = asyncio.wait_for
_WAKE_EVENT_CALLERS = {"_team_coordinator", "_member_match_trigger"}


async def _amr_wait_for(aw, *args, **kwargs):
    event = None
    try:
        if (
            getattr(aw, "cr_code", None) is not None
            and aw.cr_code.co_name == "wait"
            and sys._getframe(1).f_code.co_name in _WAKE_EVENT_CALLERS
        ):
            frame = getattr(aw, "cr_frame", None)
            candidate = frame.f_locals.get("self") if frame is not None else None
            if isinstance(candidate, asyncio.Event):
                event = candidate
    except Exception:
        event = None

    result = await _orig_wait_for(aw, *args, **kwargs)

    if event is not None and result is True and event.is_set():
        event.clear()

    return result


asyncio.wait_for = _amr_wait_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_PATH = os.path.join(BASE_DIR, "app.py")

if __name__ == "__main__":
    os.chdir(BASE_DIR)
    sys.argv[0] = APP_PATH

    # Install only the matchmaking logic ported from the supplied old
    # next-level engine. app.py and br_engine.py stay byte-identical.
    import br_engine
    import amr_match_patch

    amr_match_patch.install(br_engine)

    with open(APP_PATH, "rb") as f:
        source = f.read()

    exec(compile(source, APP_PATH, "exec"), {"__name__": "__main__", "__file__": APP_PATH})
