package lab.pqc;

import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import java.util.concurrent.*;
import java.security.*;
import java.nio.file.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import static lab.pqc.Selector.*;

@Timeout(30)
class RotationTest {
    @AfterEach void drained(){assertEquals(0,Bridge.count());}
    @ParameterizedTest @EnumSource(Algorithm.class)
    void replacementAndStaleRefusal(Algorithm alg) throws Exception {
        var ring=new KeyRing(alg,PanelStudy.ALL);
        try(ring) {
            assertThrows(IllegalStateException.class,()->ring.publicKey(0));
            for(Backend b:Backend.values()) {
                long v=ring.rotate(b);
                var key=PanelStudy.publicKey(alg,ring.publicKey(v));
                PanelStudy.checked(ring,alg,v,key);
                assertThrows(InvalidKeyException.class,()->ring.publicKey(v-1));
                assertThrows(InvalidKeyException.class,()->ring.publicKey(v+1));
                assertThrows(IllegalArgumentException.class,()->ring.with(v,s->{throw new IllegalArgumentException();}));
            }
        }
        ring.close();
        assertEquals(0L,ring.version());
        assertThrows(IllegalStateException.class,()->ring.rotate(Backend.HANDLE));
    }
    @Test void noDowngrade() throws Exception {
        var allow=EnumSet.of(Backend.HANDLE);
        try(var r=new KeyRing(Algorithm.SIGN,allow)) {
            allow.add(Backend.BYTES);
            long old=r.rotate(Backend.HANDLE);
            assertThrows(SecurityException.class,()->r.rotate(Backend.BYTES));
            assertThrows(SecurityException.class,()->r.rotate(Backend.MANAGED));
            assertEquals(old,r.version());
            assertEquals(3309,r.sign(old,new byte[0]).length);
        }
    }
    @Test void concurrentWriters() throws Exception {
        try(var r=new KeyRing(Algorithm.KEM,PanelStudy.ALL);var pool=Executors.newFixedThreadPool(8)){
            var set=new HashSet<Long>();
            List<Future<Long>> pending=new ArrayList<>();
            for(int i=0;i<64;i++) pending.add(pool.submit(()->r.rotate(Backend.HANDLE)));
            for(var result:pending) assertTrue(set.add(result.get()));
            assertEquals(64L,r.version());
            assertEquals(1,Bridge.count());
        }
    }
    @Test void exhaustedCapacityPreservesOwner() throws Exception {
        var all=new ArrayList<Session>();
        try(var r=new KeyRing(Algorithm.KEM,PanelStudy.ALL)){
            long old=r.rotate(Backend.HANDLE);
            try {
                for(int i=1;i<256;i++) all.add(Session.open(Backend.HANDLE,Algorithm.KEM,Origin.GENERATE));
                assertThrows(IllegalStateException.class,()->r.rotate(Backend.HANDLE));
                assertEquals(old,r.version());
                PanelStudy.checked(r,Algorithm.KEM,old,PanelStudy.publicKey(Algorithm.KEM,r.publicKey(old)));
            } finally {all.forEach(Session::close);}
            assertEquals(old+1,r.rotate(Backend.HANDLE));
        }
    }
    @Test void forcedOverlap() throws Exception {
        var ready=new CountDownLatch(1);
        var release=new CountDownLatch(1);
        try(var ring=new KeyRing(Algorithm.SIGN,PanelStudy.ALL);var pool=Executors.newFixedThreadPool(2)){
            long old=ring.rotate(Backend.HANDLE);
            var reader=pool.submit(()->ring.with(old,s->{
                ready.countDown();
                try { assertTrue(release.await(5,TimeUnit.SECONDS)); }
                catch(InterruptedException ex){throw new AssertionError(ex);}
                return s.sign(new byte[32]).length;
            }));
            assertTrue(ready.await(5,TimeUnit.SECONDS));
            var writer=pool.submit(()->ring.rotate(Backend.HANDLE));
            try {
                long end=System.nanoTime()+TimeUnit.SECONDS.toNanos(4);
                while(ring.version()==old && System.nanoTime()<end) Thread.sleep(1);
                assertEquals(old+1,ring.version());
                assertFalse(writer.isDone());
                assertEquals(2,Bridge.count());
                assertThrows(InvalidKeyException.class,()->ring.sign(old,new byte[32]));
                assertEquals(3309,ring.sign(old+1,new byte[32]).length);
            } finally {release.countDown();}
            assertEquals(3309,reader.get());
            assertEquals(2L,writer.get());
            assertEquals(1,Bridge.count());
        }
    }
    @Test void candidateFailurePreservesCurrentVersion() throws Exception {
        if(!Files.isSameFile(Path.of(System.getenv("PQC_TEST_DIR")),Path.of("."))) fail("Bad test location");
        Path p=Path.of("test-fixtures/ML-KEM-768.der");
        Path spare=p.resolveSibling("temporary-safe-copy");
        try(var ring=new KeyRing(Algorithm.KEM,PanelStudy.ALL)) {
            long old=ring.rotate(Backend.HANDLE);
            Files.move(p,spare);
            try {
                assertThrows(ProviderException.class,()->ring.rotate(Backend.HANDLE,Origin.IMPORT));
                assertEquals(old,ring.version());
                assertEquals(1,Bridge.count());
            } finally { Files.move(spare,p); }
        }
    }
    @Test void policyAndBreakEven(){
        Map<Cell,Cost> m=new HashMap<>();
        m.put(new Cell(Algorithm.KEM,1,Backend.BYTES),new Cost(0,500));
        m.put(new Cell(Algorithm.KEM,1,Backend.MANAGED),new Cost(20,20));
        m.put(new Cell(Algorithm.KEM,1,Backend.HANDLE),new Cost(200,1));
        var selector=new Selector(m);
        var p=Selector.Policy.ADAPTIVE;
        assertEquals(Backend.MANAGED,selector.pick(p,Algorithm.KEM,1,3,PanelStudy.ALL));
        assertEquals(Backend.HANDLE,selector.pick(p,Algorithm.KEM,1,40,PanelStudy.ALL));
        assertEquals(Backend.HANDLE,selector.pick(p,Algorithm.KEM,1,3,Set.of(Backend.HANDLE)));
        assertThrows(IllegalStateException.class,()->selector.pick(p,Algorithm.KEM,8,3,PanelStudy.ALL));
        assertThrows(IllegalArgumentException.class,()->selector.pick(p,Algorithm.KEM,1,3,Set.of()));
        assertThrows(SecurityException.class,()->selector.pick(Selector.Policy.BYTES,Algorithm.KEM,1,3,Set.of(Backend.HANDLE)));
        assertThrows(IllegalArgumentException.class,()->new Cost(Double.NaN,1));
    }
}
