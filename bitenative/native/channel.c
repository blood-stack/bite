#define _GNU_SOURCE
#include "internal.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

// A single packet carries the command and, for put, a sealed anonymous file.
// No client can hold the event loop waiting for a second piece of a frame.
static int listener = -1, lockfd = -1;
static struct sockaddr_un address;

static int endpoint(void) {
    char dir[64];
    snprintf(dir, sizeof dir, "/tmp/bite-%lu", (unsigned long)getuid());
    struct stat st;
    if ((mkdir(dir, 0700) && errno != EEXIST) || lstat(dir, &st) ||
        !S_ISDIR(st.st_mode) || st.st_uid != getuid() || (st.st_mode & 077)) return -1;
    const char *name = getenv("DISPLAY");
    if (!name || !*name) return -1;
    unsigned hash = 5381;
    while (*name) hash = hash * 33 + (unsigned char)*name++;
    address.sun_family = AF_UNIX;
    snprintf(address.sun_path, sizeof address.sun_path, "%s/%08x.sock", dir, hash);
    return 0;
}

void channel_close(void) {
    if (listener >= 0) {
        unlink(address.sun_path);
        close(listener);
        listener = -1;
    }
    if (lockfd >= 0) close(lockfd);
    lockfd = -1;
}

int channel_open(void) {
    if (endpoint()) return -1;
    char path[128];
    snprintf(path, sizeof path, "%s.lock", address.sun_path);
    lockfd = open(path, O_CLOEXEC | O_RDWR | O_CREAT | O_NOFOLLOW, 0600);
    if (lockfd < 0 || flock(lockfd, LOCK_EX | LOCK_NB)) return -1;
    listener = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    if (listener < 0) return -1;
    unlink(address.sun_path);
    if (bind(listener, (void *)&address, sizeof address) || listen(listener, 8)) return -1;
    return listener;
}

static int payload(void) {
    int fd = memfd_create("bite", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    if (fd < 0) return -1;
    unsigned char data[16384];
    ssize_t n;
    size_t total = 0;
    while ((n = read(STDIN_FILENO, data, sizeof data)) > 0) {
        total += n;
        if (total > MAX_BYTES || write(fd, data, n) != n) break;
    }
    if (n || !total || fcntl(fd, F_ADD_SEALS, F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW)) {
        close(fd);
        return -1;
    }
    return fd;
}

static int send_command(int sock, unsigned char op) {
    int file = -1;
    struct iovec iov = {&op, 1};
    struct msghdr msg = {.msg_iov = &iov, .msg_iovlen = 1};
    union { struct cmsghdr hdr; char bytes[CMSG_SPACE(sizeof(int))]; } control = {0};
    if (op == PUT) {
        file = payload();
        if (file < 0) return 4;
        msg.msg_control = &control;
        msg.msg_controllen = sizeof control;
        struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
        c->cmsg_level = SOL_SOCKET;
        c->cmsg_type = SCM_RIGHTS;
        c->cmsg_len = CMSG_LEN(sizeof file);
        memcpy(CMSG_DATA(c), &file, sizeof file);
    }
    ssize_t n = connect(sock, (void *)&address, sizeof address) ? -1 :
                sendmsg(sock, &msg, MSG_NOSIGNAL);
    if (file >= 0) close(file);
    unsigned char answer;
    struct pollfd wait = {sock, POLLIN, 0};
    if (n != 1 || poll(&wait, 1, 3000) < 1 || recv(sock, &answer, 1, 0) != 1) return 3;
    return answer;
}

int32_t bite_client(int32_t command) {
    if (endpoint()) return 3;
    int sock = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (sock < 0) return 3;
    struct stat st;
    int answer = lstat(address.sun_path, &st) || !S_ISSOCK(st.st_mode) ? 3 :
                 send_command(sock, command);
    close(sock);
    return answer;
}

static int accept_payload(int fd) {
    struct stat st;
    int required = F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW;
    int seals = fcntl(fd, F_GET_SEALS);
    if (seals < 0 || (seals & required) != required || fstat(fd, &st) ||
        st.st_size < 1 || st.st_size > limit) return 4;
    unsigned char *bytes = malloc(st.st_size);
    if (!bytes || pread(fd, bytes, st.st_size, 0) != st.st_size || !bite_valid(bytes, st.st_size)) {
        free(bytes);
        return 4;
    }
    return clipboard_put(bytes, st.st_size);
}

int channel_request(void) {
    int client = accept4(listener, NULL, NULL, SOCK_CLOEXEC | SOCK_NONBLOCK);
    if (client < 0) return WAKE;
    struct ucred peer;
    socklen_t len = sizeof peer;
    unsigned char op = 0, answer = 4;
    int event = WAKE;
    struct iovec iov = {&op, 1};
    union { struct cmsghdr hdr; char bytes[CMSG_SPACE(2 * sizeof(int))]; } control = {0};
    struct msghdr msg = {.msg_iov = &iov, .msg_iovlen = 1,
                         .msg_control = &control, .msg_controllen = sizeof control};
    // Bound the accept-to-send race without waiting for streamed data.
    struct pollfd ready = {client, POLLIN, 0};
    if (!getsockopt(client, SOL_SOCKET, SO_PEERCRED, &peer, &len) && peer.uid == getuid() &&
        poll(&ready, 1, 20) > 0 && recvmsg(client, &msg, MSG_CMSG_CLOEXEC) == 1) {
        struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
        if (c && c->cmsg_level == SOL_SOCKET && c->cmsg_type == SCM_RIGHTS) {
            size_t count = (c->cmsg_len - CMSG_LEN(0)) / sizeof(int);
            int *files = (int *)CMSG_DATA(c);
            if (count == 1 && op == PUT && !(msg.msg_flags & (MSG_TRUNC | MSG_CTRUNC))) {
                answer = accept_payload(files[0]);
                if (!answer) event = PUT;
            }
            for (size_t i = 0; i < count; ++i) close(files[i]);
        } else if (!c && !(msg.msg_flags & (MSG_TRUNC | MSG_CTRUNC))) {
            if (op == STOP || op == RESUME || op == PAUSE) {
                if (op != STOP) paused = op == PAUSE;
                event = op;
                answer = 0;
            } else if (op == WAKE) answer = paused ? 11 : 10;
        }
    }
    send(client, &answer, 1, MSG_NOSIGNAL);
    close(client);
    return event;
}
