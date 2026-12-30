# PQC Lifecycle: Capacity-Aware Key Rotation for Concurrent Java Services

**Himanshu Vitthalani · Information Technology · IIIT Allahabad**

## Research question

**How can a Java service rotate several post-quantum keys at once when few native slots are free, while letting in-flight requests finish with their original keys?**

A service with 255 active keys and 256 slots has room for one replacement. If eight owners rotate at once, the first replacement can fill that slot while a request still uses the old key.

PQC Lifecycle reserves a slot **before generating a replacement**. New requests can use the new version as soon as it is published. The service returns the permit **after the last earlier request finishes and the old key closes**.

In the initial ML-KEM-768 experiment, the queue completed **960 of 960 rotations with zero full-registry rejections**. Fixed-delay retry completed the same 960 rotations but encountered 6,974 rejected attempts.

[IEEE report](report/PQC_Lifecycle_IEEE.pdf) · [Panel brief](panel/Panel_Brief.pdf) · [Reproduce the analysis](report/README.md) · [Security scope](SECURITY.md)

## Explore the demo

1. Open **panel/Panel.html** locally in a browser. The single HTML file includes its data. No web server, third-party scripts or Internet connection are needed for replay.
2. Begin on **Capacity** with one free slot. Compare completed requests with failed allocation attempts, then switch to eight free slots. With eight free slots, each policy completed all 240 rotations on its first attempt.
3. Use **Rotation** to replay handoffs. Select **Jump to KEM** to change algorithms. Open **Selection** to show the result against the simple rule. The 95% interval crosses 1.
4. Read **panel/Panel_Brief.pdf** for the two-page handout and **panel/TALK.md** for the speaking script, live commands and likely questions.

## Experimental results

| Experiment | Observations | Finding |
|---|---|---|
| Native capacity | 360 eight-request bursts in one JVM, 30 shuffled blocks | The queue completed 960/960 replacements with zero registry-full rejections. Retry completed 960/960 with 6,974 such rejections. Direct completed 450/960. |
| Concurrent rotation | 250 ML-DSA-65 and 250 ML-KEM-768 handoffs | 2,500 successful checked calls. All 500 stale probes and 500 disallowed backend probes were refused. |
| Session cost | 30 fresh JVMs, 2,880 generated-key sessions, 76,320 checked operations | The simple rule remains a practical choice. The median paired time ratio for the calibrated selector versus the rule was 0.988 (exploratory 95% interval 0.899–1.156). |

The [follow-up experiment](report/README.md) covers 720 bursts and 5,760 requests in 30 fresh JVMs. Both a single-permit queue and the capacity-aware queue avoided registry-full rejections. With four spare slots and a 15 ms target hold, the capacity-aware queue finished 0.730 ms sooner at the median of paired differences. The one-slot comparison showed no clear advantage.

The [scheduling model](report/check_schedule.py) explores when a writer can encounter a full registry. Returning permits at publication allowed a refusal in 28 of 64 writer/slot settings. Returning permits after closure allowed none. These are model results, separate from the measured Java experiments.

These cohorts measure different endpoints. Do not add them as independent replicates. The capacity study was exploratory, designed after the cost study. It uses native ML-KEM-768 keys only. See [protocol](docs/PANEL_STUDY.md) and [trust boundary](SECURITY.md).

## Run on Ubuntu 24.04 x86-64

The measurements were collected on a Debian 13 x86-64 host with JDK 25.0.5.1, OpenSSL 3.5.10, CMake 3.28.4, GCC 14.2 and nine visible CPUs. To reproduce the study on Ubuntu, open the project root and adjust the JDK and OpenSSL paths below.

```bash
sha256sum --quiet -c SHA256SUMS
export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64
export OPENSSL_ROOT_DIR="$HOME/pqc-dependencies/openssl-install"
export GRADLE=jdk
if [ -f "$HOME/.pqc-tools/bin/activate" ]; then
  source "$HOME/.pqc-tools/bin/activate"
else
  python3 -m venv .venv
  source .venv/bin/activate
fi
python3 -m pip install -r requirements.txt
bash run.sh verify
bash run.sh check
bash run.sh panel
```

Open **http://127.0.0.1:8765/live** after startup. The first page load launches 40 new handoffs. Only the Rotation tab streams from the local JVM. Capacity and Selection use the recorded study. After the run, replay it, or press Ctrl+C in the terminal and rerun the command for a fresh demonstration. Choose another port with `bash run.sh panel 8877`. Avoid tab reloads during the first demonstration.

For compilation, install a complete JDK 25, OpenSSL 3.5+ with headers, gcc, make, CMake 3.28+, curl, bash, coreutils, util-linux and Python 3.12. The stock Ubuntu 24.04 OpenSSL 3.0 does not meet the version requirement. If using a system installation, omit the OPENSSL_ROOT_DIR export. A custom OpenSSL prefix must provide the matching CLI, headers and library. The Java build fetches six checksum-pinned Maven JARs on first use. To reuse an earlier cache, copy its six matching JARs into .deps/ and run `bash scripts/deps.sh` to verify. Never disable TLS checks. Install and test before a panel without Wi-Fi. The standalone dashboard always works offline.

| Command | Purpose |
|---|---|
| bash run.sh verify | Verify release checksums and regenerate the historical and new numerical results plus dashboards in temporary directories. Requires Python dependencies only. |
| bash run.sh check | Build both native libraries and the Java implementation, execute unit and integration checks, allocation failures, cap and timeout probes, live smoke tests and the 12-worker pilot, then verify frozen results. |
| bash run.sh panel | Build, test and start the loopback-only viewer. It does not require pandas. |
| bash run.sh replay | Regenerate the new results in build/reconstructed. |
| bash run.sh study 30 | Run a fresh calibration, 30 independent session blocks, 500 handoffs, 360 capacity bursts, analysis and a dashboard under a new build/panel.* directory. Check FINISHED. |
| bash run.sh study 1 | Smoke run, reducing only the number of session blocks. Do not use it for inference. |

The six Java JARs, compiled libraries, test key files, local build directory and machine-specific toolchains are excluded from the repository. Everything needed for the offline presentation is included. See **evidence/PANEL_TESTS.txt** for the recorded validation transcript.

## Source map

- **src/main/java/lab/pqc/** contains Session, the managed and JNI backends, KeyRing, Selector, PanelStudy and the historical workers.
- **native/** contains the C registry, leases, JNI bridge, OpenSSL calls and CTest.
- **extension/lab/pqc/NativeBudget.java** applies a shared owner limit and a fair permit queue to native rotation. It is a separate module compiled by scripts/lab.sh.
- **checks/** contains executable rotation and capacity experiments, the timeout test and a temporary fault-only JNI build. **src/test/** contains the JUnit checks and public example vectors.
- **scripts/panel_study.py**, **panel_report.py** and **pressure.py** collect paired sessions, validate raw evidence and reconstruct the report. **show.py** serves only the local demonstration.
- **evidence/sessions/** contains the machine manifest, calibration and sealed session records. **evidence/rotations.csv** and **evidence/capacity.csv** are the other two raw datasets. **panel/** contains review-ready outputs and derived CSVs.

## How the experiments fit together

The [rotation study](docs/PANEL_STUDY.md) measures completion, rejected attempts and continuity across key versions. The session experiment compares a calibrated backend selector with a fixed choice for each algorithm.

The [supporting benchmarks](docs/HISTORICAL.md) explain the Java and native ownership models behind these experiments. Their timing and resource measurements are reported separately because they use different workloads.
