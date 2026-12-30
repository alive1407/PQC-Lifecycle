package lab.pqc;

import java.security.*;
import java.security.spec.PKCS8EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.KEM;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import static org.junit.jupiter.api.Assertions.*;

class ProviderTest {
    @ParameterizedTest @EnumSource(Algorithm.class)
    void directDestroy(Algorithm alg) throws Exception {
        assertEquals("1.87", Managed.BC.getVersionStr());
        for (Origin origin : Origin.values()) {
            PrivateKey key;
            if (origin == Origin.GENERATE) {
                key = KeyPairGenerator.getInstance(alg.name, Managed.BC).generateKeyPair().getPrivate();
            } else {
                byte[] encoded = Session.readFixture(alg);
                try {
                    key = KeyFactory.getInstance(alg.name, Managed.BC)
                            .generatePrivate(new PKCS8EncodedKeySpec(encoded));
                } finally { Arrays.fill(encoded, (byte)0); }
            }
            assertFalse(key.isDestroyed());
            key.destroy();
            assertTrue(key.isDestroyed());
            // Invoke the provider directly. A wrapper-only rejection cannot satisfy this test.
            Exception refusal = assertThrows(Exception.class, () -> {
                if (alg == Algorithm.SIGN) {
                    Signature s = Signature.getInstance(alg.name, Managed.BC);
                    s.initSign(key);
                    s.update((byte) 1);
                    s.sign();
                } else {
                    var k = KEM.getInstance(alg.name, Managed.BC);
                    k.newDecapsulator(key).decapsulate(new byte[1088]);
                }
            });
            System.out.printf("BC %s %s %s destroyed=true refusal=%s%n", Managed.BC.getVersionStr(),
                    alg, origin, refusal.getClass().getName());
            assertTrue(refusal instanceof InvalidKeyException || refusal instanceof IllegalStateException
                    || refusal instanceof SignatureException, "Unexpected provider failure");
        }
    }
}
