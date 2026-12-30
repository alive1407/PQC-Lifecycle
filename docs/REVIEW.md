# Evaluation criteria and evidence

The [main protocol](PANEL_STUDY.md) evaluates concurrent rotation. In the supporting ownership studies, A is managed Java, B passes encoded bytes through JNI and C uses a native handle.

| Question | Current evidence | Limit or next test |
|---|---|---|
| Does C avoid repeated Java DER submission? | Design review and single-threaded diagnostic counters for all measured C conditions. | The counter covers one helper and excludes native-only reads, shared secrets and provider copies. |
| Does cleanup revoke access? | Java post-close tests, native generation checks, direct BC destruction tests, 42 survey closes, 6 held controls. | The check measures access through the session API. |
| Does C reduce peak process memory? | Both 30-block C minus B peak RSS intervals include zero. | No demonstrated decrease. This also does not prove equivalence. |
| Is C faster? | Exploratory one-fork results, ratios and sample histograms at four thread counts. | No universal ranking. Use extended isolated repetitions and predeclare a practical effect threshold. |
| Are the algorithms correct? | Independent JDK verification and agreement plus selected ACVP examples. | Partial vector coverage. No certification or full conformance campaign. |
| When can a replacement permit be reused? | The writer closes the retiring session after the earlier calls finish. The queue completed all 960 requests with zero full-registry rejections. | Requires exclusive control of the registry and successful cleanup. |
| What happens on missed close? | A deliberately retained owner remains registered. | Table exhaustion remains possible. No automatic cleaner. |
| Could race or allocation failures escape tests? | Draining, stale tokens, double close, malformed imports and concurrent close tested. | No exhaustive fault injection, full JNI sanitizer qualification or independent audit. |
| Can providers bias the comparison? | B and C share OpenSSL. A uses BC. | Decoding, allocations, locking and key reuse differ. A factorial ablation is needed before attributing cost to a single cause. |

## Backlog for a confirmatory study

1. Freeze the Ubuntu installation, checksum manifest, CPU settings and scheduling controls. Record thermal conditions. Run an independent clean checkout and archive all failures.
2. Establish warmup convergence, precision targets and block counts on a separate calibration cohort. Run the extended design only after freezing exclusions and the paired estimand.
3. Separate shared-key contention from per-worker scaling and import/setup from steady operations. Include additional message sizes and varying valid ciphertexts.
4. Commission a JNI lifetime review, test allocation failure cleanup and qualify sanitizer tooling on the target. Check provider version drift before reusing results.
5. Reassess prior work and the submission venue's requirements. Document the exact conditions and comparison policies for replication.
