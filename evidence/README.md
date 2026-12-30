# Current evidence

Read [the reproducibility guide](../docs/REPRODUCE.md) for the qualification, repetition and summary files. The original pilot below is excluded from all new totals.

# Pilot evidence, 28 December 2026

These are actual diagnostic observations from one Debian development host, source revision d939b68. The clean rebuild test summary is excerpted in tests.txt. The pilot folder includes the tool and source manifest and only numeric counters with fixed labels. Absolute paths, worker logs and fixtures are omitted. The original controller completed all 12 workers. Revalidation confirmed 84 ordered rows across the 12 CSVs.

Each trial checks 100 signatures or 100 decapsulations. That is 600 of each across three designs and two origins. Every handle worker observed one occupied slot at T1 through T3 and zero at T4 through T6. This is a check of the software registry only. Do not estimate residue, recovery, performance or a GC effect from these observations.

To validate a stored trace from the repository root, run the following command.

```bash
python3 scripts/check_trace.py evidence/pilot/IMPORT_KEM_HANDLE.csv HANDLE 100
```

The manifest records hashes for the binary and JARs used in the run. Those binaries are excluded from the source distribution. Native binary hashes can differ across build paths. The Gradle bootstrap JAR is included and pinned to the Gradle 9.1.0 wrapper checksum.
