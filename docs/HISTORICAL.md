# PQC Key Residue | Java and native key ownership

**End-to-end campaign** — [Ubuntu instructions, status, restart and evidence checks](docs/CAMPAIGN.md). Run `GRADLE=jdk bash run.sh full 30` after dependency setup. The embedded historical study remains separate from new measurements.


This research prototype compares ML-DSA-65 signing and ML-KEM-768 decapsulation in managed Java, byte-passing JNI and handle-based native execution. Use only disposable test keys. The measured outcomes are API lifetime, DER submissions, resource use and operation performance. **The original private-key recovery question remains open.** This project does not collect process images or identify secret contents.

## Start here

For a self-check of the archive and published tables, install the two packages in requirements.txt and run `bash run.sh verify`. The historical paper and poster remain scoped to the earlier qualification. The results of a completed new run are in its report/results.html and report/results.zip. The dashboard for that run is report/dashboard.html. Only use the completed study directory carrying the FINISHED marker for an extended-run conclusion.


1. Open **demo.html** locally in a browser for the offline dashboard. No installation, server or network is needed to view it.
2. Read **paper/PQC_Systems_Study.pdf** and **paper/PQC_Poster.pdf**, then **docs/DEMO.md** for the three-minute presentation.
3. Extract to a new directory. Keep the earlier Ubuntu milestone separate. From the new folder containing run.sh, run the live demonstration.

```bash
bash run.sh live
```

The script checks dependencies, compiles both native builds, runs tests and launches four fresh JVMs. A new install needs HTTPS access to Maven Central for six checksum-pinned JARs. No production keys, privileged debugging, root access or Gradle download is needed. For a network-restricted lab, pre-stage those exact JARs in .deps on the target, preserving their filenames. Never bypass certificate checks.

### Ubuntu 24.04 x86-64

Use Bash, a complete JDK 25, glibc with mallinfo2, OpenSSL 3.5+ development files, GCC, Make, CMake 3.28+, Python 3.12, curl and coreutils. The runner recognizes the existing ~/pqc-dependencies/openssl-install and ~/.pqc-tools directories. If required, set JAVA_HOME to the JDK root and OPENSSL_ROOT_DIR to the OpenSSL installation prefix. Ubuntu's stock OpenSSL 3.0 is insufficient. The full dependency details and tested versions are in docs/REPRODUCE.md.

```bash
# From the extracted project root, with your existing Ubuntu environment
source "$HOME/.pqc-tools/bin/activate"
export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64
export OPENSSL_ROOT_DIR="$HOME/pqc-dependencies/openssl-install"
GRADLE=jdk bash run.sh live
python3 -m pip install -r requirements.txt
bash run.sh report evidence/qualification --repeat evidence/repeat
```

Open **build/replay/dashboard.html** for regenerated results. GRADLE=jdk selects the tested javac + JUnit console route. The runner otherwise detects the user's unpacked Gradle 9.1.0 or selects JDK tools. To request the checksum-locked wrapper run `bash scripts/test.sh` after exporting the environment, including the OpenSSL bin and library paths.

| Command | Action |
|---|---|
| bash run.sh test | Compile C and Java, run Python controls, CTest and JUnit. |
| bash run.sh live | Tests and short ML-KEM demonstration, no pandas required. |
| bash run.sh quick | One block of 48 JMH forks followed by 48 diagnostic JVMs. Allow several minutes. |
| bash run.sh repeat | Separate six-condition lifecycle cohort with 30 blocks, no benchmarks. |
| bash run.sh full 1 | Extended timings and delays for one complete block. |
| bash run.sh full 30 | Long campaign of 1,440 forks plus 1,440 diagnostic trials. Budget many hours. |
| python3 scripts/test_analysis.py | Five additional validation tests, including deliberately corrupted data. |

Every new campaign gets a fresh build/study.* directory. Keep each host and profile separate. Never pool with the frozen evidence. Tests and measurement workers must run on a trusted, isolated system. Read SECURITY.md before use.

## Inspect the implementation

- src/main/java/lab/pqc holds the sealed session API, managed provider, JNI declarations and diagnostic worker.
- native/bridge.c stages inputs, calls OpenSSL and exposes diagnostic counters in the separate build. native/registry.c implements generation-tagged tokens, leases, close and draining.
- benchmarks/Operations.java contains only the JMH benchmark and fixture lifecycle.
- scripts/study.py coordinates experiments. scripts/analyze.py validates results and emits CSV files and a self-contained HTML report.
- evidence/ contains the earlier functional pilot, the qualification grid and the separate repeated cohort. paper/ contains the editable source and renderer. See docs/REPRODUCE.md for the exact denominators.
- docs/DECISIONS.md, docs/DEVELOPMENT.md and docs/REVIEW.md record decisions, tests, risks and open work.

The released results were produced in a Debian workspace. The earlier user-supplied Ubuntu log confirms 12 functional traces only. No ranking, formal security proof or production certification is implied.
