package lab.pqc;

import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.Set;
import java.util.concurrent.*;

/**
 * One coordinator per exclusively owned 256-slot registry. Each admitted owner
 * uses one steady-state slot. Replacements consume one extra permit until close.
 */
public final class NativeBudget {
    public static final int CAPACITY=256;
    private final Semaphore owners,replacements;
    public NativeBudget(int reserve) {
        if(reserve<1||reserve>=CAPACITY) throw new IllegalArgumentException("Invalid reserve");
        owners=new Semaphore(CAPACITY-reserve,true);
        replacements=new Semaphore(reserve,true);
    }
    public Owner create(Algorithm algorithm) throws GeneralSecurityException,IOException {
        if(!owners.tryAcquire()) throw new RejectedExecutionException("Owner limit");
        boolean added=false;
        try {
            Owner o=new Owner(algorithm);
            added=true;
            return o;
        } finally {if(!added) owners.release();}
    }
    public final class Owner implements AutoCloseable {
        private final KeyRing ring;
        private boolean closed;
        private Owner(Algorithm alg) throws GeneralSecurityException,IOException {
            ring=new KeyRing(alg,Set.of(Backend.HANDLE));
            ring.rotate(Backend.HANDLE);
        }
        public long version(){return ring.version();}
        public byte[] publicKey(long v) throws GeneralSecurityException{return ring.publicKey(v);}
        public byte[] sign(long v,byte[] msg) throws GeneralSecurityException{return ring.sign(v,msg);}
        public byte[] decapsulate(long v,byte[] ct) throws GeneralSecurityException{return ring.decapsulate(v,ct);}
        public synchronized long replace(long waitMillis)
          throws InterruptedException,TimeoutException,GeneralSecurityException,IOException {
            if(closed) throw new IllegalStateException("Closed");
            if(waitMillis<0) throw new IllegalArgumentException();
            if(!replacements.tryAcquire(waitMillis,TimeUnit.MILLISECONDS))
                throw new TimeoutException("Rotation queue timeout");
            try {return ring.rotate(Backend.HANDLE);}
            finally {replacements.release();}
        }
        KeyRing internalForTest(){return ring;}
        @Override public synchronized void close(){
            if(!closed) {
                ring.close();
                closed=true;
                owners.release();
            }
        }
    }
}
