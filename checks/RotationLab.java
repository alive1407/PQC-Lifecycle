package lab.pqc;

import java.nio.file.Path;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.KEM;

/** Deterministic overlap: four admitted users hold old leases through publication. */
public final class RotationLab {
    private RotationLab() {}
    private static void check(boolean ok) { if(!ok) throw new IllegalStateException("Rotation invariant"); }
    private static void exercise(Session session,Algorithm a,PublicKey pub) throws GeneralSecurityException {
        if (a==Algorithm.SIGN) {
            var verifier=Signature.getInstance(a.name,"SUN");
            verifier.initVerify(pub);
            byte[] message=new byte[1024];
            verifier.update(message);
            check(verifier.verify(session.sign(message)));
        } else {
            var e=KEM.getInstance("ML-KEM","SunJCE").newEncapsulator(pub).encapsulate();
            byte[] expected=e.key().getEncoded();
            try {
                byte[] result=session.decapsulate(e.encapsulation());
                try { check(MessageDigest.isEqual(expected,result)); }
                finally {Arrays.fill(result,(byte)0);}
            } finally {Arrays.fill(expected,(byte)0);}
        }
    }
    public static void main(String[] args) throws Exception {
        var model=PanelStudy.load(Path.of(args[0]));
        int rounds=Integer.parseInt(args[1]);
        int delay=Integer.parseInt(args[2]);
        if(rounds<1 || rounds>5000 || delay<0 || delay>3000) throw new IllegalArgumentException();
        System.out.println("algorithm,round,backend,policy,planned,version,overlap_slots,remaining_slots,old_checked,new_checked,stale_denied,policy_denied,exception_released,publication_us,rotation_us");
        try(var pool=Executors.newFixedThreadPool(5)) {
            for(var a:Algorithm.values()) {
                try(var ring=new KeyRing(a,EnumSet.of(Backend.HANDLE,Backend.MANAGED))) {
                    ring.rotate(Backend.HANDLE);
                    for(int i=1;i<=rounds;i++) {
                        long old=ring.version();
                        var oldPub=PanelStudy.publicKey(a,ring.publicKey(old));
                        boolean constrained=i%3==0;
                        Set<Backend> eligible=constrained? Set.of(Backend.HANDLE):Set.of(Backend.HANDLE,Backend.MANAGED);
                        int forecast=new int[]{2,8,32,64}[(i-1)%4];
                        Backend next=model.pick(Selector.Policy.ADAPTIVE,a,4,forecast,eligible);
                        var ready=new CountDownLatch(4);
                        var release=new CountDownLatch(1);
                        var jobs=new ArrayList<Future<Boolean>>();
                        for(int k=0;k<4;k++) jobs.add(pool.submit(()->ring.with(old,s->{
                            ready.countDown();
                            try { check(release.await(10,TimeUnit.SECONDS)); }
                            catch (InterruptedException e){ throw new AssertionError(e); }
                            exercise(s,a,oldPub);
                            return true;
                        })));
                        check(ready.await(5,TimeUnit.SECONDS));
                        int before=Bridge.count();
                        long t=System.nanoTime();
                        var writer=pool.submit(()->ring.rotate(next));
                        long published;
                        int atSwap;
                        try {
                            while(ring.version()==old && System.nanoTime()-t<5_000_000_000L)
                                Thread.onSpinWait();
                            published=System.nanoTime();
                            check(ring.version()==old+1 && !writer.isDone());
                            atSwap=Bridge.count();
                            check(atSwap==before+(next==Backend.HANDLE?1:0));
                            try {ring.publicKey(old); throw new AssertionError("Old version accepted");}
                            catch (InvalidKeyException expected) { /* expected */ }
                            var pub=PanelStudy.publicKey(a,ring.publicKey(old+1));
                            PanelStudy.checked(ring,a,old+1,pub);
                        } finally {release.countDown();}
                        check(writer.get(10,TimeUnit.SECONDS)==old+1);
                        long elapsed=System.nanoTime()-t;
                        for(var job:jobs) check(job.get());
                        try {ring.rotate(Backend.BYTES); throw new AssertionError("Denied backend accepted");}
                        catch(SecurityException expected){ /* expected */ }
                        try {ring.with(old+1,s->{throw new IllegalArgumentException("planned");});throw new AssertionError();}
                        catch(IllegalArgumentException expected){ /* expected */ }
                        check(ring.version()==old+1 && Bridge.count()==(next==Backend.HANDLE?1:0));
                        System.out.printf(Locale.ROOT,"%s,%d,%s,%s,%d,%d,%d,%d,4,1,1,1,1,%d,%d%n",
                            a,i,next,constrained?"NATIVE_ONLY":"NO_BYTE_JNI",forecast,old+1,atSwap,
                            Bridge.count(),(published-t)/1000,elapsed/1000);
                        if(delay>0) Thread.sleep(delay);
                    }
                }
                check(Bridge.count()==0);
            }
        }
        System.err.println("PASS: both rings closed, native slots = 0");
    }
}
