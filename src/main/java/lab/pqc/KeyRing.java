package lab.pqc;

import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.locks.*;
import java.io.IOException;

/**
 * One logical key. The admission lock protects version and reference counts.
 * Writers serialize provisioning, publication and draining. A failed close
 * quarantines this ring until the process is replaced.
 */
public final class KeyRing implements AutoCloseable {
    private static final class Epoch {
        final long version;
        final Session session;
        int users;
        Epoch(long version, Session session) {this.version=version; this.session=session;}
    }
    private final Algorithm algorithm;
    private final Set<Backend> permitted;
    private final ReentrantLock writer=new ReentrantLock(true);
    private final ReentrantLock gate=new ReentrantLock(true);
    private final Condition empty=gate.newCondition();
    private Epoch current;
    private boolean stopped;
    private RuntimeException cleanupFailure;

    public KeyRing(Algorithm algorithm,Set<Backend> allowed) {
        this.algorithm=Objects.requireNonNull(algorithm);
        permitted=Set.copyOf(allowed);
        if (permitted.isEmpty()) throw new IllegalArgumentException("Empty policy");
    }
    public long version() {
        gate.lock();
        try { return current==null || stopped ? 0 : current.version; }
        finally { gate.unlock(); }
    }
    // Only trusted package code can use callbacks. Never return the session to clients.
    @FunctionalInterface interface Work<T> {
        T run(Session s) throws GeneralSecurityException;
    }
    <T> T with(long expected, Work<T> task) throws GeneralSecurityException {
        Epoch e;
        gate.lock();
        try {
            e=current;
            if (stopped||e==null) throw new IllegalStateException("Unavailable");
            if (expected!=e.version) throw new InvalidKeyException("Stale epoch");
            e.users=Math.incrementExact(e.users);
        } finally { gate.unlock(); }
        try { return task.run(e.session); }
        finally {
            gate.lock();
            try { if (--e.users==0) empty.signalAll(); }
            finally { gate.unlock(); }
        }
    }
    public byte[] publicKey(long v) throws GeneralSecurityException {return with(v,Session::publicKey);}
    public byte[] sign(long v,byte[] message) throws GeneralSecurityException {
        return with(v,s->s.sign(message));
    }
    public byte[] decapsulate(long v,byte[] ciphertext) throws GeneralSecurityException {
        return with(v,s->s.decapsulate(ciphertext));
    }
    public long rotate(Backend backend) throws GeneralSecurityException, IOException {
        return rotate(backend,Origin.GENERATE);
    }
    // The import entry point is confined to controlled test fixtures.
    long rotate(Backend backend,Origin origin) throws GeneralSecurityException, IOException {
        writer.lock();
        try {
            if (stopped) throw new IllegalStateException("Unavailable");
            if (!permitted.contains(backend)) throw new SecurityException("Backend denied");
            Epoch old=current;
            long next=old==null ? 1 : Math.incrementExact(old.version);
            Session candidate=Session.open(backend,algorithm,origin);
            try {
                if (candidate.publicKey().length==0) throw new InvalidKeyException("Empty public key");
                Epoch fresh=new Epoch(next,candidate);
                gate.lock();
                try { current=fresh; }
                finally { gate.unlock(); }
            } catch (GeneralSecurityException | RuntimeException | Error ex) {
                try { candidate.close(); } catch (RuntimeException cleanup) {
                    quarantine(cleanup); ex.addSuppressed(cleanup);
                }
                throw ex;
            }
            retire(old);
            return next;
        } finally { writer.unlock(); }
    }
    private void quarantine(RuntimeException failure) {
        gate.lock();
        try { stopped=true; cleanupFailure=failure; }
        finally { gate.unlock(); }
    }
    private void retire(Epoch old) {
        if (old==null) return;
        gate.lock();
        try { while(old.users!=0) empty.awaitUninterruptibly(); }
        finally { gate.unlock(); }
        try { old.session.close(); }
        catch (RuntimeException ex) {quarantine(ex); throw ex;}
    }
    @Override public void close() {
        writer.lock();
        try {
            Epoch old;
            gate.lock();
            try { stopped=true; old=current; current=null; }
            finally { gate.unlock(); }
            retire(old);
            if (cleanupFailure!=null) throw cleanupFailure;
        } finally { writer.unlock(); }
    }
}
