#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <openssl/evp.h>

#define CAPACITY 256
struct lease;
/* On success ownership transfers. On failure the caller still owns the key. */
uint64_t publish(EVP_PKEY *key, int algorithm);
struct lease *acquire(uint64_t token, int algorithm);
EVP_PKEY *leased_key(struct lease *entry);
void drop(struct lease *entry);
bool retire(uint64_t token);
int live_count(void);
#ifdef REGISTRY_TEST
bool is_closing(uint64_t token);
#endif
