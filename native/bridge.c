#include <jni.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <openssl/err.h>
#include <openssl/provider.h>
#include <openssl/x509.h>
#include "registry.h"

enum { SIGN = 1, KEM = 2, MAX_DER = 16384, MAX_MESSAGE = 1 << 20 };
static const char *const query = "provider=default";
#define API(method) Java_lab_pqc_Bridge_##method
#define ENV JNIEnv *env, jclass unused __attribute__((unused))

static void fail(JNIEnv *env, const char *type, const char *message) {
    ERR_clear_error();
    if ((*env)->ExceptionCheck(env)) return;
    jclass error = (*env)->FindClass(env, type);
    if (error) (*env)->ThrowNew(env, error, message);
}
static void crypto_error(JNIEnv *env) {
    fail(env, "java/security/ProviderException", "OpenSSL operation failed");
}
static void invalid(JNIEnv *env) {
    fail(env, "java/lang/IllegalArgumentException", "Invalid algorithm or input");
}
static void denied(JNIEnv *env) {
    fail(env, "java/lang/IllegalStateException", "Unknown, closing or wrong-type handle");
}
static const char *name(int alg) {
    return alg == SIGN ? "ML-DSA-65" : alg == KEM ? "ML-KEM-768" : NULL;
}

#ifdef PQC_DIAGNOSTIC
#include <malloc.h>
// Single-threaded diagnostic worker. Track completed Java->C DER transfers only.
static _Thread_local jlong submissions, submitted_bytes;
JNIEXPORT jlong JNICALL Java_lab_pqc_Trial_submissions(ENV) { (void)env; return submissions; }
JNIEXPORT jlong JNICALL Java_lab_pqc_Trial_submittedBytes(ENV) { (void)env; return submitted_bytes; }
JNIEXPORT jlong JNICALL Java_lab_pqc_Trial_allocatorBytes(ENV) {
    (void)env;
    struct mallinfo2 info = mallinfo2();
    return (jlong)info.uordblks + (jlong)info.hblkhd;
}
#endif

static jbyteArray copy_out(JNIEnv *env, const unsigned char *data, size_t len) {
    if (!data || len == 0 || len > MAX_DER) { crypto_error(env); return NULL; }
    jbyteArray out = (*env)->NewByteArray(env, (jsize)len);
    if (out) (*env)->SetByteArrayRegion(env, out, 0, (jsize)len, (const jbyte *)data);
    return out;
}

static EVP_PKEY *generate(int alg) {
    EVP_PKEY_CTX *ctx = EVP_PKEY_CTX_new_from_name(NULL, name(alg), query);
    EVP_PKEY *key = NULL;
    if (ctx && EVP_PKEY_keygen_init(ctx) > 0 && EVP_PKEY_generate(ctx, &key) <= 0) {
        EVP_PKEY_free(key);
        key = NULL;
    }
    EVP_PKEY_CTX_free(ctx);
    return key;
}

static EVP_PKEY *decode(int alg, const unsigned char *data, size_t len) {
    const unsigned char *cursor = data;
    PKCS8_PRIV_KEY_INFO *info = d2i_PKCS8_PRIV_KEY_INFO(NULL, &cursor, (long)len);
    EVP_PKEY *key = NULL;
    if (info && cursor == data + len) key = EVP_PKCS82PKEY_ex(info, NULL, query);
    PKCS8_PRIV_KEY_INFO_free(info);
    if (key && !EVP_PKEY_is_a(key, name(alg))) {
        EVP_PKEY_free(key);
        key = NULL;
    }
    return key;
}

// Fixed test-only directory under an isolated, trusted working directory.
static EVP_PKEY *fixture(int alg) {
    int dir = open("test-fixtures", O_DIRECTORY | O_NOFOLLOW | O_RDONLY | O_CLOEXEC);
    if (dir < 0) return NULL;
    struct stat st;
    int fd = -1;
    if (fstat(dir, &st) == 0 && st.st_uid == geteuid() && !(st.st_mode & 077))
        fd = openat(dir, alg == SIGN ? "ML-DSA-65.der" : "ML-KEM-768.der",
                    O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    close(dir);
    if (fd < 0) return NULL;
    EVP_PKEY *key = NULL;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
        && !(st.st_mode & 077) && st.st_size > 0 && st.st_size <= MAX_DER) {
        size_t len = (size_t)st.st_size;
        unsigned char *tmp = OPENSSL_malloc(len);
        if (tmp && read(fd, tmp, len) == (ssize_t)len) key = decode(alg, tmp, len);
        OPENSSL_clear_free(tmp, len);
    }
    close(fd);
    return key;
}

static jbyteArray public_der(JNIEnv *env, EVP_PKEY *key) {
    unsigned char *spki = NULL;
    int n = i2d_PUBKEY(key, &spki);
    jbyteArray result = NULL;
    if (n > 0) result = copy_out(env, spki, (size_t)n);
    else crypto_error(env);
    OPENSSL_free(spki);
    return result;
}

static jbyteArray operate(JNIEnv *env, EVP_PKEY *key, int alg, jbyteArray input) {
    if (!input) { invalid(env); return NULL; }
    jsize n = (*env)->GetArrayLength(env, input);
    if ((alg == KEM && n != 1088) || n > MAX_MESSAGE) { invalid(env); return NULL; }
    size_t alloc = n ? (size_t)n : 1;
    unsigned char *data = OPENSSL_malloc(alloc);
    if (!data) { crypto_error(env); return NULL; }
    if (n) (*env)->GetByteArrayRegion(env, input, 0, n, (jbyte *)data);
    unsigned char output[3309];
    size_t len = sizeof(output);
    jbyteArray result = NULL;
    bool ok = false;
    if ((*env)->ExceptionCheck(env)) goto cleanup;
    if (alg == SIGN) {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        ok = ctx && EVP_DigestSignInit_ex(ctx, NULL, NULL, NULL, query, key, NULL) > 0
            && EVP_DigestSign(ctx, output, &len, data, (size_t)n) > 0 && len == 3309;
        EVP_MD_CTX_free(ctx);
    } else {
        EVP_PKEY_CTX *ctx = EVP_PKEY_CTX_new_from_pkey(NULL, key, query);
        ok = ctx && EVP_PKEY_decapsulate_init(ctx, NULL) > 0
            && EVP_PKEY_decapsulate(ctx, output, &len, data, (size_t)n) > 0 && len == 32;
        EVP_PKEY_CTX_free(ctx);
    }
    if (ok) result = copy_out(env, output, len);
    else crypto_error(env);
cleanup:
    OPENSSL_cleanse(output, sizeof(output));
    OPENSSL_clear_free(data, alloc);
    return result;
}

JNIEXPORT jstring JNICALL API(version)(ENV) {
    return (*env)->NewStringUTF(env, OpenSSL_version(OPENSSL_VERSION));
}

// Only design B encodes freshly generated private keys for Java ownership.
JNIEXPORT jbyteArray JNICALL API(generateBytes)(ENV, jint alg) {
    if (!name(alg)) { invalid(env); return NULL; }
    EVP_PKEY *key = generate(alg);
    PKCS8_PRIV_KEY_INFO *info = key ? EVP_PKEY2PKCS8(key) : NULL;
    unsigned char *bytes = NULL;
    int len = info ? i2d_PKCS8_PRIV_KEY_INFO(info, &bytes) : 0;
    jbyteArray result = NULL;
    if (len > 0) result = copy_out(env, bytes, (size_t)len);
    else crypto_error(env);
    OPENSSL_clear_free(bytes, len > 0 ? (size_t)len : 0);
    PKCS8_PRIV_KEY_INFO_free(info);
    EVP_PKEY_free(key);
    return result;
}

static EVP_PKEY *from_java(JNIEnv *env, int alg, jbyteArray encoded) {
    if (!name(alg) || !encoded) { invalid(env); return NULL; }
    jsize n = (*env)->GetArrayLength(env, encoded);
    if (n < 1 || n > MAX_DER) { invalid(env); return NULL; }
    unsigned char *tmp = OPENSSL_malloc((size_t)n);
    EVP_PKEY *key = NULL;
    if (tmp) {
        (*env)->GetByteArrayRegion(env, encoded, 0, n, (jbyte *)tmp);
        if (!(*env)->ExceptionCheck(env)) {
#ifdef PQC_DIAGNOSTIC
            submissions++;
            submitted_bytes += n;
#endif
            key = decode(alg, tmp, (size_t)n);
        }
        OPENSSL_clear_free(tmp, (size_t)n);
    }
    if (!key) crypto_error(env);
    return key;
}

JNIEXPORT jbyteArray JNICALL API(publicBytes)(ENV, jint alg, jbyteArray encoded) {
    EVP_PKEY *key = from_java(env, alg, encoded);
    if (!key) return NULL;
    jbyteArray result = public_der(env, key);
    EVP_PKEY_free(key);
    return result;
}

JNIEXPORT jbyteArray JNICALL API(useBytes)(ENV, jint alg, jbyteArray encoded, jbyteArray input) {
    EVP_PKEY *key = from_java(env, alg, encoded);
    if (!key) return NULL;
    jbyteArray result = operate(env, key, alg, input);
    EVP_PKEY_free(key);
    return result;
}

JNIEXPORT jlong JNICALL API(open)(ENV, jint alg, jboolean from_fixture) {
    if (!name(alg)) { invalid(env); return 0; }
    EVP_PKEY *key = from_fixture ? fixture(alg) : generate(alg);
    if (!key) { crypto_error(env); return 0; }
    uint64_t token = publish(key, alg);
    if (!token) {
        EVP_PKEY_free(key);
        fail(env, "java/lang/IllegalStateException", "No native slot available");
    }
    return (jlong)token;
}
JNIEXPORT jbyteArray JNICALL API(publicHandle)(ENV, jlong id, jint alg) {
    struct lease *entry = acquire((uint64_t)id, alg);
    if (!entry) { denied(env); return NULL; }
    jbyteArray result = public_der(env, leased_key(entry));
    drop(entry);
    return result;
}
JNIEXPORT jbyteArray JNICALL API(useHandle)(ENV, jlong id, jint alg, jbyteArray input) {
    struct lease *entry = acquire((uint64_t)id, alg);
    if (!entry) { denied(env); return NULL; }
    jbyteArray result = operate(env, leased_key(entry), alg, input);
    drop(entry);
    return result;
}
JNIEXPORT void JNICALL API(release)(ENV, jlong id) {
    if (!retire((uint64_t)id)) denied(env);
}
JNIEXPORT jint JNICALL API(count)(ENV) { (void)env; return live_count(); }
