"""Local save notifications for a small, explicit list of files."""

import os
import select
import time
from contextlib import ExitStack


class Changes:
    """Use macOS vnode events when available, with a bounded polling fallback."""

    def __init__(self):
        self.resources = ExitStack()
        self.q = None

    def close(self):
        self.resources.close()
        self.q = None

    def arm(self, file, paths, root):
        self.close()
        if (
            not hasattr(select, "kqueue")
            or not hasattr(os, "O_EVTONLY")
            or len(paths) > 48
        ):
            return
        try:
            queue = select.kqueue()
            self.resources.callback(queue.close)
            approved = {file.resolve(), file.resolve().parent}
            for p in paths:
                actual = p.resolve()
                if actual.is_relative_to(root):
                    approved.add(actual)
                    if actual.parent.is_relative_to(root):
                        approved.add(actual.parent)
            events = []
            flags = (
                select.KQ_NOTE_WRITE
                | select.KQ_NOTE_DELETE
                | select.KQ_NOTE_RENAME
                | select.KQ_NOTE_ATTRIB
                | select.KQ_NOTE_EXTEND
            )
            for p in approved:
                try:
                    fd = os.open(p, os.O_EVTONLY | os.O_NOFOLLOW)
                except FileNotFoundError:
                    continue
                self.resources.callback(os.close, fd)
                events.append(
                    select.kevent(
                        fd,
                        filter=select.KQ_FILTER_VNODE,
                        flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                        fflags=flags,
                    )
                )
            if events:
                queue.control(events, 0, 0)
                self.q = queue
        except (OSError, RuntimeError):
            self.close()

    def wait(self):
        if self.q is not None:
            try:
                self.q.control(None, 64, 0.4)
                return
            except OSError:
                self.close()
        time.sleep(0.025)
