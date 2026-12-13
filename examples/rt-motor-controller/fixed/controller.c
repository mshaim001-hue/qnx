/* Simulated motor/telemetry workload; not connected to a physical controller. */
#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <sys/netmgr.h>
#include <time.h>
#include <unistd.h>

#define CYCLES 500
#define PERIOD_NS 1000000L
static pthread_mutex_t motor_mutex;
static int channel_id, coid;
static unsigned measured;
static uint64_t elapsed_ns[CYCLES];
static unsigned missed_deadlines, ipc_timeouts;
static volatile unsigned checksum;

static uint64_t ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) abort();
    return (uint64_t)t.tv_sec * 1000000000 + (uint64_t)t.tv_nsec;
}

static int send_sample(void) {
    const unsigned sample = 1;
    unsigned reply = 0;
    uint64_t timeout_ns = 20000000;
    if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,
                     NULL, &timeout_ns, NULL) == -1) return -1;
    int rc = MsgSend(coid, &sample, sizeof sample, &reply, sizeof reply);
    if (rc == -1 && errno == ETIMEDOUT) ++ipc_timeouts;
    return rc;
}

static void *server(void *arg) {
    (void)arg;
    for (;;) {
        union { struct _pulse pulse; unsigned sample; } incoming = {0};
        rcvid_t rcvid = MsgReceive(channel_id, &incoming, sizeof incoming, NULL);
        if (rcvid < 0 && errno == EINTR) continue;
        if (rcvid < 0) abort();
        if (rcvid == 0) continue;
        unsigned sample = incoming.sample;
        if (sample == 0) {
            (void)MsgReply(rcvid, 0, &sample, sizeof sample);
            break;
        }
        if (MsgReply(rcvid, 0, &sample, sizeof sample) == -1) continue;
    }
    return NULL;
}

static void *logger(void *arg) {
    (void)arg;
    for (unsigned i=0;i<CYCLES/2;++i) {
        if (pthread_mutex_lock(&motor_mutex) != 0) abort();
        uint64_t until=ns()+160000;
        while (ns()<until) { /* bounded synthetic work */ }
        if (pthread_mutex_unlock(&motor_mutex) != 0) abort();
        (void)nanosleep(&(struct timespec){.tv_nsec=1900000},NULL);
    }
    return NULL;
}

/* RT_LOOP */
static void *motor(void *arg) {
    (void)arg;
    uint64_t release=ns();
    for (unsigned i=0;i<CYCLES;++i) {
        release+=PERIOD_NS;
        struct timespec at={.tv_sec=release/1000000000,.tv_nsec=release%1000000000};
        int wait_rc;
        do { wait_rc=clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&at,NULL); } while(wait_rc==EINTR);
        if (wait_rc!=0) abort();
        if (pthread_mutex_lock(&motor_mutex)!=0) abort();
        unsigned char scratch[64];
        scratch[0]=(unsigned char)i; checksum += scratch[0];
        if (pthread_mutex_unlock(&motor_mutex)!=0) abort();
        if (send_sample()!=0 && errno!=ETIMEDOUT) abort();
        uint64_t end=ns();
        elapsed_ns[measured++]=end>release ? end-release : 0;
        if (end>release+PERIOD_NS) ++missed_deadlines;
    }
    return NULL;
}

static int rt_thread(pthread_t *out, int prio, void *(*fn)(void *)) {
    pthread_attr_t attr;
    int rc=pthread_attr_init(&attr);
    if (rc!=0) return rc;
    struct sched_param param={.sched_priority=prio};
    if (rc==0) rc=pthread_attr_setinheritsched(&attr,PTHREAD_EXPLICIT_SCHED);
    if (rc==0) rc=pthread_attr_setschedpolicy(&attr,SCHED_FIFO);
    if (rc==0) rc=pthread_attr_setschedparam(&attr,&param);
    if (rc==0) rc=pthread_create(out,&attr,fn,NULL);
    (void)pthread_attr_destroy(&attr);
    return rc;
}

static int order(const void *a,const void *b) {
    const uint64_t x=*(const uint64_t *)a,y=*(const uint64_t *)b;
    return (x>y)-(x<y);
}

int main(void) {
    pthread_mutexattr_t attr;
    if (pthread_mutexattr_init(&attr) != 0) return 2;
    if (pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT) != 0) return 2;
    if (pthread_mutex_init(&motor_mutex, &attr) != 0) return 2;
    if (pthread_mutexattr_destroy(&attr) != 0) return 2;
    channel_id=ChannelCreate(0);
    if (channel_id==-1) return 2;
    coid=ConnectAttach(ND_LOCAL_NODE,0,channel_id,_NTO_SIDE_CHANNEL,0);
    if (coid==-1) return 2;
    pthread_t a,b,c;
    if (rt_thread(&a,30,server) || rt_thread(&b,10,logger) || rt_thread(&c,30,motor)) {
        fputs("Cannot create requested SCHED_FIFO threads; verify target permissions.\n",stderr);
        return 2;
    }
    if (pthread_join(c,NULL) || pthread_join(b,NULL)) return 2;
    const unsigned done=0;
    if (MsgSend(coid,&done,sizeof done,NULL,0)==-1 || pthread_join(a,NULL)) return 2; /* qnx-audit:ignore QNX-RT-004 */
    qsort(elapsed_ns,measured,sizeof elapsed_ns[0],order);
    printf("RTSTAT variant=%s cycles=%u period_us=1000 max_latency_us=%.3f p99_latency_us=%.3f jitter_us=%.3f missed_deadlines=%u ipc_timeouts=%u\n",
        VARIANT, measured,elapsed_ns[measured-1]/1000.0,elapsed_ns[(measured*99+99)/100-1]/1000.0,
        (elapsed_ns[measured-1]-elapsed_ns[0])/1000.0,missed_deadlines,ipc_timeouts);
    return 0;
}
