package lab.pqc;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.*;
import javax.crypto.KEM;

/** Single-condition diagnostic worker. The elapsed column is for event ordering only. */
public final class Pilot {
    private Pilot() {}
    private static volatile byte[] allocation;
    private static final long START = System.nanoTime();

    public static void main(String[] args) throws Exception {
        Backend backend = Backend.valueOf(args[0]);
        Algorithm algorithm = Algorithm.valueOf(args[1]);
        Origin origin = Origin.valueOf(args[2]);
        System.err.println("Runtime " + Runtime.version() + ", " + Bridge.version()
                + ", BC " + Managed.BC.getVersionStr());
        System.out.println("stage,event,calls,heap_used_bytes,peak_rss_kib,gc_count,native_sessions,elapsed_ns");
        recordStage(0, "baseline", 0);
        exercise(backend, algorithm, origin);
        recordStage(4, "closed", 100);
        System.gc();
        Thread.sleep(2000);
        recordStage(5, "gc_requested", 100);
        for (int i = 0; i < 1024; i++) allocation = new byte[65536];
        allocation = null;
        Thread.sleep(5000);
        recordStage(6, "after_load", 100);
    }

    private static void exercise(Backend backend, Algorithm alg, Origin origin) throws Exception {
        try (Session session = Session.open(backend, alg, origin)) {
            recordStage(1, "open", 0);
            var spec = new X509EncodedKeySpec(session.publicKey());
            if (alg == Algorithm.SIGN) {
                var pub = KeyFactory.getInstance(alg.name, "SUN").generatePublic(spec);
                Signature verifier = Signature.getInstance(alg.name, "SUN");
                verifier.initVerify(pub);
                byte[] message = new byte[1024];
                for (int i = 1; i <= 100; i++) {
                    byte[] signature = session.sign(message);
                    verifier.update(message);
                    if (!verifier.verify(signature)) throw new SignatureException("Invalid signature");
                    if (i == 50) recordStage(2, "batch_midpoint", i);
                }
            } else {
                var pub = KeyFactory.getInstance(alg.name, "SunJCE").generatePublic(spec);
                var enc = KEM.getInstance("ML-KEM", "SunJCE").newEncapsulator(pub).encapsulate();
                byte[] expected = enc.key().getEncoded();
                try {
                    for (int i = 1; i <= 100; i++) {
                        byte[] actual = session.decapsulate(enc.encapsulation());
                        try {
                            if (!MessageDigest.isEqual(expected, actual))
                                throw new GeneralSecurityException("KEM disagreement");
                        } finally { Arrays.fill(actual, (byte)0); }
                        if (i == 50) recordStage(2, "batch_midpoint", i);
                    }
                } finally { Arrays.fill(expected, (byte)0); }
            }
            recordStage(3, "operations_complete", 100);
        }
    }

    private static void recordStage(int stage, String label, int calls) throws IOException {
        long time = System.nanoTime() - START;
        long heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
        long count = 0;
        for (var bean : ManagementFactory.getGarbageCollectorMXBeans()) {
            long current = bean.getCollectionCount();
            if (current < 0) throw new IOException("GC counters unavailable");
            count += current;
        }
        long peak = -1;
        for (var line : Files.readAllLines(Path.of("/proc/self/status"))) {
            if (line.startsWith("VmHWM:")) peak = Long.parseLong(line.split("\\s+")[1]);
        }
        if (peak < 0) throw new IOException("Peak RSS unavailable");
        System.out.printf(Locale.ROOT, "T%d,%s,%d,%d,%d,%d,%d,%d%n",
                stage, label, calls, heap, peak, count, Bridge.count(), time);
    }
}
