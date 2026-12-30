package lab.pqc;

import java.security.ProviderException;
import java.security.KeyFactory;
import java.security.spec.X509EncodedKeySpec;
import java.security.MessageDigest;
import java.security.Signature;
import java.util.Arrays;
import javax.crypto.KEM;

/** Run only with the fault-test library in a disposable fixture directory. */
public final class FaultCheck {
    private FaultCheck() {}
    private static native void arm(int nth);
    private static native int hits();
    @FunctionalInterface interface Attempt { void run() throws Exception; }
    static int checks;
    static void expectFailure(int nth, int live, Attempt attempt) throws Exception {
        arm(nth);
        try {
            attempt.run();
            throw new AssertionError("Expected allocation failure");
        } catch (ProviderException expected) {
            if (hits()!=1 || Bridge.count()!=live) throw new AssertionError("Fault or slot mismatch");
            checks++;
        } finally {
            arm(0);
        }
    }
    public static void main(String[] args) throws Exception {
        if (Bridge.count()!=0) throw new AssertionError();
        for (var algorithm : Algorithm.values()) {
            for (var backend : new Backend[]{Backend.BYTES,Backend.HANDLE}) {
                expectFailure(1,0,()->{
                    try (var unexpected = Session.open(backend,algorithm,Origin.IMPORT)) {
                        throw new AssertionError("Unexpected import " + unexpected.closed());
                    }
                });
                for (var origin : Origin.values()) {
                    try (var session = Session.open(backend,algorithm,origin)) {
                        boolean sign = algorithm==Algorithm.SIGN;
                        var pub = KeyFactory.getInstance(algorithm.name,sign?"SUN":"SunJCE")
                                .generatePublic(new X509EncodedKeySpec(session.publicKey()));
                        var encapsulated = sign ? null :
                                KEM.getInstance("ML-KEM","SunJCE").newEncapsulator(pub).encapsulate();
                        byte[] input = sign ? new byte[1024] : encapsulated.encapsulation();
                        Attempt task = () -> {
                            if (sign) session.sign(input);
                            else Arrays.fill(session.decapsulate(input),(byte)0);
                        };
                        if (backend==Backend.BYTES) {
                            expectFailure(1,0,task);
                            expectFailure(2,0,task);
                        } else expectFailure(1,1,task);
                        // Same session must remain usable after a failed operation.
                        if (sign) {
                            var verifier=Signature.getInstance(algorithm.name,"SUN");
                            verifier.initVerify(pub);
                            verifier.update(input);
                            if (!verifier.verify(session.sign(input))) throw new AssertionError("Signature");
                        } else {
                            byte[] actual=session.decapsulate(input);
                            byte[] expected=encapsulated.key().getEncoded();
                            try {
                                if (!MessageDigest.isEqual(actual,expected)) throw new AssertionError("KEM");
                            } finally {
                                Arrays.fill(actual,(byte)0);
                                Arrays.fill(expected,(byte)0);
                            }
                        }
                    }
                    if (Bridge.count()!=0) throw new AssertionError("Outstanding registry entry");
                }
            }
        }
        if (checks!=16) throw new AssertionError("Incomplete test");
        System.out.println("16 injected allocation failures passed. 8 in-session retries verified. Registry drained.");
    }
}
