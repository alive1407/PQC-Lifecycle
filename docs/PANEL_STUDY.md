# Bounded key rotation in concurrent Java post-quantum services

## Research question

How can a Java service rotate several post-quantum keys at once when few native slots are free, while letting in-flight requests finish with their original keys?

### Evaluation criteria

1. Under a fixed registry size, how do one-shot replacement, fixed-delay retries and advance reservation affect completed rotations and rejected allocation attempts?
2. During a controlled handoff, do old operations finish, do new stale requests fail and can the new version serve a request before the old one drains?
3. For a known batch length, does fitting a cost model reduce total checked session time relative to selecting a backend by algorithm alone?

The experiments compare how each policy handles overlapping versions. We report every tested capacity setting and retain the simple backend rule as a baseline. The admission policy uses a standard semaphore to reserve space until retirement completes.

## Capacity model and protocol

Let C = 256, h be reserved replacement slots, A the number of admitted steady owners, and R the number of overlapping replacements in an exclusively managed registry. NativeBudget limits A to C − h and R to h. An owner can have one steady key, plus a replacement while a permit is held. The upper bound A + R ≤ C follows if every caller participates and the native cleanup protocol completes. One fair semaphore limits replacements. A different counter refuses excess new owners before key generation. Same-owner replacements are serialized. The five-second queue deadline in the experiment covers waiting for a permit only. An admitted request that never finishes can delay closing indefinitely. There is no hard bound on end-to-end latency.

The expected bound can fail if a second coordinator or raw Session allocates keys outside this budget. Run one coordinator per dedicated registry. Allowing a rejected owner is a separate product policy decision. The current queue relies on callers to bound outstanding tasks. The Java code creates fresh keys without migrating another backend's key bytes.

CapacityLab randomized 12 cases per block with Java Random seed 33500 + block. One JVM ran 30 complete blocks. Each case loaded 256 − h generated ML-KEM-768 handle owners, initiated eight readers, then released eight replacement workers. Readers retained the old versions until about 15 ms after all writers had entered the attempt routine. Actual hold times appear in the CSV. Headroom h was 1, 2, 4 or 8. Direct made one attempt. Retry regenerated after a 1 ms delay on a full registry and stopped retrying after five seconds. Budget queued before invoking key creation. The native implementation generates a key before attempting to publish it, so a full-registry rejection can also waste generation work.

A request completed when the replacement returned its next version. A rejection is a failed attempt to publish to a full registry. A retry can incur many rejections. The owner-cap test is distinct and excluded from the full-registry counter. The probe of sample_slots is an observation before releasing readers, not a continuous peak. Service times include the forced hold. After each burst, independent JDK encapsulation checked all eight current keys, including unchanged keys after a failed direct replacement. Every successful switch also rejected use of the old version. Every case ended with an empty registry. The 360 bursts yielded 2,880 requested changes and 2,880 post-burst agreement checks. See evidence/capacity.csv and panel/pressure.csv. Repeated bursts share a JVM, so avoid treating the requests as independent statistical samples.

## Handoff protocol

KeyRing serializes writers. Provisioning and public-key validation occur before publishing the candidate. Admission increments a per-version counter under a short lock. Publication replaces the current epoch under that same lock. An admitted operation drops its count even on an exception. The retiring writer waits with the admission lock released. New work can therefore reach the replacement before the earlier operations finish. A failed candidate preserves the current version. A cleanup failure quarantines the ring. Concurrent retirement can block forever if a caller never returns. The ring enforces its immutable backend allowlist. Version numbers are public sequencing metadata and do not authenticate callers.

RotationLab ran a deliberately controlled overlap of four earlier calls and one new call for 250 handoffs per algorithm. It checked a stale request, a disallowed byte backend, and a planned application exception each time. The selector used a repeating planned size of 2, 8, 32 or 64 with four workers. Every third replacement selected from native handles only. The actual stress probe always exercised five calls. Publication time is when the observing thread saw the new epoch. Rotation duration includes the deliberate blocking protocol, verification and scheduling effects. No ordinary latency estimate should be derived from this test. The lab checks API behavior and direct registry ownership.

## Session selection and evaluation

The baseline uses managed Java for ML-DSA-65 and a native handle for ML-KEM-768. Its choice was informed by earlier pilot evidence. Fixed backends, this rule, a slope-only model and the full model all ran. The data used to fit the cost parameters came from one separate calibration JVM. For every algorithm, backend and worker count, let t1 and t24 be medians over 11 measured sessions at 1 and 24 operations. Fit p = max(1 ns, (t24 − t1)/23) and f = max(0, t1 − p). Choose the eligible backend minimizing f + n·p for a declared batch size n. The ablation uses n·p. Model values are frozen before evaluation. This is workload-aware selection with a supplied batch size. It does not learn online, forecast arrival rates or optimize memory and CPU jointly.

Thirty separate JVMs each completed two warmup passes of 12 calls for each of 12 configurations. Each then ran a new randomized order of 16 scenarios, with the six strategies shuffled within each scenario. Java Random used 91991 + block. The two algorithms, one or four tasks sharing a session and 2, 8, 32 or 64 operations determine a scenario. Where n < workers some tasks are idle. Held-out batch lengths test interpolation and extrapolation within the same environment. They do not represent unseen customer traffic.

Wall time covers selection, key generation, version publication, public-key setup, task submission, checked calls, synchronization and closure. Worker times cover a single checked call. ML-DSA signs a fixed 1 KiB message and verifies with SUN. ML-KEM encapsulates with SunJCE each time and compares the resulting secret with decapsulation. Returned secret arrays are cleared on completion. This end-to-end definition includes client verification costs. A Java synchronized method serializes private operations on one session. Bouncy Castle and OpenSSL differ in several ways, so the experiment cannot attribute time solely to JNI.

For each strategy the analysis sums the 16 session times per JVM. It reports the median of 30 totals and the median of 30 within-JVM strategy/rule ratios. Taking the ratio of medians need not give the same value. For each JVM and strategy, the 99th percentile uses 424 checked calls including both algorithms. The table shows the median of those percentiles. Exploratory intervals use 10,000 bootstrap resamples of whole paired blocks with seed 991. No multiple-testing correction, no equivalence margin and no speed claim against the simple rule. The best operational choice can change by host, policy and workload.

## Verification and limitations

The validator checks per-block file digests, source hashes, calibration coverage, decision agreement, block order indices, scenario pairing, operation counts, latency ranges, handoff results and pressure-test denominators. SHA-256 detects accidental changes and is not an authenticity guarantee. The evidence contains no newly generated test keys. Public ACVP examples used by the unit suite are described in docs/REPRODUCE.md.

The experiments used a shared Debian host without CPU pinning. Results describe the tested workload and local API behavior. A deployment study could vary registry capacity, replay staggered arrivals, test stalled readers and repeat the measurements on another host.
