#ifndef BITE_INTERNAL_H
#define BITE_INTERNAL_H
#include <X11/Xlib.h>
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

#define MAX_BYTES (4 * 1024 * 1024)
enum EventType { STOP, SCROLL, SELECTED, CANCEL, RECEIVED, PAUSE, RESUME, PUT, WAKE };
extern Display *display;
extern Window window;
extern int limit;
extern bool paused, dry;
extern int fields[4];

int64_t bite_now(void);
int32_t bite_valid(const unsigned char *, size_t);
void bite_cancel(void);
void clipboard_init(void);
void clipboard_close(void);
int clipboard_event(XEvent *);
int64_t clipboard_deadline(void);
int clipboard_put(unsigned char *, size_t);
void clipboard_handoff(void);
int channel_open(void);
int channel_request(void);
void channel_close(void);
#endif
