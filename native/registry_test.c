#include "registry.h"
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>

static uint64_t token;
static atomic_bool done;
static void *closer(void *unused) {
    (void)unused;
    assert(retire(token));
    atomic_store(&done, true);
    return NULL;
}
int main(void) {
    token = publish(EVP_PKEY_new(), 1);
    assert(token && live_count() == 1);
    assert(!acquire(token, 2));
    struct lease *held = acquire(token, 1);
    assert(held && leased_key(held));
    pthread_t thread;
    assert(pthread_create(&thread, NULL, closer, NULL) == 0);
    while (!is_closing(token)) sched_yield();
    assert(!acquire(token, 1));
    assert(!atomic_load(&done));
    drop(held);
    assert(pthread_join(thread, NULL) == 0);
    assert(atomic_load(&done) && live_count() == 0);
    assert(!retire(token));

    uint64_t ids[CAPACITY];
    for (int i=0; i<CAPACITY; i++) {
        ids[i] = publish(EVP_PKEY_new(), 1);
        assert(ids[i] && ids[i] != token);
    }
    assert(!acquire(token, 1));
    EVP_PKEY *extra = EVP_PKEY_new();
    assert(!publish(extra, 1));
    EVP_PKEY_free(extra);
    for (int i=0; i<CAPACITY; i++) assert(retire(ids[i]));
    assert(live_count() == 0);
}
