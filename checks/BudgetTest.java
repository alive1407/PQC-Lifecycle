package lab.pqc;
import java.util.concurrent.*;
import java.security.InvalidKeyException;

/** Exercise queue timeout without waiting on a fabricated clock. */
public final class BudgetTest {
    private BudgetTest(){}
    private static void require(boolean ok){if(!ok)throw new AssertionError();}
    public static void main(String[] args) throws Exception {
        for(int n:new int[]{0,256}) {
            try {new NativeBudget(n); throw new AssertionError();}
            catch(IllegalArgumentException expected) { /* expected */ }
        }
        var manager=new NativeBudget(1);
        try(var first=manager.create(Algorithm.KEM);var second=manager.create(Algorithm.SIGN);
            var pool=Executors.newFixedThreadPool(2)) {
            var ready=new CountDownLatch(1);
            var release=new CountDownLatch(1);
            var lease=pool.submit(()->first.internalForTest().with(1,s->{
                ready.countDown();
                try {require(release.await(10,TimeUnit.SECONDS));}
                catch(InterruptedException e){throw new AssertionError(e);}
                return s.publicKey().length;
            }));
            require(ready.await(5,TimeUnit.SECONDS));
            var a=pool.submit(()->first.replace(2000));
            try {
                long end=System.nanoTime()+5_000_000_000L;
                while(first.version()==1 && System.nanoTime()<end)Thread.sleep(1);
                require(first.version()==2);
                try {second.replace(1);throw new AssertionError("Deadline ignored");}
                catch(TimeoutException expected){ /* current owner must still work */ }
                require(second.version()==1 && second.sign(1,new byte[0]).length==3309);
            } finally {release.countDown();}
            require(lease.get()>0 && a.get()==2 && second.replace(1000)==2);
            try {second.sign(1,new byte[0]);throw new AssertionError("Stale accepted");}
            catch(InvalidKeyException expected){ /* expected */ }
        }
        require(Bridge.count()==0);
        var single=new NativeBudget(255);
        var owner=single.create(Algorithm.SIGN);
        try { single.create(Algorithm.KEM);throw new AssertionError("Cap exceeded"); }
        catch(RejectedExecutionException expected) { /* expected */ }
        owner.close();owner.close();
        try(var replacement=single.create(Algorithm.KEM)){ require(replacement.version()==1); }
        require(Bridge.count()==0);
        System.out.println("PASS: reserve bounds, timeout, owner continuity, permit reuse, stale refusal and idempotent close");
    }
}
