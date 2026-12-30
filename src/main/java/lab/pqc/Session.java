package lab.pqc;

import java.io.IOException;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import javax.security.auth.DestroyFailedException;

/** Test-only session. Same-key operations serialize for every backend. */
public abstract sealed class Session implements AutoCloseable
        permits Managed, Session.Bytes, Session.Handle {
    private final Algorithm algorithm;
    private boolean closed;
    private RuntimeException failure;

    Session(Algorithm algorithm) { this.algorithm = algorithm; }

    public static Session open(Backend backend, Algorithm algorithm, Origin origin)
            throws GeneralSecurityException, IOException {
        Objects.requireNonNull(algorithm);
        Objects.requireNonNull(origin);
        return switch (backend) {
            case MANAGED -> new Managed(algorithm, origin);
            case BYTES -> new Bytes(algorithm, origin);
            case HANDLE -> new Handle(algorithm, origin);
        };
    }

    static byte[] readFixture(Algorithm alg) throws IOException {
        // Private, runner-created directory. Neither API nor CLI accepts a key path.
        Path path = Path.of("test-fixtures", alg.name + ".der");
        if (!Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)
                || Files.size(path) > 16384) throw new IOException("Invalid fixture");
        return Files.readAllBytes(path);
    }

    public final synchronized byte[] publicKey() throws GeneralSecurityException {
        requireOpen(algorithm);
        return publicDer();
    }

    public final synchronized byte[] sign(byte[] message) throws GeneralSecurityException {
        requireOpen(Algorithm.SIGN);
        if (message.length > (1 << 20)) throw new IllegalArgumentException("Message too long");
        return operate(message);
    }

    /** Caller owns the returned shared secret and must clear it after use. */
    public final synchronized byte[] decapsulate(byte[] ciphertext) throws GeneralSecurityException {
        requireOpen(Algorithm.KEM);
        if (ciphertext.length != 1088) throw new IllegalArgumentException("Wrong ciphertext length");
        return operate(ciphertext);
    }

    private void requireOpen(Algorithm expected) {
        if (closed || algorithm != expected) throw new IllegalStateException("Closed or wrong operation");
    }

    public final synchronized boolean closed() { return closed; }

    @Override public final synchronized void close() {
        if (failure != null) throw failure;
        if (closed) return;
        closed = true;
        try { dispose(); }
        catch (DestroyFailedException | RuntimeException ex) {
            failure = new ProviderException("Access revoked but cleanup failed", ex);
            throw failure;
        }
    }

    abstract byte[] publicDer() throws GeneralSecurityException;
    abstract byte[] operate(byte[] input) throws GeneralSecurityException;
    abstract void dispose() throws DestroyFailedException;

    static final class Bytes extends Session {
        private final int id;
        private byte[] owner;

        Bytes(Algorithm alg, Origin origin) throws IOException {
            super(alg);
            id = alg.id;
            owner = origin == Origin.GENERATE ? Bridge.generateBytes(id) : readFixture(alg);
            if (origin == Origin.IMPORT) {
                try { Bridge.publicBytes(id, owner); } // parse before publishing
                catch (RuntimeException | Error e) { dispose(); throw e; }
            }
        }
        @Override byte[] publicDer() { return Bridge.publicBytes(id, owner); }
        @Override byte[] operate(byte[] data) { return Bridge.useBytes(id, owner, data); }
        @Override void dispose() { Arrays.fill(owner, (byte)0); owner = null; }
    }

    static final class Handle extends Session {
        private final int id;
        private long token;

        Handle(Algorithm alg, Origin origin) {
            super(alg);
            id = alg.id;
            token = Bridge.open(id, origin == Origin.IMPORT);
        }
        @Override byte[] publicDer() { return Bridge.publicHandle(token, id); }
        @Override byte[] operate(byte[] data) { return Bridge.useHandle(token, id, data); }
        @Override void dispose() { Bridge.release(token); token = 0; }
    }
}
