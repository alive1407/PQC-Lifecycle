/* Test-only translation unit. Affect explicit bridge allocations on this thread
 * without replacing provider allocators or modifying either measured library. */
#include <openssl/crypto.h>
#include <jni.h>
static _Thread_local int countdown, injected;
static void *test_malloc(size_t size) {
    if (countdown > 0 && --countdown == 0) {
        injected++;
        return NULL;
    }
    return OPENSSL_malloc(size);
}
#undef OPENSSL_malloc
#define OPENSSL_malloc(n) test_malloc(n)
#include "../native/bridge.c"

JNIEXPORT void JNICALL Java_lab_pqc_FaultCheck_arm(JNIEnv *env, jclass cls, jint nth) {
    (void)env; (void)cls;
    countdown = nth;
    injected = 0;
}
JNIEXPORT jint JNICALL Java_lab_pqc_FaultCheck_hits(JNIEnv *env, jclass cls) {
    (void)env; (void)cls;
    return injected;
}
