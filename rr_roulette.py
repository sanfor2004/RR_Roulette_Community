"""Sanfor RR Roulette - start this file to open the app. All options are behind the gear button.

It only looks at the screen. It never clicks, types, or touches the game's memory.
"""
import sys
import threading

from language import t, use
from methods import recent_scores
from settings import TITLE, load_settings
from storage import LOG_FILE, Log, load_record, new_session, one_at_a_time


def main():
    from vision import Reader, screen_frames
    from window import Window
    settings = load_settings()
    use(settings["language"])
    lock = one_at_a_time()                 # held until the program ends
    try:
        log = Log(new_session())           # the list on the screen starts empty, the earlier spins stay in the file
    except OSError:                        # starting without them would overwrite them
        raise SystemExit(t("Can't read the spins. Close this file in other programs, then try again:") + f"\n{LOG_FILE}")
    stop = threading.Event()
    record = load_record()
    if "recent" not in record:             # saved by an older version
        record["recent"] = recent_scores(log.all_rows()[-100:])
    Window(Reader(), log, screen_frames(stop, settings), stop, settings, record).root.mainloop()
    lock.close()
    if log.unsaved:
        raise SystemExit(t("Another program blocks the spins file. Your spins are in this file:") + f"\n{LOG_FILE.with_suffix('.tmp')}")


def tell(problem):
    """A message box, because start.bat opens the app without a text window."""
    from tkinter import Tk, messagebox
    root = Tk()
    root.withdraw()
    messagebox.showerror(TITLE, problem)
    root.destroy()


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code:
            tell(str(e.code))
    except Exception as e:
        tell(t("The app stopped because of an error:") + f"\n{type(e).__name__}: {e}")
        sys.exit(1)
