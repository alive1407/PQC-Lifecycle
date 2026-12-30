#include "registry.h"
#include <pthread.h>
#include <limits.h>

struct lease {
    uint32_t generation;
    int algorithm;
    bool closing;
    unsigned users;
    EVP_PKEY *key;
    pthread_mutex_t operation;
};

static struct lease slots[CAPACITY];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t drained = PTHREAD_COND_INITIALIZER;

/* Only while holding lock. No pointer escapes into a Java long. */
static struct lease *lookup(uint64_t token) {
    uint32_t i = (uint32_t)token;
    if (i >= CAPACITY) return NULL;
    struct lease *s = &slots[i];
    return s->key && s->generation == (token >> 32) ? s : NULL;
}

uint64_t publish(EVP_PKEY *key, int algorithm) {
    if (!key) return 0;
    uint64_t token = 0;
    pthread_mutex_lock(&lock);
    for (unsigned i = 0; i < CAPACITY; i++) {
        struct lease *s = &slots[i];
        if (s->key || s->closing || s->generation == INT32_MAX) continue;
        if (s->generation == 0 && pthread_mutex_init(&s->operation, NULL) != 0) break;
        s->generation++;
        s->algorithm = algorithm;
        s->key = key;
        s->closing = false;
        token = ((uint64_t)s->generation << 32) | i;
        break;
    }
    pthread_mutex_unlock(&lock);
    return token;
}

struct lease *acquire(uint64_t token, int algorithm) {
    pthread_mutex_lock(&lock);
    struct lease *s = lookup(token);
    if (!s || s->closing || s->algorithm != algorithm || s->users == UINT_MAX) {
        pthread_mutex_unlock(&lock);
        return NULL;
    }
    s->users++;
    pthread_mutex_unlock(&lock);
    // Count waiters before they queue. Close must drain them too.
    pthread_mutex_lock(&s->operation);
    return s;
}

EVP_PKEY *leased_key(struct lease *s) { return s->key; }

void drop(struct lease *s) {
    pthread_mutex_unlock(&s->operation);
    pthread_mutex_lock(&lock);
    if (--s->users == 0) pthread_cond_broadcast(&drained);
    pthread_mutex_unlock(&lock);
}

bool retire(uint64_t token) {
    pthread_mutex_lock(&lock);
    struct lease *s = lookup(token);
    if (!s || s->closing) {
        pthread_mutex_unlock(&lock);
        return false;
    }
    s->closing = true;
    while (s->users) pthread_cond_wait(&drained, &lock);
    EVP_PKEY *owned = s->key;
    s->key = NULL;
    pthread_mutex_unlock(&lock);
    EVP_PKEY_free(owned);
    pthread_mutex_lock(&lock);
    s->closing = false;
    pthread_mutex_unlock(&lock);
    return true;
}

int live_count(void) {
    int total = 0;
    pthread_mutex_lock(&lock);
    for (int i = 0; i < CAPACITY; i++) total += slots[i].key != NULL || slots[i].closing;
    pthread_mutex_unlock(&lock);
    return total;
}
#ifdef REGISTRY_TEST
bool is_closing(uint64_t token) {
    pthread_mutex_lock(&lock);
    struct lease *s = lookup(token);
    bool result = s && s->closing;
    pthread_mutex_unlock(&lock);
    return result;
}
#endif
