// Throwaway Day-0 instrument. Never install as a desktop service.
#define _GNU_SOURCE
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/extensions/XInput2.h>
#include <X11/extensions/XTest.h>
#include <X11/extensions/Xfixes.h>
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopped;
static int conflict;
static int xi_opcode;
static int device;
static int xi;
static Window target;
static unsigned modifiers[] = {0, LockMask, Mod2Mask, LockMask | Mod2Mask};

static void stop(int sig) { stopped = sig; }

static int x_error(Display *d, XErrorEvent *event) {
    (void)d;
    conflict = event->error_code;
    return 0;
}

static int virtual_display(Display *d) {
    struct ucred peer;
    socklen_t size = sizeof peer;
    char path[64], name[32];
    if (getsockopt(ConnectionNumber(d), SOL_SOCKET, SO_PEERCRED, &peer, &size))
        return 0;
    snprintf(path, sizeof path, "/proc/%d/comm", peer.pid);
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    int ok = fgets(name, sizeof name, f) && !strcmp(name, "Xvfb\n");
    fclose(f);
    return ok;
}

static void grab(Display *d, int button, int enable) {
    unsigned char bits[XIMaskLen(XI_ButtonRelease)] = {0};
    XISetMask(bits, XI_ButtonPress);
    XISetMask(bits, XI_ButtonRelease);
    XIEventMask mask = {device, sizeof bits, bits};
    for (unsigned i = 0; i < sizeof modifiers / sizeof modifiers[0]; i++) {
        XIGrabModifiers mod = {(int)modifiers[i], 0};
        if (xi && enable) {
            if (XIGrabButton(d, device, button, target, None, GrabModeAsync,
                             GrabModeAsync, False, &mask, 1, &mod) || mod.status)
                conflict = BadAccess;
        } else if (xi) {
            XIUngrabButton(d, device, button, target, 1, &mod);
        } else if (enable) {
            XGrabButton(d, button, modifiers[i], target, False,
                        ButtonPressMask | ButtonReleaseMask,
                        GrabModeAsync, GrabModeAsync, None, None);
        } else {
            XUngrabButton(d, button, modifiers[i], target);
        }
    }
}

static int release(Display *d, XEvent *e) {
    if (!xi && e->type == ButtonRelease) return e->xbutton.button;
    if (e->type != GenericEvent || e->xcookie.extension != xi_opcode ||
        !XGetEventData(d, &e->xcookie)) return 0;
    int button = e->xcookie.evtype == XI_ButtonRelease
        ? ((XIDeviceEvent *)e->xcookie.data)->detail : 0;
    XFreeEventData(d, &e->xcookie);
    return button;
}

static int observe(Display *d) {
    int base, err;
    if (!XFixesQueryExtension(d, &base, &err)) return 2;
    Window root = DefaultRootWindow(d);
    XFixesSelectSelectionInput(d, root, XA_PRIMARY, XFixesSetSelectionOwnerNotifyMask);
    unsigned char bits[XIMaskLen(XI_RawButtonRelease)] = {0};
    XISetMask(bits, XI_RawButtonRelease);
    XIEventMask mask = {XIAllMasterDevices, sizeof bits, bits};
    XISelectEvents(d, root, &mask, 1);
    XSync(d, False);
    puts("ready");
    fflush(stdout);
    for (;;) {
        XEvent e;
        XNextEvent(d, &e);
        if (e.type == base + XFixesSelectionNotify) putchar('P');
        if (e.type == GenericEvent && e.xcookie.extension == xi_opcode &&
            XGetEventData(d, &e.xcookie)) {
            if (e.xcookie.evtype == XI_RawButtonRelease &&
                ((XIRawEvent *)e.xcookie.data)->detail == Button1) putchar('R');
            XFreeEventData(d, &e.xcookie);
        }
        fflush(stdout);
    }
}

static void inventory(Display *d) {
    int n = 0, both = 0;
    XIDeviceInfo *dev = XIQueryDevice(d, XIAllDevices, &n);
    for (int i = 0; i < n; i++) {
        if (dev[i].use != XISlavePointer || !dev[i].enabled) continue;
        int horizontal = 0, vertical = 0;
        for (int j = 0; j < dev[i].num_classes; j++) {
            if (dev[i].classes[j]->type != XIScrollClass) continue;
            XIScrollClassInfo *axis = (XIScrollClassInfo *)dev[i].classes[j];
            horizontal |= axis->scroll_type == XIScrollTypeHorizontal;
            vertical |= axis->scroll_type == XIScrollTypeVertical;
        }
        both += horizontal && vertical;
    }
    XIFreeDeviceInfo(dev);
    printf("dual-axis pointers=%d primary=%s clipboard=%s manager=%s\n", both,
           XGetSelectionOwner(d, XA_PRIMARY) ? "owned" : "free",
           XGetSelectionOwner(d, XInternAtom(d, "CLIPBOARD", False)) ? "owned" : "free",
           XGetSelectionOwner(d, XInternAtom(d, "CLIPBOARD_MANAGER", False))
               ? "present" : "absent");
}

// Probe only the unmodified vertical buttons, releasing each immediately.
static int conflicts(Display *d, Window window) {
    XSetErrorHandler(x_error);
    int busy = 0;
    for (int button = 4; button <= 5; ++button) {
        conflict = 0;
        XGrabButton(d, button, 0, window, False, ButtonPressMask | ButtonReleaseMask,
                    GrabModeAsync, GrabModeAsync, None, None);
        XUngrabButton(d, button, 0, window);
        XSync(d, False);
        if (conflict == BadAccess) ++busy;
        else if (conflict) return 2;
    }
    printf("%d\n", busy);
    return 0;
}

static int inside(Display *d, Window w) {
    Window root, child;
    XWindowAttributes attr;
    int rx, ry, x, y, revert;
    unsigned state;
    Window focus;
    XGetInputFocus(d, &focus, &revert);
    if (focus != w || !XGetWindowAttributes(d, w, &attr)) return 0;
    return XQueryPointer(d, w, &root, &child, &rx, &ry, &x, &y, &state) &&
           x >= 0 && y >= 0 && x < attr.width && y < attr.height;
}

static int physical(Display *d, Window w) {
    int n = 0;
    XIDeviceInfo *devices = XIQueryDevice(d, XIAllDevices, &n);
    if (!devices || n < 1) return 2;
    struct Sample { int buttons, bursts; double motion, increment, first; Time last; };
    struct Sample *ticks = calloc((size_t)n, sizeof *ticks);
    if (!ticks) return 2;
    unsigned char bits[XIMaskLen(XI_RawMotion)] = {0};
    XISetMask(bits, XI_RawMotion);
    XISetMask(bits, XI_RawButtonPress);
    XIEventMask mask = {XIAllMasterDevices, sizeof bits, bits};
    XISelectEvents(d, DefaultRootWindow(d), &mask, 1);
    XSync(d, False);
    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    puts("ready");
    fflush(stdout);
    const pid_t parent = getppid();
    const time_t end = time(NULL) + 45;
    struct pollfd fd = {ConnectionNumber(d), POLLIN, 0};
    while (!stopped && getppid() == parent && time(NULL) < end) {
        if (!XPending(d)) {
            if (poll(&fd, 1, 100) < 0 && errno != EINTR) return 2;
            continue;
        }
        XEvent e;
        XNextEvent(d, &e);
        if (e.type != GenericEvent || e.xcookie.extension != xi_opcode ||
            !XGetEventData(d, &e.xcookie)) continue;
        if (e.xcookie.evtype == XI_RawButtonPress || e.xcookie.evtype == XI_RawMotion) {
            XIRawEvent *raw = e.xcookie.data;
            int motion = e.xcookie.evtype == XI_RawMotion;
            if (motion || raw->detail == 5) {
                for (int i = 0; i < n; ++i) {
                    XIDeviceInfo *dev = &devices[i];
                    if (dev->deviceid != raw->sourceid || dev->use != XISlavePointer ||
                        strstr(dev->name, "XTEST")) continue;
                    for (int j = 0; j < dev->num_classes; ++j) {
                        if (dev->classes[j]->type != XIScrollClass) continue;
                        XIScrollClassInfo *axis = (XIScrollClassInfo *)dev->classes[j];
                        if (axis->scroll_type != XIScrollTypeVertical) continue;
                        int number = axis->number;
                        if (motion && (number < 0 || number >= raw->valuators.mask_len * 8 ||
                                       !XIMaskIsSet(raw->valuators.mask, number))) continue;
                        if (!inside(d, w)) break;
                        ticks[i].increment = axis->increment;
                        if (motion) {
                            int index = 0;
                            for (int k = 0; k < number; ++k)
                                if (XIMaskIsSet(raw->valuators.mask, k)) ++index;
                            double value = raw->valuators.values[index];
                            if (value * axis->increment > 0) {
                                struct Sample *sample = &ticks[i];
                                if (!sample->bursts || (unsigned)(raw->time - sample->last) >= 300)
                                    ++sample->bursts;
                                if (sample->bursts == 1) sample->first += value;
                                sample->last = raw->time;
                                sample->motion += value;
                            }
                        } else {
                            ++ticks[i].buttons;
                        }
                        break;
                    }
                }
            }
        }
        XFreeEventData(d, &e.xcookie);
    }
    for (int i = 0; i < n; ++i)
        if (ticks[i].buttons || ticks[i].motion)
            printf("%d,%.6f,%.6f ", ticks[i].buttons, ticks[i].motion, ticks[i].increment);
    putchar('\n');
    for (int i = 0; i < n; ++i)
        if (ticks[i].buttons || ticks[i].motion)
            printf("%d,%.6f ", ticks[i].bursts, ticks[i].first);
    putchar('\n');
    free(ticks);
    XIFreeDeviceInfo(devices);
    return 0;
}

int main(int argc, char **argv) {
    Display *d = XOpenDisplay(NULL);
    int ev, err, major = 2, minor = 1;
    if (!d || argc < 2 || !XQueryExtension(d, "XInputExtension", &xi_opcode, &ev, &err)
        || XIQueryVersion(d, &major, &minor) != Success) return 2;
    if (!strcmp(argv[1], "inventory")) {
        inventory(d);
        XCloseDisplay(d);
        return 0;
    }
    if (argc == 3 && !strcmp(argv[1], "conflicts"))
        return conflicts(d, strtoul(argv[2], NULL, 10));
    if (argc == 3 && !strcmp(argv[1], "physical"))
        return physical(d, strtoul(argv[2], NULL, 10));
    if (!virtual_display(d)) return 2;
    if (!strcmp(argv[1], "observe")) return observe(d);
    xi = !strcmp(argv[1], "xi");
    if (argc != 3 || (!xi && strcmp(argv[1], "core"))) return 2;
    int count = 0;
    XIDeviceInfo *masters = XIQueryDevice(d, XIAllMasterDevices, &count);
    for (int i = 0; i < count; ++i) {
        if (masters[i].use != XIMasterPointer || !masters[i].enabled) continue;
        if (device) return 2;
        device = masters[i].deviceid;
    }
    XIFreeDeviceInfo(masters);
    if (!device) return 2;
    target = strtoul(argv[2], NULL, 10);
    XSetErrorHandler(x_error);
    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    grab(d, 4, 1);
    grab(d, 5, 1);
    XSync(d, False);
    if (conflict) return 3;
    puts("ready");
    fflush(stdout);
    struct pollfd fd = {ConnectionNumber(d), POLLIN, 0};
    // Abort runaway amplification even when a server behaves unexpectedly.
    unsigned limit = 512;
    while (!stopped && !conflict && limit) {
        if (!XPending(d)) {
            int rc = poll(&fd, 1, 250);
            if (rc < 0 && errno != EINTR) break;
            continue;
        }
        XEvent event;
        XNextEvent(d, &event);
        int button = release(d, &event);
        if (button != 4 && button != 5) continue;
        --limit;
        // The active grab ended at release. Exclude this client's own replay.
        XGrabServer(d);
        grab(d, button, 0);
        for (int i = 0; i < 7; i++) {
            XTestFakeButtonEvent(d, button, True, CurrentTime);
            XTestFakeButtonEvent(d, button, False, CurrentTime);
        }
        grab(d, button, 1);
        XUngrabServer(d);
        XFlush(d);
    }
    grab(d, 4, 0);
    grab(d, 5, 0);
    XCloseDisplay(d);
    return !limit || conflict ? 4 : 0;
}
