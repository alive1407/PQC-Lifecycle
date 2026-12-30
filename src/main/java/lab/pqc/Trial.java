package lab.pqc;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.*;
import javax.crypto.KEM;

/** One diagnostic JVM per condition. No secret content or address is recorded. */
public final class Trial {
    private Trial() {}
    private static volatile byte[] load;
    private static final long START = System.nanoTime();
    private static native long submissions();
    private static native long submittedBytes();
    private static native long allocatorBytes();

    private static final class PlannedExit extends Exception {
        private static final long serialVersionUID = 1L;
    }

    public static void main(String[] args) throws Exception {
        var backend = Backend.valueOf(args[0]);
        var alg = Algorithm.valueOf(args[1]);
        var origin = Origin.valueOf(args[2]);
        int n = Integer.parseInt(args[3]);
        String path = args[4];
        boolean full = Boolean.parseBoolean(args[5]);
        System.err.println(Runtime.version() + " / " + Bridge.version() + " / " + Managed.BC.getVersionStr());
        System.out.println("stage,event,calls,open,slots,submissions,submitted_bytes,heap_bytes,rss_kib,gc,glibc_bytes,elapsed_ns");
        stage(0,"baseline",0,null);
        Session retained = exercise(backend,alg,origin,n,path);
        try {
            stage(4,path.equals("held") ? "retained" : "closed",n,retained);
            System.gc();
            Thread.sleep(full ? 2000 : 100);
            stage(5,"gc_requested",n,retained);
            for (int i=0; i<1024; i++) load = new byte[65536];
            load = null;
            Thread.sleep(full ? 5000 : 100);
            stage(6,"after_load",n,retained);
        } finally {
            if (retained != null) retained.close();
        }
        if (Bridge.count()!=0) throw new IllegalStateException("Registry not drained");
    }

    private static Session exercise(Backend backend, Algorithm alg, Origin origin, int n,
                                    String path) throws Exception {
        Session session = Session.open(backend,alg,origin);
        boolean retain = false;
        try {
            stage(1,"opened",0,session);
            batch(session,alg,n);
            stage(3,"checked",n,session);
            if (path.equals("exception")) throw new PlannedExit();
            retain = path.equals("held");
        } catch (PlannedExit expected) {
            System.err.println("Planned application exception");
        } finally {
            if (!retain) session.close();
        }
        if (session.closed() == retain) throw new IllegalStateException("Close state mismatch");
        return retain ? session : null;
    }

    private static void batch(Session s, Algorithm alg, int n) throws Exception {
        var spec = new X509EncodedKeySpec(s.publicKey());
        boolean sign = alg == Algorithm.SIGN;
        var pub = KeyFactory.getInstance(alg.name, sign ? "SUN" : "SunJCE").generatePublic(spec);
        Signature verifier = sign ? Signature.getInstance(alg.name,"SUN") : null;
        if (sign) verifier.initVerify(pub);
        var enc = sign ? null : KEM.getInstance("ML-KEM","SunJCE").newEncapsulator(pub).encapsulate();
        byte[] input = sign ? new byte[1024] : enc.encapsulation();
        byte[] expected = sign ? null : enc.key().getEncoded();
        try {
            for (int i=0; i<n; i++) {
                if (i==n/2) stage(2,i==0 ? "before_call" : "mid_batch",i,s);
                if (sign) {
                    byte[] signature = s.sign(input);
                    verifier.update(input);
                    if (!verifier.verify(signature)) throw new SignatureException("Invalid signature");
                } else {
                    byte[] secret = s.decapsulate(input);
                    try {
                        if (!MessageDigest.isEqual(expected,secret))
                            throw new GeneralSecurityException("KEM disagreement");
                    } finally { Arrays.fill(secret,(byte)0); }
                }
            }
        } finally { if (expected!=null) Arrays.fill(expected,(byte)0); }
    }

    private static void stage(int i, String label, int calls, Session owner) throws IOException {
        long time = System.nanoTime()-START;
        long heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
        long gc = 0;
        for (var bean : ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = bean.getCollectionCount();
            if (count<0) throw new IOException("GC counter unavailable");
            gc += count;
        }
        long rss = -1;
        for (var line : Files.readAllLines(Path.of("/proc/self/status"))) {
            if (line.startsWith("VmHWM:")) rss = Long.parseLong(line.split("\\s+")[1]);
        }
        if (rss<0) throw new IOException("VmHWM unavailable");
        System.out.printf(Locale.ROOT,"T%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n",
                i,label,calls,owner!=null && !owner.closed() ? 1 : 0,Bridge.count(),
                submissions(),submittedBytes(),heap,rss,gc,allocatorBytes(),time);
    }
}
