package lab.pqc;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.security.InvalidKeyException;

/** Matched, synchronized replacement bursts with controlled outstanding leases. */
public final class PressureStudy {
    private PressureStudy(){}
    enum Mode { FIXED, BACKOFF, SERIAL, BUDGET }
    record Case(Mode mode,int reserve,int holdMs){}
    static void check(boolean ok){if(!ok) throw new IllegalStateException("Capacity test failed");}
    private static void one(ExecutorService pool,Case c,int block,int order) throws Exception {
        int active=NativeBudget.CAPACITY-c.reserve;
        var owners=new ArrayList<AutoCloseable>();
        var rings=new ArrayList<KeyRing>();
        var planned=new ArrayList<NativeBudget.Owner>();
        var budget=new NativeBudget(c.reserve);
        var serial=new Semaphore(1,true);
        var ready=new CountDownLatch(8);
        var release=new CountDownLatch(1);
        var go=new CountDownLatch(1);
        var waiting=new CountDownLatch(8);
        var entered=new CountDownLatch(8);
        var rejected=new AtomicInteger();
        var peak=new AtomicInteger();
        var workers=new ArrayList<Future<Boolean>>();
        var readers=new ArrayList<Future<Integer>>();
        try {
            for(int i=0;i<active;i++) {
                if(c.mode==Mode.BUDGET) {
                    var o=budget.create(Algorithm.KEM);
                    owners.add(o);planned.add(o);rings.add(o.internalForTest());
                } else {
                    var r=new KeyRing(Algorithm.KEM,Set.of(Backend.HANDLE));
                    owners.add(r);r.rotate(Backend.HANDLE);rings.add(r);
                }
            }
            check(Bridge.count()==active);
            if(c.mode==Mode.BUDGET) {
                try {owners.add(budget.create(Algorithm.KEM));throw new AssertionError("Owner cap");}
                catch(RejectedExecutionException expected) { /* refused before JNI */ }
            }
            for(int i=0;i<8;i++){
                var r=rings.get(i);
                int index=i;
                readers.add(pool.submit(()->r.with(1,s->{
                    ready.countDown();
                    try {check(release.await(10,TimeUnit.SECONDS));}
                    catch(InterruptedException e){throw new AssertionError(e);}
                    return s.publicKey().length;
                })));
                workers.add(pool.submit(()->{
                    waiting.countDown();go.await();entered.countDown();
                    if(c.mode==Mode.BUDGET) return planned.get(index).replace(5000)==2;
                    if(c.mode==Mode.SERIAL) {
                        if(!serial.tryAcquire(5000,TimeUnit.MILLISECONDS))return false;
                        try{return r.rotate(Backend.HANDLE)==2;}
                        finally{serial.release();}
                    }
                    var jitter=new Random(718219L+block*1000L+order*10L+index);
                    int cap=1;
                    long deadline=System.nanoTime()+5_000_000_000L;
                    do {
                        try{return r.rotate(Backend.HANDLE)==2;}
                        catch(IllegalStateException e) {
                            if(!"No native slot available".equals(e.getMessage())) throw e;
                            rejected.incrementAndGet();
                            if(c.mode==Mode.FIXED) Thread.sleep(1);
                            else {
                                Thread.sleep(1+jitter.nextInt(cap));
                                cap=Math.min(8,cap*2);
                            }
                        }
                    } while(System.nanoTime()<deadline);
                    return false;
                }));
            }
            check(ready.await(5,TimeUnit.SECONDS)&&waiting.await(5,TimeUnit.SECONDS));
            long start=System.nanoTime();
            go.countDown(); check(entered.await(5,TimeUnit.SECONDS));
            if(c.holdMs>0)Thread.sleep(c.holdMs);
            peak.set(Bridge.count());
            long held=(System.nanoTime()-start)/1000;
            release.countDown();
            int success=0;
            for(var job:workers) if(job.get(10,TimeUnit.SECONDS)) success++;
            long done=(System.nanoTime()-start)/1000;
            for(var f:readers) check(f.get()>0);
            check(Bridge.count()==active);
            for(int i=0;i<8;i++) {
                KeyRing r=rings.get(i);
                if(r.version()==2) {
                    try {r.publicKey(1); throw new AssertionError("Stale admitted");}
                    catch(InvalidKeyException expected) { /* retired */ }
                } else check(r.version()==1);
                PanelStudy.checked(r,Algorithm.KEM,r.version(),PanelStudy.publicKey(Algorithm.KEM,r.publicKey(r.version())));
            }
            System.out.printf(Locale.ROOT,"%d,%d,%s,%d,%d,%d,8,%d,%d,%d,%d,%d,8%n",
                block,order,c.mode,c.holdMs,c.reserve,active,success,rejected.get(),peak.get(),held,done);
        } finally {
            go.countDown();release.countDown();
            for(var o:owners)o.close();
        }
        check(Bridge.count()==0);
    }
    public static void main(String[] args) throws Exception {
        int block=Integer.parseInt(args[0]);
        System.out.println("block,order,mode,target_ms,reserve,owners,requested,completed,rejections,sample_slots,held_us,total_us,verified");
        try(var pool=Executors.newFixedThreadPool(16)){
            for(int b=block;b<=block;b++){
                List<Case> cases=new ArrayList<>();
                for(int hold:new int[]{0,15}) for(int reserve:new int[]{1,4,8}) for(Mode m:Mode.values()) cases.add(new Case(m,reserve,hold));
                Collections.shuffle(cases,new Random(41300L+b));
                int i=0;
                for(var c:cases)one(pool,c,b,i++);
            }
        }
        System.err.println("PASS: all remaining keys verified, native slots = 0");
    }
}
