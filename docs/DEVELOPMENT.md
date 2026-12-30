# Development log

## 28 December 2026 — initial Linux pilot

| Component | Locally checked selection |
| --- | --- |
| Host | Debian 13.7, x86-64, Linux 6.18.64 |
| JDK | Amazon Corretto 25.0.5.1+2 LTS, x64 |
| Crypto | OpenSSL 3.5.10 default provider and Bouncy Castle bcprov-jdk18on 1.87 |
| Build | Gradle 9.1.0, CMake 3.28.4, GCC 14.2.0 |
| Tests | JUnit Platform standalone 6.0.3, CTest, Python 3.12.16 unittest |

The starting environment had a Java 21 runtime only. The development tools were staged locally. The pilot differs from the proposed Ubuntu host and the candidate Oracle JDK and CMake patch. Require a new cohort for a changed toolchain. SHA-256 pins for Maven Central artifacts are in dependencies.sha256. The BC JAR matched the [vendor checksum list](https://downloads.bouncycastle.org/java/docs/CHECKSUMS-1.87.csv). Jarsigner verified contents but warned that the JCE signer chain could not be built to a local trust anchor. Do not claim independent certificate-chain validation. The Gradle distribution and wrapper JAR matched published checksums. The wrapper required a locally cached, checksum-verified distribution on this network.

### Implementation sequence and checks

1. The Java acceptance tests initially failed compilation with missing session and bridge types. The native lifecycle test initially lacked its registry header.
2. Added the Java sessions, provider selection, native staging, typed generational handles and cleanup. Compiler warnings were treated as errors. Explicitly acknowledged the restricted JNI load at its one call site.
3. Native CTest passed for draining, denial, bounded capacity, release and stale generations. A separate registry-only AddressSanitizer and UndefinedBehaviorSanitizer check passed with leak detection off. LeakSanitizer could not initialize under the execution environment. Full native leak and race qualification remain open.
4. JUnit exercised generated and imported keys, independent verification, agreement, invalid lengths, wrong-type tokens, stale reuse and concurrent close. Direct BC tests invoked destroy and checked refusal on both origins and both algorithms. All four cases reported isDestroyed true and IllegalStateException on subsequent use. This is a limited follow-up to [BC issue 2366](https://github.com/bcgit/bc-java/issues/2366).
5. Added a diagnostic worker, a controller and CSV validation. Three Python tests cover a synthetic positive and negative registry trace, a missing checkpoint and an outstanding session after close. A clean archived source tree passed the full test script with 13 JUnit invocations, one native CTest and three Python tests.

### Remaining research milestones

- Confirm the target Ubuntu machine, exact dependency lock, provider policy and final NIST test vectors.
- Exercise allocation failures, import failures, missed close, JNI exceptions and independent security review. Qualify native allocation accounting.
- Revisit T2 if an in-operation observation is required. Complete collector and workload coverage.
- Build separate JMH benchmarks, including 1, 4, 16 and 64 threads. Pilot randomization and precision before planning the 30-process blocks. Add pandas analysis only after the data schema is frozen.
- The original recovery, copy count and unique exposed byte hypotheses remain unanswered. No secret recovery or process-dump scanner is included.

Gradle wrapper JAR SHA-256: 76805e32c009c0cf0dd5d206bddc9fb22ea42e84db904b764f3047de095493f3

## 28 December 2026 — Systems evaluation

- Tested the public Milestone 1 interface with a JMH processor build. Added six operation combinations, per-thread state, sample-time and throughput modes and four concurrency levels. Ran all 48 short timing forks before lifecycle trials.
- New synthetic lifecycle controls initially failed on the missing condition generator and validator. Implemented the 48-cell design, diagnostic binary, counters and held and exception controls. Four new validator tests passed alongside three earlier controls.
- Added checksum-identified NIST ACVP subset and damaged import tests. Tested BC ML-DSA verification and ML-KEM decapsulation through all three imports. Direct BC destroy and use refusal reproduced for both origins and algorithms.
- The two build routes ran 18 JUnit cases. CTest passed registry_lifecycle. Five additional aggregate validation tests covered the archived grid, a missing marker, units, duplicate cells and suppression of intervals for a single process.
- Separate diagnostic execution produced 48 survey and 180 repetition processes. Independent aggregation found 1,596 checkpoints and 79,824 checked calls. Held sessions were closed after the last sample. Blocks are identified explicitly in the evidence folders.
- Exercised the live demo and offline dashboard. Local browser automation switched both algorithms, four tabs, all eight diagnostic cases, four thread counts, three performance metrics and narrow viewport widths. Reviewed rendered paper and poster.
- The full extended campaign, complete vector coverage, user-host reproduction of this release and independent security review remain open. No test establishes residue, physical erasure or a security guarantee. The first phase plan and earlier pilot remain historical records.

## 29 December 2026 — Extended orchestration

The short study stays frozen. Added a separate 30-block, 96-cell schedule, integrity checks, interrupt recovery, nonblocking status and automatic analysis. The original multi-hour scratch run was interrupted by workspace maintenance. It is not a completed cohort. A fresh workspace was used for verification. No partial timing result is pooled with archived evidence. A test double exercises interruption and resume on archived one-block data. A temporary synthetic counting test validates the expected denominators and detects a missing fork. Neither is published as experimental evidence. The full measured campaign remains unverified until its completion and coverage checks succeed.

## 29 December 2026 — Evidence and publication pipeline

Added raw JMH reconciliation, collector and protocol validation, rejection tests, cohort-specific results generation, a summary archive with file checksums, and a read-only historical replay. The six new corruption tests failed against the old validator and passed after the audit was added. The export test found missing tables for optional repetitions. Added both tables to the archive only for those runs. All 26 Python tests passed. Reviewed the four printed pages of the qualification appendix. The archived study remains an independent historical cohort. Fresh extended runs write separate report directories.
