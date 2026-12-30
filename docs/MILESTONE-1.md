# PQC Lifecycle · Key ownership pilot

This Linux research prototype tests how a Java application can sign with ML-DSA-65 and decapsulate with ML-KEM-768 under three ownership models. It uses disposable test keys. It records API behavior, resource counters and session lifetime. These measurements establish when a session can serve calls and when its native slot becomes available for reuse.

## Run from Ubuntu Linux or an Ubuntu terminal under WSL2

Extract this folder onto a Linux filesystem. Open it in VS Code from that terminal. Use Linux binaries for the JDK, compiler and OpenSSL together. You need JDK 25 with JNI headers, OpenSSL 3.5+ including development headers and libcrypto, GCC, GNU Make, CMake 3.28+, Bash, curl, coreutils and Python 3. Use an x86-64 Linux host for comparison with this pilot. Run as a regular user in a trusted, isolated directory.

Check the active toolchain first. If javac is already JDK 25, the following resolves its home.

```bash
export JAVA_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")"
"$JAVA_HOME/bin/javac" -version
openssl version
cmake --version
chmod +x gradlew scripts/*.sh
./scripts/test.sh
./scripts/pilot.sh
```

The first command script downloads two checksum-pinned JARs from Maven Central and uses the Gradle 9.1.0 wrapper. It builds the native library and runs Python, CTest and JUnit tests. Open **build/reports/tests/test/index.html** for the Java report. Running Gradle alone skips CMake and temporary fixture generation. If the wrapper cannot download behind your network proxy, an independently verified Gradle 9.1.0 installation can be selected with `GRADLE=gradle ./scripts/test.sh`. The JARs can also be pre-staged in .deps using the filenames in dependencies.sha256.

The second script starts **12 independent workers** in a fixed order. It uses a 1 GiB Java heap, G1, 100 operations per session, a 2-second window after requesting GC and a 5-second delay after 64 MiB of unrelated allocations. Expect at least 84 seconds of deliberate waits. Each run has a new directory under build/pilots with a manifest, per-condition CSV, GC log, runtime status and a COMPLETE marker only after validation. Treat a missing marker as an incomplete run. Keep these artifacts private.

## Follow one operation

Start at [Pilot.java](../src/main/java/lab/pqc/Pilot.java) and follow [Session.java](../src/main/java/lab/pqc/Session.java). The public contract accepts an algorithm, an ownership model and a generated or imported origin. A session exposes a public key, signing or decapsulation, and close. The KEM output is sensitive and the caller clears its own array.

| Design | Where the private key is held | What happens on use and close |
| --- | --- | --- |
| MANAGED | [Managed.java](../src/main/java/lab/pqc/Managed.java) uses a BC 1.87 provider object | Creates operation state, calls destroy and checks isDestroyed |
| BYTES | A mutable Java PKCS#8 array | [bridge.c](../native/bridge.c) copies and imports on each call, clears native scratch and frees the temporary key. Close clears the Java owner |
| HANDLE | Native OpenSSL key in [registry.c](../native/registry.c) | Java passes an opaque generation and slot token. Close stops admissions, waits for existing leases and frees the native owner |

For imports, an OpenSSL subprocess creates temporary fixtures before the workers run. The handle backend opens only the two fixed fixture names in C. It has no private export method. The byte-passing backend has a separate generation path which cannot take a handle. The managed importer uses PKCS8EncodedKeySpec, which can hold its own copy. Provider internals and JVM copies are outside application accounting.

## How to read a pilot CSV

| Stage | Observation |
| --- | --- |
| T0 | After provider loading, before opening the test session |
| T1 | Session open |
| T2 | Halfway through the batch, after call 50 and before call 51. No claim about activity inside a provider call |
| T3 | All 100 calls completed and checked |
| T4 | Explicit close returned and the session helper returned |
| T5 | A GC request and a fixed observation window. Consult the separate GC log for evidence of collection |
| T6 | Unrelated allocation load and delay completed |

The native_sessions field counts occupied registry slots only. Zero for BYTES does not imply zero native memory. Heap used comes from MemoryMXBean. Peak RSS is Linux VmHWM in KiB, a process high-water mark. Elapsed time includes startup, verification, instrumentation and waits. **Do not use these traces as latency or throughput benchmarks.**

## Scope and evidence

- [Development log](DEVELOPMENT.md) records tool versions, tests, limitations and next milestones.
- [Architecture decisions](DECISIONS.md) explains close semantics, provider differences and telemetry.
- [Security notes](../SECURITY.md) defines trust assumptions and what to keep out of version control.
- Review the included pilot evidence in evidence/ as a functional smoke test. No publication-level inference is supported.

The pilot uses [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) and [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) algorithm names. No independent NIST vector campaign or module validation has been completed. The research baseline remains subject to review.
