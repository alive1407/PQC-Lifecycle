# Research-only trust boundary

Use an isolated host, trusted test fixtures and trusted local libraries. The adversary in the proposal may read application process memory but cannot run code or tamper with libraries or fixture files. Native allocations stay inside that process and may be visible. An opaque token has no claim to hardware isolation or authorization. A malicious in-process caller, a compromised OS, side channels and physical attacks are outside this model.

Use only the scripts' ephemeral test keys. The runners restrict permissions, disable ordinary core dumps in the child process and remove temporary fixture directories on normal exit. Deleting files does not guarantee disk erasure. An abrupt shutdown can leave files behind. Use an encrypted or disposable test filesystem. Do not use production secrets, log tokens or send private fixtures, heap images, crash files or raw diagnostics to GitHub. Review even aggregate results before sharing them.

Java array clearing applies to the current owned array only. Library buffers, provider state, KEM SecretKey objects, encoded key specs and old JVM copies can outlive it. The native layer releases OpenSSL owners and clears its explicit staging buffers. It does not verify all provider-internal cleanup. The integration tests check API-level behavior only.

Explicit close is required. A missed close can retain a key until process exit. This pilot deliberately has no automatic Cleaner. The registry is bounded to 256 entries. Use try-with-resources. A prior close failure leaves the session revoked and is surfaced on subsequent close. The native library must stay loaded for the session lifetime.

Do not deploy this prototype as a general key-management service. Disclose suspected implementation issues privately to the project maintainer with only a minimal non-secret reproduction.

## Panel release

The viewer binds only to IPv4 loopback. It serves the single HTML document and a fixed event stream. It cannot accept keys, arbitrary commands or file paths. The first load runs one fixed-size experiment. The dashboard has no authentication and should stay on a trusted, single-user machine. Do not port-forward it. The static replay requires no service.

Keep one NativeBudget per dedicated registry. Do not mix direct owners with budgeted ones in a deployment. The exclusive-manager assumption is a caller obligation. In-flight readers can delay closure. Rotation publishes fresh test keys, with no distribution protocol for clients. Handle versions do not grant authority. The lab deliberately uses a separate fault-injection library for testing, never for the measured backends. The implementation has no independent security audit.
