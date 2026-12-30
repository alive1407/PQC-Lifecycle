package lab.pqc;

import java.security.KeyFactory;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.KEM;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

/** Each thread owns a distinct generated key. Setup and close are outside timing. */
@State(Scope.Thread)
public class Operations {
    @Param({"MANAGED", "BYTES", "HANDLE"}) public String backend;
    @Param({"SIGN", "KEM"}) public String algorithm;
    private Session session;
    private byte[] input;
    private boolean sign;

    @Setup(Level.Trial)
    public void open() throws Exception {
        Algorithm alg = Algorithm.valueOf(algorithm);
        sign = alg == Algorithm.SIGN;
        session = Session.open(Backend.valueOf(backend), alg, Origin.GENERATE);
        if (sign) {
            input = new byte[1024];
        } else {
            var key = KeyFactory.getInstance(alg.name, "SunJCE")
                    .generatePublic(new X509EncodedKeySpec(session.publicKey()));
            input = KEM.getInstance("ML-KEM", "SunJCE").newEncapsulator(key)
                    .encapsulate().encapsulation();
        }
    }

    @Benchmark
    public void operation(Blackhole bh) throws Exception {
        if (sign) bh.consume(session.sign(input));
        else {
            byte[] secret = session.decapsulate(input);
            try { bh.consume(secret); }
            finally { Arrays.fill(secret, (byte)0); }
        }
    }

    @TearDown(Level.Trial)
    public void close() { session.close(); }
}
