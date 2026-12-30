# Architecture decision log

All decisions below apply to the 28 December 2026 pilot. Revisit them before preregistration.

## ADR 01 — Separate ownership from cryptographic correctness

All three implementations use existing provider operations. The public contract has no argument accepting arbitrary private bytes. Open sessions using generation or a test origin. Independent JDK providers verify signatures and encapsulate against public keys. Agreement tests check the returned shared secrets without displaying them. A common API does not make BC and OpenSSL equivalent implementations.

## ADR 02 — Use a bounded generational registry

A Java long stores the slot in its low 32 bits and a positive generation in its high bits. Reuse increments the generation and retires a slot before signed overflow. IDs are local, predictable identifiers. JNI receives no pointer. A lookup checks generation, operation type and admission state under the short registry lock.

A lease counts both running calls and calls waiting on the per-key mutex. The registry lock is released before waiting on that mutex or performing crypto. Close changes the entry to closing and waits on a condition variable for zero users. It detaches the key, keeps the slot unavailable during free, then permits reuse. The public Java monitor serializes calls for a single session in every backend. A second Java close waits and sees the prior outcome. A stale native release fails. Separate sessions remain independent.

The native CTest deliberately holds a lease while another thread closes the slot. This exercises the lower-level invariant independently of Java serialization. The separate test process uses empty EVP containers for ownership checks, with no real secrets.

## ADR 03 — Keep managed and byte-passing baselines explicit

The B implementation transfers a freshly generated encoding to Java for ownership and parses again on each use. The C implementation retains a provider key across calls. Differences include repeated parsing, provider checks, allocation, synchronization and key reuse. Only a separate ablation could isolate the cost of copying. The managed importer and byte-passing importer read files in Java. C opens the file natively from a runner-created private directory and validates permissions.

## ADR 04 — Keep instrumentation outside timed claims

Every diagnostic worker loads the JNI library and BC before T0 so the registry count is available even in A. Loading the bridge does not perform private operations in A. T2 is between calls. T3 follows correctness checks. T5 records a request and observation window. Counters are sequential samples. T6 adds unrelated allocation pressure. The fixed order, single trial per cell, shared host, diagnostic allocation and repeated test ciphertext preclude publication-level performance inference.

## ADR 05 — Compact first milestone

For now one Java source set keeps the package-private JNI surface small. Native ownership is a separate C translation unit. Scripts coordinate temporary fixtures and isolated workers. Later JMH benchmarks must have a separate source set and must not run diagnostics inside timed calls.

## ADR 06 — Separate diagnostic and timed binaries

CMake builds an ordinary JNI library and a diagnostic variant in a different directory. Only the latter instruments the completed inbound DER copy in from_java with thread-local counts. The worker uses a single caller thread. No token, address or content is logged. A separate process per trial resets counters and prevents either library from shadowing the other. This provides a narrow observable endpoint.

## ADR 07 — Separate qualification from replication

Use short, randomized, independent JMH forks to test every timing condition. Use a different set of six lifecycle cells for 30-block repetition. Block-level intervals are descriptive. No fork-level inference from repeated operations within a JVM. The ownership study measures Java-to-native transfers and session lifetime separately from rotation latency.

## ADR 08 — Make the demonstration portable

The checked Gradle route remains available. An alternative direct javac and JUnit-console runner consumes the same pinned artifacts, avoiding a wrapper bootstrap where the distribution host times out. Both routes require the native library and isolated test fixtures. The HTML dashboard embeds evidence locally and makes no web requests.

## ADR 09 — Recover interrupted jobs without persisting private keys

Atomic checksum files record completed JMH forks and completed blocks. A restart preserves finished forks and replays an incomplete diagnostic phase in full, using newly created matched import fixtures. The partially executed phase is kept separately for auditing. This protects the paired design without keeping a private fixture across attempts. File hashes detect accidental changes and do not authenticate an untrusted host. A project-level lock prevents overlapping measured builds through run.sh.

## ADR 10 — Bind each reported result to an observed cohort

Keep the frozen paper and poster with their original measurements. Generate a separate appendix and summary archive directly from verified records for each completed analysis. Check the collector and fork configuration as well as the output count. Use median within-block ratios for performance. Suppress interval estimates for fewer than ten blocks. Do not silently pool small calibration cohorts, new runs or different machines.
