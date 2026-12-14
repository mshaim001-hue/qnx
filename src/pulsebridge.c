/*
 * Synthetic scheduling demo, not a pump controller or medical model.
 * A "flow slot" is only an on-time toy callback, not a physical quantity.
 */
#include <errno.h>
#include <inttypes.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

enum { NS_PER_MS=1000000, TICKS=50, PERIOD_MS=20, WINDOW_MS=8,
       LOAD_AT_MS=201, LOAD_FOR_MS=300, APP_PRIO=20, LOOP_PRIO=30 };
static int64_t now_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC,&t)) { perror("clock_gettime"); exit(2); }
    return (int64_t)t.tv_sec*1000000000 + t.tv_nsec;
}
static void until(int64_t t) {
    for (;;) {
        int64_t d=t-now_ns();
        if (d<=0) return;
        struct timespec s={ d/1000000000, d%1000000000 };
        if (nanosleep(&s,NULL) && errno!=EINTR) { perror("nanosleep"); exit(2); }
    }
}
static void fifo(int priority) {
    const struct sched_param p={.sched_priority=priority};
    if (sched_setscheduler(0,SCHED_FIFO,&p)) { perror("sched_setscheduler"); exit(2); }
}
static void burn(int64_t end) {
    while(now_ns()<end) { /* Intentionally busy only in this bounded simulator. */ }
}
/* The supervisor owns and only signals its own synthetic display child. */
static pid_t start_display(int64_t *ready) {
    int ch[2];
    if (pipe(ch)) { perror("display pipe"); exit(2); }
    pid_t child=fork();
    if (child<0) { perror("display fork"); exit(2); }
    if (!child) {
        close(ch[0]);
        const int64_t stamp=now_ns();
        if (write(ch[1],&stamp,sizeof stamp)!=(ssize_t)sizeof stamp) _exit(2);
        close(ch[1]);
        for (;;) pause();
    }
    close(ch[1]);
    if (read(ch[0],ready,sizeof *ready)!=(ssize_t)sizeof *ready) {
        perror("display ready"); exit(2);
    }
    close(ch[0]);
    return child;
}
static void stop_display(pid_t child) {
    int status;
    pid_t w;
    if (kill(child,SIGKILL)) { perror("display kill"); exit(2); }
    do { w=waitpid(child,&status,0); } while(w<0 && errno==EINTR);
    if (w!=child || !WIFSIGNALED(status) || WTERMSIG(status)!=SIGKILL) exit(2);
}
static void supervise(int fd,int64_t begin,int64_t fault) {
    fifo(APP_PRIO);
    int64_t times[2], ready;
    pid_t child=start_display(&ready);
    if (ready>=begin) exit(2);
    until(fault);
    times[0]=now_ns()-begin;
    stop_display(child);
    /* Simulate a visible restart policy, with a 240 ms backoff. */
    until(begin+times[0]+240*NS_PER_MS);
    child=start_display(&ready);
    times[1]=ready-begin;
    if (write(fd,times,sizeof times)!=(ssize_t)sizeof times) exit(2);
    close(fd);
    until(begin+TICKS*PERIOD_MS*NS_PER_MS);
    stop_display(child);
    _exit(0);
}
int main(int argc,char **argv) {
    if (argc!=3 || (strcmp(argv[1],"shared") && strcmp(argv[1],"isolated") && strcmp(argv[1],"kill"))) {
        fputs("usage: pulsebridge shared|isolated|kill <run-id>\n",stderr); return 2;
    }
    char *end=NULL;
    long run=strtol(argv[2],&end,10);
    if (!*argv[2] || *end || run<1 || run>100) return 2;
    const int fault_scene=!strcmp(argv[1],"kill");
    const int isolated=fault_scene || !strcmp(argv[1],"isolated");
    int pipefd[2], monitor=-1;
    if (fault_scene && pipe(pipefd)) { perror("supervisor pipe"); return 2; }
    int64_t begin=now_ns()+250*NS_PER_MS;
    int64_t fault=begin+LOAD_AT_MS*NS_PER_MS;
    int64_t fault_end=fault+LOAD_FOR_MS*NS_PER_MS;
    int64_t seen[TICKS];
    int load_done=0;
    pid_t worker=-1;
    fifo(isolated?LOOP_PRIO:APP_PRIO);
    if (isolated) {
        worker=fork();
        if (worker<0) { perror("fork"); return 2; }
        if (!worker) {
            if (fault_scene) { close(pipefd[0]); supervise(pipefd[1],begin,fault); }
            fifo(APP_PRIO);
            until(fault); burn(fault_end); _exit(0);
        }
    }
    if (fault_scene) { close(pipefd[1]); monitor=pipefd[0]; }
    /* Emit no stdout from the timed loop; serial I/O cannot perturb its timing. */
    for (int i=0;i<TICKS;i++) {
        int64_t due=begin+(int64_t)i*PERIOD_MS*NS_PER_MS;
        if (!isolated && !load_done && due>=fault) {
            until(fault); burn(fault_end); load_done=1;
        }
        until(due);
        seen[i]=now_ns()-begin;
    }
    if (worker>0) {
        int status;
        pid_t w;
        do { w=waitpid(worker,&status,0); } while(w<0 && errno==EINTR);
        if (w!=worker || !WIFEXITED(status) || WEXITSTATUS(status)!=0) {
            fputs("load worker failed\n",stderr); return 2;
        }
    }
    if (fault_scene) {
        int64_t times[2];
        if (read(monitor,times,sizeof times)!=(ssize_t)sizeof times) return 2;
        close(monitor);
        printf("PB_DISPLAY %ld %" PRId64 " %" PRId64 "\n",run,times[0]/1000,times[1]/1000);
    }
    int late=0;
    int64_t gap=0;
    for(int i=0;i<TICKS;i++) {
        int64_t due=(int64_t)i*PERIOD_MS*NS_PER_MS;
        int ok=seen[i]-due<=WINDOW_MS*NS_PER_MS;
        late+=!ok;
        if (i && seen[i]-seen[i-1]>gap) gap=seen[i]-seen[i-1];
        printf("PB_TICK %s %ld %d %" PRId64 " %" PRId64 " %d\n",
               argv[1],run,i,due/1000,seen[i]/1000,ok);
    }
    printf("PB_RESULT %s %ld %d %d %" PRId64 "\n",argv[1],run,TICKS,late,gap/1000);
    if (fflush(stdout)) return 2;
    return 0;
}
