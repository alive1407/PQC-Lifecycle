package lab.pqc;

import static org.junit.jupiter.api.Assertions.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.KEM;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

class SessionTest {
    private static final byte[] MESSAGE = {1, 2, 3};

    @ParameterizedTest @EnumSource(Backend.class)
    void signingAndRevocation(Backend backend) throws Exception {
        for (Origin origin : Origin.values()) {
            var session = Session.open(backend, Algorithm.SIGN, origin);
            try (session) {
                PublicKey pub = KeyFactory.getInstance("ML-DSA-65", "SUN")
                        .generatePublic(new X509EncodedKeySpec(session.publicKey()));
                var verifier = Signature.getInstance("ML-DSA-65", "SUN");
                for (int i=0; i<3; i++) {
                    byte[] sig = session.sign(MESSAGE);
                    verifier.initVerify(pub);
                    verifier.update(MESSAGE);
                    assertTrue(verifier.verify(sig));
                    verifier.update((byte) 7);
                    assertFalse(verifier.verify(sig));
                }
                assertThrows(IllegalStateException.class, () -> session.decapsulate(new byte[1088]));
            }
            session.close();
            assertTrue(session.closed());
            assertThrows(IllegalStateException.class, () -> session.sign(MESSAGE));
        }
    }

    @ParameterizedTest @EnumSource(Backend.class)
    void agreementAndBadLength(Backend backend) throws Exception {
        for (Origin origin : Origin.values()) {
            try (var session = Session.open(backend, Algorithm.KEM, origin)) {
                PublicKey pub = KeyFactory.getInstance("ML-KEM-768", "SunJCE")
                        .generatePublic(new X509EncodedKeySpec(session.publicKey()));
                var enc = KEM.getInstance("ML-KEM", "SunJCE").newEncapsulator(pub).encapsulate();
                assertThrows(IllegalArgumentException.class, () -> session.decapsulate(new byte[17]));
                assertThrows(IllegalStateException.class, () -> session.sign(MESSAGE));
                byte[] expected = enc.key().getEncoded();
                byte[] actual = session.decapsulate(enc.encapsulation());
                try { assertTrue(MessageDigest.isEqual(expected, actual), "KEM mismatch"); }
                finally { Arrays.fill(expected, (byte)0); Arrays.fill(actual, (byte)0); }
            }
        }
    }

    @ParameterizedTest @EnumSource(Algorithm.class)
    void importedIdentity(Algorithm algorithm) throws Exception {
        try (var a = Session.open(Backend.MANAGED, algorithm, Origin.IMPORT);
             var b = Session.open(Backend.BYTES, algorithm, Origin.IMPORT);
             var c = Session.open(Backend.HANDLE, algorithm, Origin.IMPORT)) {
            assertArrayEquals(a.publicKey(), b.publicKey());
            assertArrayEquals(b.publicKey(), c.publicKey());
        }
    }

    @Test void staleAndWrongType() {
        long old = Bridge.open(1, false);
        try {
            assertThrows(IllegalStateException.class, () -> Bridge.useHandle(old, 2, new byte[1088]));
            assertThrows(IllegalStateException.class, () -> Bridge.useHandle(0, 1, MESSAGE));
        } finally { Bridge.release(old); }
        long next = Bridge.open(1, false);
        try {
            assertNotEquals(old, next);
            assertThrows(IllegalStateException.class, () -> Bridge.useHandle(old, 1, MESSAGE));
            assertThrows(IllegalStateException.class, () -> Bridge.release(old));
            assertEquals(3309, Bridge.useHandle(next, 1, MESSAGE).length);
        } finally { Bridge.release(next); }
    }

    @Test void malformedInput() {
        assertThrows(IllegalArgumentException.class, () -> Bridge.open(99, false));
        assertThrows(ProviderException.class, () -> Bridge.publicBytes(1, new byte[]{1,2}));
    }

    @SuppressWarnings("try") // Intentional concurrent close.
    @Test @Timeout(15) void concurrentClose() throws Exception {
        try (var pool = Executors.newFixedThreadPool(8);
             var s = Session.open(Backend.HANDLE, Algorithm.SIGN, Origin.GENERATE)) {
            var start = new CyclicBarrier(8);
            List<Future<?>> work = new ArrayList<>();
            for (int i=0; i<8; i++) {
                boolean closer = i < 2;
                work.add(pool.submit(() -> {
                    start.await();
                    if (closer) s.close();
                    else {
                        try { assertEquals(3309, s.sign(MESSAGE).length); }
                        catch (IllegalStateException denied) { assertTrue(s.closed()); }
                    }
                    return null;
                }));
            }
            for (var task : work) task.get();
            assertTrue(s.closed());
        }
    }

    @AfterEach void noLeaks() { assertEquals(0, Bridge.count()); }
}
