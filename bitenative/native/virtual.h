#include <stdio.h>
#include <sys/socket.h>

static int virtual_display(Display *d) {
    struct ucred peer;
    socklen_t size = sizeof peer;
    char path[64], name[32];
    if (getsockopt(ConnectionNumber(d), SOL_SOCKET, SO_PEERCRED, &peer, &size))
        return 0;
    if (peer.uid != getuid()) return 0;
    snprintf(path, sizeof path, "/proc/%d/comm", peer.pid);
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    int ok = fgets(name, sizeof name, f) && !strcmp(name, "Xvfb\n");
    fclose(f);
    return ok;
}
