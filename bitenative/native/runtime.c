#define _GNU_SOURCE
#include "internal.h"
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/extensions/XInput2.h>
#include <X11/extensions/XTest.h>
#include <X11/extensions/Xfixes.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <poll.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include "virtual.h"

Display *display;
int32_t bite_virtual(void) { return display && virtual_display(display); }
Window window;
int limit, fields[4];
bool dry, paused;
static int wake[2] = {-1, -1}, server = -1, opcode, fixes;
static XIDeviceInfo *devices;
static int count;
static bool dragging, pending_selection;
static volatile sig_atomic_t interrupted;

int32_t bite_active(void) { return display != NULL; }
int32_t bite_number(int32_t index) { return index >= 0 && index < 4 ? fields[index] : 0; }
int64_t bite_owner(void) { return XGetSelectionOwner(display, XA_PRIMARY); }
void bite_terminate(int32_t code) { exit(code); }

int64_t bite_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

static void notify(int sig) {
    int saved = errno;
    interrupted = sig;
    if (wake[1] >= 0) (void)write(wake[1], "x", 1);
    errno = saved;
}

static int xerror(Display *d, XErrorEvent *e) {
    (void)d;
    // Requestors may disappear during an incremental transfer.
    if (e->error_code != BadWindow && e->error_code != BadAtom) interrupted = 1;
    return 0;
}

static void refresh_devices(void) {
    if (devices) XIFreeDeviceInfo(devices);
    devices = XIQueryDevice(display, XIAllDevices, &count);
    if (!devices) count = 0;
}

void bite_close(void) {
    if (display) {
        clipboard_handoff();
        clipboard_close();
        if (devices) XIFreeDeviceInfo(devices);
        devices = NULL;
        XCloseDisplay(display);
        display = NULL;
    }
    channel_close();
    server = -1;
    if (wake[0] >= 0) {
        signal(SIGTERM, SIG_DFL);
        signal(SIGINT, SIG_DFL);
        close(wake[0]);
        close(wake[1]);
        wake[0] = wake[1] = -1;
    }
}

int32_t bite_open(int32_t observe, int32_t maximum) {
    if (display || maximum <= 0 || maximum > MAX_BYTES) return 2;
    limit = maximum;
    dry = observe != 0;
    dragging = pending_selection = paused = false;
    interrupted = 0;
    display = XOpenDisplay(NULL);
    if (!display) return 3;
    int ev, err, major = 2, minor = 1;
    XSetErrorHandler(xerror);
    if (!XQueryExtension(display, "XInputExtension", &opcode, &ev, &err) ||
        XIQueryVersion(display, &major, &minor) != Success || major < 2 || (major == 2 && minor < 1) ||
        !XFixesQueryExtension(display, &fixes, &err) ||
        (!dry && !XTestQueryExtension(display, &ev, &err, &major, &minor)) ||
        pipe2(wake, O_CLOEXEC | O_NONBLOCK)) {
        bite_close();
        return 3;
    }
    signal(SIGINT, notify);
    signal(SIGTERM, notify);
    Window root = DefaultRootWindow(display);
    window = XCreateSimpleWindow(display, root, 0, 0, 1, 1, 0, 0, 0);
    clipboard_init();
    if (!dry && (server = channel_open()) < 0) {
        bite_close();
        return 4;
    }
    XFixesSelectSelectionInput(display, root, XA_PRIMARY,
        XFixesSetSelectionOwnerNotifyMask | XFixesSelectionWindowDestroyNotifyMask |
        XFixesSelectionClientCloseNotifyMask);
    unsigned char raw[XIMaskLen(XI_RawMotion)] = {0};
    unsigned char changes[XIMaskLen(XI_HierarchyChanged)] = {0};
    XISetMask(raw, XI_RawButtonPress);
    XISetMask(raw, XI_RawButtonRelease);
    XISetMask(raw, XI_RawMotion);
    XISetMask(changes, XI_HierarchyChanged);
    XISetMask(changes, XI_DeviceChanged);
    XIEventMask masks[] = {{XIAllMasterDevices, sizeof raw, raw}, {XIAllDevices, sizeof changes, changes}};
    XISelectEvents(display, root, masks, 2);
    refresh_devices();
    XSync(display, False);
    return interrupted ? 3 : 0;
}

// Check unmodified root conflicts before enabling scaling. Never run in dry mode.
int32_t bite_wheel_available(void) {
    if (!display || dry) return 0;
    Window root = DefaultRootWindow(display);
    for (int button = 4; button <= 5; ++button) {
        XGrabButton(display, button, 0, root, False, ButtonPressMask | ButtonReleaseMask,
                    GrabModeAsync, GrabModeAsync, None, None);
        XUngrabButton(display, button, 0, root);
    }
    XSync(display, False);
    return interrupted ? 0 : 1;
}

// BloodBar controls count detents. i3 puts the client one level below its frame.
static bool on_bar(Window top) {
    XClassHint hint;
    for (int depth = 0; depth < 2 && top && XGetClassHint(display, top, &hint); ++depth) {
        bool frame = !strcmp(hint.res_class, "i3-frame");
        bool bar = !strcmp(hint.res_class, "BloodBar");
        XFree(hint.res_name);
        XFree(hint.res_class);
        if (!frame) return bar;
        Window root, client;
        int x, y, wx, wy;
        unsigned mask;
        if (!XQueryPointer(display, top, &root, &client, &x, &y, &wx, &wy, &mask)) break;
        top = client;
    }
    return false;
}

static bool blocked(Window *child) {
    Window root;
    int x, y, wx, wy;
    unsigned mask;
    return dragging || paused ||
        !XQueryPointer(display, DefaultRootWindow(display), &root, child, &x, &y, &wx, &wy, &mask) ||
        (mask & ~(LockMask | Mod2Mask | Button4Mask | Button5Mask)) || on_bar(*child);
}

static int raw_event(XIRawEvent *e) {
    bool motion = e->evtype == XI_RawMotion;
    if (!motion && e->detail == 1) {
        dragging = e->evtype == XI_RawButtonPress;
        if (dragging) {
            pending_selection = false;
            return CANCEL;
        }
        if (pending_selection) {
            pending_selection = false;
            return SELECTED;
        }
    }
    if (!motion && (e->evtype != XI_RawButtonPress || (e->detail != 4 && e->detail != 5))) return WAKE;
    for (int i = 0; i < count; ++i) {
        XIDeviceInfo *dev = &devices[i];
        if (dev->deviceid != e->sourceid || dev->use != XISlavePointer) continue;
        if (strstr(dev->name, "XTEST")) return WAKE;
        int delta = e->detail == 4 ? -120 : 120, step = 120;
        bool axis = false;
        for (int j = 0; j < dev->num_classes; ++j) {
            if (dev->classes[j]->type != XIScrollClass) continue;
            XIScrollClassInfo *a = (XIScrollClassInfo *)dev->classes[j];
            if (a->scroll_type != XIScrollTypeVertical) continue;
            int k = a->number;
            // Ignore emulated button presses for devices reporting smooth motion.
            if (!motion || k < 0 || k >= e->valuators.mask_len * 8 ||
                !XIMaskIsSet(e->valuators.mask, k) || a->increment == 0) return WAKE;
            int offset = 0;
            for (int b = 0; b < k; ++b) if (XIMaskIsSet(e->valuators.mask, b)) ++offset;
            double units = e->valuators.values[offset] * 120.0 / a->increment;
            if (!(units >= -12000 && units <= 12000)) return WAKE;
            delta = (int)(units + (units < 0 ? -0.5 : 0.5));
            axis = true;
            break;
        }
        if ((motion && !axis) || !delta) return WAKE;
        fields[0] = delta;
        fields[1] = step;
        fields[2] = e->sourceid;
        Window child;
        fields[3] = blocked(&child);
        return SCROLL;
    }
    return WAKE;
}

int32_t bite_emit(int32_t clicks, int32_t glide) {
    static Window target;
    Window child;
    if (dry || !clicks || clicks < -64 || clicks > 64 || blocked(&child)) return 0;
    if (glide && child != target) return 0;
    target = child;
    int button = clicks < 0 ? 4 : 5;
    for (int i = 0; i < abs(clicks); ++i) {
        XTestFakeButtonEvent(display, button, True, CurrentTime);
        XTestFakeButtonEvent(display, button, False, CurrentTime);
    }
    XFlush(display);
    return 1;
}

static int dispatch(XEvent *e) {
    if (e->type == fixes + XFixesSelectionNotify) {
        if (dragging) {
            pending_selection = true;
            return CANCEL;
        }
        return SELECTED;
    }
    if (e->type == GenericEvent && e->xcookie.extension == opcode && XGetEventData(display, &e->xcookie)) {
        int event = WAKE;
        if (e->xcookie.evtype == XI_HierarchyChanged || e->xcookie.evtype == XI_DeviceChanged)
            refresh_devices();
        else event = raw_event(e->xcookie.data);
        XFreeEventData(display, &e->xcookie);
        return event;
    }
    return clipboard_event(e);
}

int32_t bite_next(int64_t deadline) {
    if (interrupted) return STOP;
    int64_t expiry = clipboard_deadline();
    if (expiry && (!deadline || expiry < deadline)) deadline = expiry;
    struct pollfd fds[] = {{ConnectionNumber(display), POLLIN, 0}, {wake[0], POLLIN, 0}, {server, POLLIN, 0}};
    int64_t left = deadline - bite_now();
    int timeout = !deadline ? -1 : left <= 0 ? 0 : left > 60000 ? 60000 : (int)left;
    int rc = poll(fds, 3, XPending(display) ? 0 : timeout);
    if (rc < 0) return errno == EINTR ? WAKE : STOP;
    if (interrupted || fds[1].revents) return STOP;
    if (fds[2].revents & POLLIN) return channel_request();
    if (XPending(display)) {
        XEvent e;
        XNextEvent(display, &e);
        return dispatch(&e);
    }
    return WAKE;
}
