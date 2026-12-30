# Thirty-process study on Ubuntu

## What the command runs

The full profile schedules 30 randomized blocks. Each block contains the same 48 lifecycle cells and 48 timing cells. Each cell has one independent measured process per block. JMH also starts a controller JVM that does not count as a measured fork. This is the existing E1–E6 design, not a full Cartesian product of every possible combination of factors.

| Phase | Conditions in a block | Total measured processes |
|---|---|---:|
| Lifecycle | 2 algorithms × 3 architectures × 8 cases | 1,440 |
| Performance | 2 algorithms × 3 architectures × 4 thread counts × 2 modes | 1,440 |

The eight lifecycle cases are generated G1 keys at 1, 100 and 10,000 operations, imported G1 keys at 1, generated Serial and ZGC keys at 100, and exception and retained-owner controls at 1. There are seven stage observations per successful process. The timing cells use 1, 4, 16 and 64 workers in separate sample-time and throughput forks. Each worker owns a distinct generated key. The schedule does not measure shared-key throughput or vary import origin for timing.

Expected counts after success are 10,080 stage observations and 1,854,720 independently checked cryptographic calls in the lifecycle phase. Do not count iterations, samples or checkpoints as independent process repetitions. These totals are design targets until measured.

## Before starting

Extract into a fresh Linux directory. Use the JDK 25 and OpenSSL 3.5+ environment described in README.md. The runner uses the Linux flock utility from util-linux. Keep the machine plugged in, prevent sleep, avoid unrelated loads and record power settings. Allow much longer than eight hours. Warmups and measurements alone require 1,440 × 13 seconds. The diagnostic waiting windows require another 1,440 × 7 seconds. JVM startup, cryptographic workloads, JIT and file I/O add substantial time.

From the extracted pqc-key-residue directory on the Ubuntu machine, run the following.

```bash
source "$HOME/.pqc-tools/bin/activate"
export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64
export OPENSSL_ROOT_DIR="$HOME/pqc-dependencies/openssl-install"
python3 -m pip install -r requirements.txt
sha256sum -c SHA256SUMS
GRADLE=jdk bash run.sh full 30
```

The JDK path avoids a Gradle distribution download. The first run still needs HTTPS access to Maven Central or the six pinned JARs in .deps. Do not change the project files, toolchain, collector options or binaries mid-run. Do not run a second build or remove build/. Keep the printed Artifacts directory. The examples below use build/study.EXAMPLE as a stand-in for the actual path.

```bash
bash run.sh status build/study.EXAMPLE
# Only after an interruption, in the same project and environment
GRADLE=jdk bash run.sh resume build/study.EXAMPLE
```

A project lock prevents other run.sh builds or measured jobs while this one owns it. Status is read-only. Resume checks the manifest, build fingerprint and schedule, verifies checksums for completed blocks and individual completed timing forks, and archives interrupted outputs under data/interrupted. An interrupted diagnostic phase is rerun as a unit to maintain paired import fixtures. Completed blocks remain intact. This policy requires the original directory and unchanged inputs. It cannot recover deleted storage. No private key is used as a resume checkpoint.

## Interpreting completion

Only treat the run as complete after the command succeeds and the study directory contains FINISHED. The validated results appear in report/. For a completed 30-block extended run, verify full_30 in coverage.json and all 96 rows of coverage.csv. Each row must show 30 processes. Partial artifacts are not experimental conclusions.

- dashboard.html displays median results for each condition across all 30 blocks.
- lifecycle.csv summarizes T0–T6. lifecycle_differences.csv reports median paired handle-minus-reference differences at T6 for every lifecycle case and algorithm, with 95% block-bootstrap intervals. Slots are registry state. They are not estimated private copies.
- performance.csv contains median fork-level latency percentiles and throughput. paired_ratios.csv uses median within-block handle/reference ratios. The percentiles are not pooled across forks.
- The default seed is 27031 plus the zero-based block index. The resampling seed is 991 with 10,000 bootstrap draws. Use exploratory interpretation and report failed attempts. A counter can increase with repeated transfer of identical data. No recovery outcome or erasure guarantee follows.

The bundled paper and dashboard describe the earlier qualification and six-cell replication only. Run the following on the new data for a separate analysis, replacing the example path. Never mix profiles or hosts.

```bash
bash run.sh report build/study.EXAMPLE/data
```

Keep the generated files private until reviewed. The aggregate publisher can strip path metadata from JMH details using `python3 scripts/publish.py build/study.EXAMPLE/data build/review-copy`. The review copy does not contain native binaries, fixtures or benchmark JVM arguments. Record the manifest and protocol with any submission.

## Automated research handoff

Starting with the end-to-end release, the analyzer checks the profile length, schedule, GC collector declarations, T4–T6 observation windows, JMH fork identity and settings, iteration counts and reported percentiles against the underlying records. Each per-block seal covers the JMH raw outputs and the two primary CSV files. Collector declarations are also checked against separate GC logs. Local file hashes detect unintended edits but do not authenticate a hostile host. The controller checks order and trace invariants before sealing a block. Reconciliation against all underlying files occurs during final analysis.

The report folder also contains the following outputs.

- results.html is a printable four-page appendix generated from the specific broad survey or extended cohort. Export it to PDF with the browser's print dialog at A4, with browser headers and footers off and background colors enabled. No online chart service is used.
- results.zip is an allowlisted set of results, a dashboard, environment and coverage metadata, CSVs, a printable appendix, and SHA-256 checksums. When the separate six-condition repetition is supplied, its two tables are also included. The appendix covers only the main cohort. Keep the original raw runtime records privately for verification.
- A report built with the optional --repeat argument displays the additional six-condition cohort separately in the dashboard. Its observations do not change the main cohort's denominators.

After installing requirements.txt, run `bash run.sh verify` to check the release hashes and recompute the historical qualification and six-condition repetition. The command creates no new measurements. Run `python3 -m unittest discover -s scripts -p 'test_*.py'` for the Python tests. Test doubles deliberately exercise interruptions and invalid inputs in disposable directories and never contribute observations.

For long Ubuntu runs use a persistent local terminal or a terminal multiplexer. In a tmux session, start the normal full command, then detach with Ctrl+B followed by D. Reattach to that same session before attempting resume. Avoid suspend, reboot and automatic changes to the environment. Status is informational. Only the final analyzer validates the full set of files.
