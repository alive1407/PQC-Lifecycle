# Panel talk · about three minutes

## Opening · Capacity tab, one free slot

“Imagine a Java service with space for 256 private keys. It already has 255. Eight customers ask to rotate their keys together. Can we accept every replacement while requests using the old keys are still finishing?

The hard part is that a key can occupy two slots during rotation. We need to prepare its replacement before we release the old one. I built a Java and OpenSSL prototype to measure what happens in that interval.”

## Show the experiment

“Look at the one free slot in gold. In 30 bursts, the direct approach completed 30 of 240 replacements. Retrying every millisecond eventually completed all 240, but generated 2,886 failed allocation attempts. The queue completed all 240 with zero full-registry rejections.

The queue reserves space for replacement keys. A request waits for a permit before it tries to create the replacement. The permit returns only after earlier calls finish and the retired key closes.”

**Select eight free slots.**

“Here all three methods completed every request. That is an important control. Holding more space in reserve means fewer active owners. If there is already enough room for the burst, the simpler approach works.”

## Show a rotation

**Open Rotation. Use the recorded replay or start the local JVM before the talk. Identify which one you are showing.**

“Each handoff starts with four requests already admitted. We publish the next key version and reject new requests for the old version. The four earlier operations can still finish. We verify those results and a fifth call under the new key using independent Java providers. A deliberately disallowed backend request and an application exception test the error path.

Across 500 controlled handoffs, all 2,500 calls verified. All 500 stale-version probes were rejected. These checks establish what the API did. They cannot tell us what remains in physical memory.”

## Close · Selection tab

“I also tested whether a cost model could choose a faster backend. We calibrated the model on two batch sizes, then used four other batch sizes in 30 fresh Java processes. We compared it with a simple rule that uses Java for signing and native handles for decapsulation.

The confidence interval included equal performance. I would keep the simpler rule for this workload. The clearest improvement came from scheduling key replacements before the registry filled up.”

## Questions judges may ask

**Is this a new cryptographic algorithm?**  
No. The algorithms come from established providers. My engineering contribution is the implementation and controlled evaluation of key ownership, concurrent handoff and capacity management. I make no first-in-the-world claim.

**Why can retry fail thousands of times when there are only 960 requests?**  
One request can encounter many full-registry failures before it succeeds. The 6,974 count is rejected attempts across all four capacity settings. The number of outstanding requests after retry was zero in these trials.

**What prevents a retired key from being reused?**  
Java admission checks the expected version while holding a lock. Existing calls retain their old session until they finish. The native registry also checks its own slot generation. These checks do not replace user authorization.

**What if key creation fails?**  
Before publication, the old version stays active. The test suite fills the registry and checks this behavior. A queue timeout rejects the replacement without changing the active key. If cleanup fails, the ring stops accepting work.

**Is the queue always faster?**  
The main endpoint is rejected attempts under a forced burst. Durations include a deliberate hold. At eight spare slots even a direct attempt succeeded every time.

**Can the selector choose a disallowed backend?**  
The selector filters eligible choices and the ring enforces its configured allowlist. In the handoff lab the ring excludes byte JNI. Some rounds further restrict the selector to native handles. These are new keys, never a migration of the old private key.

**What would you do before deployment?**  
Test on a second machine, use production-like arrival traces, add independent operational review and evaluate process recovery and stalled readers. Keep this prototype separate from real credentials.
