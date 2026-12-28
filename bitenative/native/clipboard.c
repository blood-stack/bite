#include "internal.h"
#include <X11/Xatom.h>
#include <poll.h>
#include <stdlib.h>
#include <string.h>

// glib's signed length rejects embedded NUL as well as malformed UTF-8.
extern int g_utf8_validate(const char *, long, const char **);
extern char *g_convert(const char *, long, const char *, const char *, size_t *, size_t *, void *);
extern void g_free(void *);

#define CHUNK 65536
#define TRANSFERS 4
static Atom clip, utf8, targets, stamp, text, plain, mime, incr, prop, manager, save;
static Time acquired;
static unsigned char *owned;
static size_t owned_size;
static struct {
    Window requestor, owner;
    int64_t generation, expiry;
    unsigned char *data;
    size_t size;
    bool incremental;
} incoming;

struct Output {
    Window w;
    Atom property, type;
    unsigned char *data;
    size_t size, sent;
    int64_t expiry;
};
static struct Output outputs[TRANSFERS];

int32_t bite_valid(const unsigned char *data, size_t size) {
    return size && size <= MAX_BYTES && g_utf8_validate((const char *)data, (long)size, NULL);
}

void clipboard_init(void) {
    const char *names[] = {"CLIPBOARD", "UTF8_STRING", "TARGETS", "TIMESTAMP", "TEXT",
        "text/plain", "text/plain;charset=utf-8", "INCR", "BITE_DATA", "CLIPBOARD_MANAGER", "SAVE_TARGETS"};
    Atom *atoms[] = {&clip,&utf8,&targets,&stamp,&text,&plain,&mime,&incr,&prop,&manager,&save};
    for (size_t i = 0; i < sizeof atoms / sizeof *atoms; ++i)
        *atoms[i] = XInternAtom(display, names[i], False);
    XSelectInput(display, window, PropertyChangeMask);
}

void bite_cancel(void) {
    if (incoming.requestor) XDestroyWindow(display, incoming.requestor);
    free(incoming.data);
    memset(&incoming, 0, sizeof incoming);
}

static void clear_output(struct Output *out) {
    Window w = out->w;
    free(out->data);
    memset(out, 0, sizeof *out);
    if (!w || w == window || w == incoming.requestor) return;
    for (int i = 0; i < TRANSFERS; ++i)
        if (outputs[i].w == w) return;
    XSelectInput(display, w, NoEventMask);
}

static void release_clip(void) {
    free(owned);
    owned = NULL;
    owned_size = 0;
    for (int i = 0; i < TRANSFERS; ++i) clear_output(&outputs[i]);
}

void clipboard_close(void) {
    bite_cancel();
    release_clip();
    window = None;
}

int clipboard_put(unsigned char *data, size_t size) {
    if (dry) { free(data); return 4; }
    if (owned && owned_size == size && !memcmp(owned, data, size) &&
        XGetSelectionOwner(display, clip) == window) {
        free(data);
        return 0;
    }
    XChangeProperty(display, window, prop, XA_INTEGER, 8, PropModeReplace, NULL, 0);
    XEvent tick;
    XWindowEvent(display, window, PropertyChangeMask, &tick);
    acquired = tick.xproperty.time;
    XSetSelectionOwner(display, clip, window, acquired);
    if (XGetSelectionOwner(display, clip) != window) { free(data); return 4; }
    free(owned);
    owned = data;
    owned_size = size;
    return 0;
}

void bite_begin(int64_t generation) {
    bite_cancel();
    if (dry || paused) return;
    incoming.owner = XGetSelectionOwner(display, XA_PRIMARY);
    if (!incoming.owner || incoming.owner == window) return;
    incoming.generation = generation;
    incoming.expiry = bite_now() + 2000;
    // A distinct requestor XID makes late replies from cancelled reads harmless.
    incoming.requestor = XCreateSimpleWindow(display, DefaultRootWindow(display), 0, 0, 1, 1, 0, 0, 0);
    XSelectInput(display, incoming.requestor, PropertyChangeMask);
    XConvertSelection(display, XA_PRIMARY, utf8, prop, incoming.requestor, CurrentTime);
    XFlush(display);
}

int64_t bite_generation(void) { return incoming.generation; }

void bite_publish(void) {
    if (!dry && !paused && incoming.data && incoming.owner == XGetSelectionOwner(display, XA_PRIMARY)) {
        clipboard_put(incoming.data, incoming.size);
        incoming.data = NULL;
    }
    bite_cancel();
}

static int receive_part(void) {
    Atom type;
    int format;
    unsigned long n, extra;
    unsigned char *data = NULL;
    int result = WAKE;
    if (XGetWindowProperty(display, incoming.requestor, prop, 0, (limit + 3) / 4,
                           True, AnyPropertyType, &type, &format, &n, &extra, &data)
        || extra || incoming.owner != XGetSelectionOwner(display, XA_PRIMARY)) goto reject;
    if (!incoming.incremental && type == incr) {
        if (format != 32 || n > 1 || (n && *(unsigned long *)data > (unsigned)limit)) goto reject;
        incoming.incremental = true;
    } else {
        if (format != 8 || type != utf8 || incoming.size + n > (size_t)limit) goto reject;
        if (n) {
            unsigned char *buf = realloc(incoming.data, incoming.size + n);
            if (!buf) goto reject;
            incoming.data = buf;
            memcpy(buf + incoming.size, data, n);
            incoming.size += n;
        }
        if (!incoming.incremental || !n) {
            if (!bite_valid(incoming.data, incoming.size)) goto reject;
            fields[0] = (int)incoming.size;
            result = RECEIVED;
        }
    }
    if (data) XFree(data);
    return result;
reject:
    if (data) XFree(data);
    bite_cancel();
    return CANCEL;
}

static bool offer(Window w, Atom p, Atom t, const unsigned char *data, size_t size) {
    if (size <= CHUNK) {
        XChangeProperty(display, w, p, t, 8, PropModeReplace, data, (int)size);
        return true;
    }
    struct Output *slot = NULL;
    for (int i = 0; i < TRANSFERS; ++i) {
        if (outputs[i].w == w && outputs[i].property == p) return false;
        if (!outputs[i].w) slot = &outputs[i];
    }
    if (!slot || !(slot->data = malloc(size))) return false;
    memcpy(slot->data, data, size);
    slot->size = size;
    slot->w = w;
    slot->property = p;
    slot->type = t;
    slot->expiry = bite_now() + 2000;
    XSelectInput(display, w, PropertyChangeMask | StructureNotifyMask);
    unsigned long length = size;
    XChangeProperty(display, w, p, incr, 32, PropModeReplace, (void *)&length, 1);
    return true;
}

static void respond(XSelectionRequestEvent *r) {
    Atom p = r->property ? r->property : r->target;
    Atom t = r->target, list[] = {targets, stamp, utf8, text, plain, mime, XA_STRING};
    Window w = r->requestor;
    bool ok = false;
    if (owned && r->selection == clip && XGetSelectionOwner(display, clip) == window) {
        if (t == targets || t == stamp) {
            XChangeProperty(display, w, p, t == stamp ? XA_INTEGER : XA_ATOM, 32,
                            PropModeReplace, t == stamp ? (void *)&acquired : (void *)list,
                            t == stamp ? 1 : (int)(sizeof list / sizeof list[0]));
            ok = true;
        } else if (t == utf8 || t == text || t == plain || t == mime) {
            ok = offer(w, p, t == text ? utf8 : t, owned, owned_size);
        } else if (t == XA_STRING) {
            size_t size;
            char *latin = g_convert((const char *)owned, owned_size, "ISO-8859-1", "UTF-8", NULL, &size, NULL);
            if (latin) {
                ok = offer(w, p, t, (unsigned char *)latin, size);
                g_free(latin);
            }
        }
    }
    XEvent event = {.xselection = {.type = SelectionNotify, .display = display,
        .requestor = w, .selection = r->selection, .target = t,
        .property = ok ? p : None, .time = r->time}};
    XSendEvent(display, w, False, 0, &event);
    XFlush(display);
}

int clipboard_event(XEvent *e) {
    if (e->type == SelectionRequest) respond(&e->xselectionrequest);
    if (e->type == SelectionClear && e->xselectionclear.selection == clip &&
        XGetSelectionOwner(display, clip) != window) release_clip();
    if (e->type == SelectionNotify && incoming.requestor && e->xselection.requestor == incoming.requestor) {
        if (e->xselection.property == prop) return receive_part();
        bite_cancel();
        return CANCEL;
    }
    if (e->type == PropertyNotify && incoming.incremental &&
        e->xproperty.window == incoming.requestor && e->xproperty.atom == prop &&
        e->xproperty.state == PropertyNewValue) return receive_part();
    for (int i = 0; i < TRANSFERS; ++i) {
        struct Output *out = &outputs[i];
        if (!out->w) continue;
        if (e->type == DestroyNotify && e->xdestroywindow.window == out->w) clear_output(out);
        if (e->type != PropertyNotify || e->xproperty.window != out->w ||
            e->xproperty.atom != out->property || e->xproperty.state != PropertyDelete) continue;
        size_t n = out->size - out->sent;
        if (n > CHUNK) n = CHUNK;
        XChangeProperty(display, out->w, out->property, out->type, 8,
                        PropModeReplace, out->data + out->sent, (int)n);
        out->sent += n;
        if (!n) clear_output(out);
        XFlush(display);
    }
    return WAKE;
}

int64_t clipboard_deadline(void) {
    int64_t now = bite_now();
    if (incoming.expiry && incoming.expiry <= now) bite_cancel();
    int64_t end = incoming.expiry;
    for (int i = 0; i < TRANSFERS; ++i) {
        struct Output *out = &outputs[i];
        if (out->w && out->expiry <= now) clear_output(out);
        if (out->w && (!end || out->expiry < end)) end = out->expiry;
    }
    return end;
}

void clipboard_handoff(void) {
    if (!owned || XGetSelectionOwner(display, clip) != window || !XGetSelectionOwner(display, manager)) return;
    XChangeProperty(display, window, prop, XA_ATOM, 32, PropModeReplace, (void *)&utf8, 1);
    XConvertSelection(display, manager, save, prop, window, CurrentTime);
    int64_t until = bite_now() + 1500;
    struct pollfd fd = {ConnectionNumber(display), POLLIN, 0};
    while (bite_now() < until) {
        if (!XPending(display)) { poll(&fd, 1, 50); continue; }
        XEvent event;
        XNextEvent(display, &event);
        if (event.type == SelectionNotify && event.xselection.selection == manager) break;
        clipboard_event(&event);
    }
}
