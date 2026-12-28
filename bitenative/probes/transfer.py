"""Disposable X11 protocol peers. No connection to an existing desktop."""
from contextlib import contextmanager
from select import select
from threading import Event, Thread
from time import monotonic

from Xlib import X, Xatom
from Xlib.protocol.event import SelectionNotify

from support import connect

LIMIT = 4 * 1024 * 1024
CHUNK = 64 * 1024
TEXT = ("UTF8_STRING", "TEXT", "STRING", "text/plain", "text/plain;charset=utf-8")


class Peer:
    def __init__(self):
        self.d = connect()
        self.atom = self.d.intern_atom
        self.clipboard = self.atom("CLIPBOARD")
        self.manager = self.atom("CLIPBOARD_MANAGER")
        self.prop = self.atom("BITE_TRANSFER")
        self.incr = self.atom("INCR")
        self.window = self.d.screen().root.create_window(
            0, 0, 1, 1, 0, X.CopyFromParent, event_mask=X.PropertyChangeMask)

    def close(self):
        self.d.close()

    def event(self, end):
        self.d.flush()
        if not self.d.pending_events() and not select([self.d], [], [], max(0, end - monotonic()))[0]:
            raise TimeoutError("selection event")
        return self.d.next_event()

    def convert(self, name, timeout=4):
        selection = self.manager if name == "SAVE_TARGETS" else self.clipboard
        self.window.convert_selection(selection, self.atom(name), self.prop, X.CurrentTime)
        end = monotonic() + timeout
        while True:
            event = self.event(end)
            if event.type == X.SelectionNotify:
                if not event.property:
                    raise LookupError(name)
                return

    def take(self):
        prop = self.window.get_property(self.prop, X.AnyPropertyType, 0, LIMIT // 4, delete=True)
        if not prop or prop.bytes_after:
            raise ValueError("missing or oversized property")
        return prop


def read(target="UTF8_STRING", timeout=4):
    peer = Peer()
    try:
        peer.convert(target, timeout)
        prop = peer.take()
        if prop.property_type != peer.incr:
            return prop.value, 0
        # xclip 0.13 sends an empty INCR hint. Bound the actual bytes too.
        if prop.format != 32 or len(prop.value) > 1 or (len(prop.value) and prop.value[0] > LIMIT):
            raise ValueError("invalid INCR lower bound")
        data = bytearray()
        chunks = 0
        end = monotonic() + timeout
        while True:
            ev = peer.event(end)
            if ev.type != X.PropertyNotify or ev.atom != peer.prop or ev.state != X.PropertyNewValue:
                continue
            prop = peer.take()
            if prop.format != 8 or len(data) + len(prop.value) > LIMIT:
                raise ValueError("invalid transfer chunk")
            if not prop.value:
                return bytes(data), chunks
            chunks += 1
            data.extend(prop.value)
    finally:
        peer.close()


def save():
    peer = Peer()
    try:
        if not peer.d.get_selection_owner(peer.manager):
            return False
        peer.window.change_property(peer.prop, Xatom.ATOM, 32, [peer.atom("UTF8_STRING")])
        peer.convert("SAVE_TARGETS")
        return True
    finally:
        peer.close()


class Source(Peer):
    def __init__(self, data, manager, stall):
        super().__init__()
        self.data = data
        self.stall = stall
        self.pending = {}
        self.completed = self.expired = 0
        self.stop = Event()
        self.lost = Event()
        self.error = None
        self.window.change_property(self.prop, Xatom.INTEGER, 32, [0])
        self.timestamp = self.event(monotonic() + 1).time
        self.claim(self.manager if manager else self.clipboard)

    def claim(self, selection):
        self.window.set_selection_owner(selection, X.CurrentTime)
        if self.d.get_selection_owner(selection) != self.window:
            raise RuntimeError("selection claim failed")

    def request(self, e):
        w = e.requestor
        prop = e.property or e.target
        name = self.d.get_atom_name(e.target)
        if e.selection == self.manager and name == "SAVE_TARGETS":
            self.data, _ = read()
            self.claim(self.clipboard)
        elif name == "TARGETS":
            targets = [self.atom(t) for t in ("TARGETS", "TIMESTAMP", *TEXT)]
            w.change_property(prop, Xatom.ATOM, 32, targets)
        elif name == "TIMESTAMP":
            w.change_property(prop, Xatom.INTEGER, 32, [self.timestamp])
        elif name in TEXT:
            data = self.data
            kind = e.target
            if name == "STRING":
                data = data.decode().encode("latin1", errors="replace")
            if name == "TEXT":
                kind = self.atom("UTF8_STRING")
            if len(data) <= CHUNK:
                w.change_property(prop, kind, 8, data)
                self.completed += 1
            else:
                w.change_attributes(event_mask=X.PropertyChangeMask)
                w.change_property(prop, self.incr, 32, [len(data)])
                self.pending[w.id, prop] = (monotonic() + 1, kind, data, 0)
        else:
            prop = X.NONE
        w.send_event(SelectionNotify(time=e.time, requestor=w, selection=e.selection,
                                     target=e.target, property=prop))

    def advance(self, event):
        key = (event.window.id, event.atom)
        if self.stall or key not in self.pending:
            return
        _, kind, data, offset = self.pending.pop(key)
        part = data[offset:offset + CHUNK]
        event.window.change_property(event.atom, kind, 8, part)
        if part:
            self.pending[key] = (monotonic() + 1, kind, data, offset + len(part))
        else:
            self.completed += 1

    def serve(self):
        try:
            while not self.stop.is_set():
                for key, state in list(self.pending.items()):
                    if monotonic() >= state[0]:
                        del self.pending[key]
                        self.expired += 1
                try:
                    event = self.event(monotonic() + 0.03)
                except TimeoutError:
                    continue
                if event.type == X.SelectionRequest:
                    self.request(event)
                elif event.type == X.SelectionClear:
                    self.pending.clear()
                    self.lost.set()
                elif event.type == X.PropertyNotify and event.state == X.PropertyDelete:
                    self.advance(event)
        except Exception as error:
            self.error = error


@contextmanager
def offer(data, manager=False, stall=False):
    if len(data) > LIMIT:
        raise ValueError("payload over 4 MiB")
    source = Source(data, manager, stall)
    worker = Thread(target=source.serve)
    worker.start()
    try:
        yield source
    finally:
        source.stop.set()
        worker.join(6)
        source.close()
        if worker.is_alive():
            raise TimeoutError("selection peer shutdown")
        if source.error:
            raise source.error
