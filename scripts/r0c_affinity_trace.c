/* Optional LD_PRELOAD observer for isolated diagnostics ONLY. Forwards calls
 * unchanged, logs caller backtraces. Never use in dataset staging or training.
 * gcc -shared -fPIC -O0 scripts/r0c_affinity_trace.c -ldl -pthread -o TRACE.so
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <execinfo.h>
#include <fcntl.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <errno.h>

static __thread int logging_call;

static void observe(const char *name, int result, size_t size, const cpu_set_t *mask) {
    const char *path = getenv("R0C_AFFINITY_TRACE");
    if (!path || logging_call) return;
    logging_call = 1;
    int fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0600);
    if (fd >= 0) {
        dprintf(fd, "CALL %s pid=%d tid=%ld result=%d cpus=", name, getpid(), syscall(SYS_gettid), result);
        for (int cpu = 0; cpu < (int)(size * 8); ++cpu)
            if (CPU_ISSET_S(cpu, size, mask)) dprintf(fd, "%d,", cpu);
        dprintf(fd, "\n");
        void *frames[24];
        int count = backtrace(frames, 24);
        backtrace_symbols_fd(frames, count, fd);
        close(fd);
    }
    logging_call = 0;
}

int sched_setaffinity(pid_t pid, size_t size, const cpu_set_t *mask) {
    int (*original)(pid_t, size_t, const cpu_set_t *) = dlsym(RTLD_NEXT, "sched_setaffinity");
    int result = original(pid, size, mask);
    int saved_errno = errno;
    observe("sched_setaffinity", result, size, mask);
    errno = saved_errno;
    return result;
}

int pthread_setaffinity_np(pthread_t thread, size_t size, const cpu_set_t *mask) {
    int (*original)(pthread_t, size_t, const cpu_set_t *) = dlsym(RTLD_NEXT, "pthread_setaffinity_np");
    int result = original(thread, size, mask);
    int saved_errno = errno;
    observe("pthread_setaffinity_np", result, size, mask);
    errno = saved_errno;
    return result;
}
