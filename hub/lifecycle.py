"""A per-user main-window lock independent of focus, sessions and D-Bus availability."""
import fcntl
from .store import STATE

def acquire_window_lock():
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    handle=open(STATE/'gui.lock','a+')
    try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close();return None
    return handle

def window_is_open():
    handle=acquire_window_lock()
    if handle is None:return True
    handle.close();return False
