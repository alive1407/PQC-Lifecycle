# Reproduction record

## What the archive contains

| Cohort | Unit and design | Output |
|---|---|---|
| Historical pilot | Twelve independent workers on the earlier baseline. Excluded from the study totals. | evidence/pilot |
| Qualification | One randomized sequence of 48 JMH forks and a separate randomized sequence of 48 lifecycle processes. 61,824 checked operations. | evidence/qualification |
| Repetition | 30 additional randomized blocks of six diagnostic processes. 18,000 checked calls. Only generated keys under G1, 100 operations, normal close. | evidence/repeat |
| Summary | Frozen CSV summaries, per-block effects and the dashboard. | evidence/summary and demo.html |

Each performance condition has exactly one fork per mode. Normal G1 generation at 100 calls appears once in the broad survey and 30 times in the separate repetition. Never pool the survey into the paired analysis. No result here is from the user's Ubuntu laptop. During the short qualification other development work ran on the host. Timing and lifecycle programs ran sequentially. No CPU pinning, frequency controls, warmup convergence analysis or isolation from unrelated system work. The system clock and JVM details are recorded for provenance, not synchronization.

## Pinned and observed versions

| Component | Tested | Compatibility note |
|---|---|---|
| Host | Debian GNU/Linux 13, kernel 6.18.64 x86-64, nine visible CPUs | Linux procfs and glibc needed. The new suite was not run on Ubuntu. |
| Java | Amazon Corretto 25.0.5.1+2-LTS | JDK 25 with JNI headers. Native access explicitly enabled. |
| OpenSSL | 3.5.10 default provider | CMake requires at least 3.5. Confirm the loaded version in trial.log. Use the same prefix for CLI and headers. |
| C | GCC 14.2.0, C17, CMake 3.28.4, pthreads | The diagnostic library uses mallinfo2. No secure-memory mode is requested. |
| Java dependencies | BC 1.87, JUnit Platform standalone 6.0.3, JMH 1.37, jopt-simple 5.0.4, Commons Math 3.6.1 | SHA-256 pins in dependencies.sha256. Both Gradle 9.1.0 and manual JDK builds passed. |
| Analysis | Python 3.12.16, NumPy 2.3.5, pandas 2.2.3 | Install requirements.txt in a virtual environment. |
| Documents | WeasyPrint 70.0, Lato and Liberation Serif fonts | Optional, only required to re-render the supplied paper and poster. Check page count after changing fonts. |

## Verification

In a fresh directory, from the root after extraction, use the existing Ubuntu toolchain. With the custom OpenSSL installation you may set PATH and LD_LIBRARY_PATH explicitly for manual checks outside run.sh.

```bash
sha256sum -c SHA256SUMS
GRADLE=jdk bash run.sh live
python3 scripts/test_analysis.py
bash run.sh report evidence/qualification --repeat evidence/repeat
cmp demo.html build/replay/dashboard.html
```

All code paths that use temporary files assume a trusted local account and private temporary directory. Restrict diagnostics to the provided fixtures. On clean exit runners remove generated DER files. The test resource acvp.properties contains intentionally public NIST example inputs, including two ML-KEM decapsulation test vectors, never deployment material. The vector tests temporarily replace and restore the runner's own disposable fixtures. Use scripts/test.sh or run.sh rather than invoking those JUnit tests in a working directory with real files. scripts/vectors.py records the ACVP commit, exact source file hashes, group IDs and test IDs. Recreating this subset requires the two internalProjection.json files named after their parent folders with .json extensions.

The published JMH details retain primary sampled histograms and throughput iterations. The publisher strips local JVM paths and arguments. Common arguments were native access enabled, the project native directory, -Xms128m -Xmx512m and G1. Timing ran against the original uninstrumented library before adding conditional diagnostic code. The operations, registry and timed JNI path stayed unchanged. Diagnostic binaries include extra methods and transfer counters. Build file hashes differ. Do not expect toolchain-dependent binary hashes to reproduce.

## Evidence dictionary

- stages.csv contains block, randomized order, algorithm, backend, origin, operations, collector, path and seven stage rows. open is observed session state. slots counts occupied or closing registry entries. submissions and submitted_bytes are cumulative from the Java-to-C DER copy site. rss_kib is peak VmHWM, heap_bytes and glibc_bytes are snapshots, gc sums collector counts, elapsed_ns orders observations only.
- gc_events.csv retains collector declarations and System.gc() events. GC counts are not directly comparable across collectors. jmh.csv includes JMH score, unit and sampled percentiles. order indexes jmh_details.json separately from trial order.
- Replaying summary calculations pairs designs by block and algorithm. paired_differences.csv takes the median of C minus the reference at T6. paired_ratios.csv takes the median of C divided by reference for each performance metric. Empty bounds indicate fewer than ten blocks. Resampling uses independent process blocks as units, 10,000 bootstrap samples and percentile limits. Since workload and host conditions can drift, intervals are exploratory.
- Seeds for shuffling are 27031 for the survey (timing shuffle first), and 54031 through 54060 for repetition. They do not seed cryptographic randomness. Generated keys are fresh. Imports share one ephemeral fixture per algorithm and block.
- A completed block marker records worker success. The analyzer separately validates coverage, stages, units, counts and states. Aborted blocks should remain marked incomplete. Archive a failure log, avoid selecting fast results and preregister rerun rules before a confirmatory campaign.
- Quick uses two 300 ms warmups and three 300 ms measurements. Extended uses five 1 s warmups and eight 1 s measurements. Diagnostic waits are 100/100 ms and 2/5 s respectively. Allocation load is 1,024 arrays of 65,536 bytes. E5 injects a caught application exception after a checked operation or retains a strong reference until T6. It does not test unreachability, provider crashes or automatic reclamation.

## Rebuilding the documents

Run `python3 paper/render.py` with WeasyPrint installed and `python3 -m weasyprint paper/poster.html paper/PQC_Poster.pdf`. The text and poster describe only the frozen cohort. The paper renderer reads Tables 3–4 and Figure 2 from evidence/summary. New results require a separate interpretation and a fresh report. The paper is intentionally anonymous. Add only approved author names, acknowledgements, venue formatting and applicable disclosure statements before submitting.
