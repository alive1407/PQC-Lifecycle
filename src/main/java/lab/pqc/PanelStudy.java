package lab.pqc;

import java.nio.file.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.KEM;
import static lab.pqc.Selector.*;

/** Paired session study. Standard output carries only measurements. */
public final class PanelStudy {
    private PanelStudy() {}
    static final Set<Backend> ALL=Set.copyOf(EnumSet.allOf(Backend.class));
    private static final byte[] MESSAGE=new byte[1024];
    private record Scenario(Algorithm algorithm,int workers,int calls) {}
    private record Sample(long elapsed,long[] latencies) {}
    static PublicKey publicKey(Algorithm a,byte[] der) throws GeneralSecurityException {
        return KeyFactory.getInstance(a.name,a==Algorithm.SIGN?"SUN":"SunJCE")
                .generatePublic(new X509EncodedKeySpec(der));
    }
    static void checked(KeyRing ring,Algorithm a,long v,PublicKey pub) throws GeneralSecurityException {
        if (a==Algorithm.SIGN) {
            Signature verifier=Signature.getInstance(a.name,"SUN");
            verifier.initVerify(pub);
            verifier.update(MESSAGE);
            if (!verifier.verify(ring.sign(v,MESSAGE))) throw new SignatureException("Invalid signature");
        } else {
            var enc=KEM.getInstance("ML-KEM","SunJCE").newEncapsulator(pub).encapsulate();
            byte[] expected=enc.key().getEncoded();
            try {
                byte[] actual=ring.decapsulate(v,enc.encapsulation());
                try {
                    if (!MessageDigest.isEqual(expected,actual)) throw new GeneralSecurityException("KEM mismatch");
                } finally {Arrays.fill(actual,(byte)0);}
            } finally {Arrays.fill(expected,(byte)0);}
        }
    }
    private static Sample run(ExecutorService pool,Scenario x,Backend b,long start) throws Exception {
        long[] lat=new long[x.calls];
        try (var ring=new KeyRing(x.algorithm,ALL)) {
            long version=ring.rotate(b);
            var pub=publicKey(x.algorithm,ring.publicKey(version));
            List<Callable<Void>> jobs=new ArrayList<>();
            for(int j=0;j<x.workers;j++) {
                int first=j;
                jobs.add(()->{
                    for(int i=first;i<x.calls;i+=x.workers) {
                        long then=System.nanoTime();
                        checked(ring,x.algorithm,version,pub);
                        lat[i]=System.nanoTime()-then;
                    }
                    return null;
                });
            }
            for(var result:pool.invokeAll(jobs)) result.get();
        }
        long elapsed=System.nanoTime()-start;
        if(Bridge.count()!=0 || Arrays.stream(lat).min().orElseThrow()<1) throw new IllegalStateException("Trial");
        return new Sample(elapsed,lat);
    }
    private static List<Cell> cells() {
        var list=new ArrayList<Cell>();
        for(var a:Algorithm.values()) for(int w:new int[]{1,4}) for(var b:Backend.values())
            list.add(new Cell(a,w,b));
        return list;
    }
    private static void calibrate(ExecutorService pool) throws Exception {
        System.out.println("algorithm,workers,backend,rep,one_ns,many_ns");
        var list=cells();
        for(int rep=0;rep<11;rep++) {
            Collections.shuffle(list,new Random(4817L+rep));
            for(var c:list) {
                long one=run(pool,new Scenario(c.algorithm(),c.workers(),1),c.backend(),System.nanoTime()).elapsed;
                long many=run(pool,new Scenario(c.algorithm(),c.workers(),24),c.backend(),System.nanoTime()).elapsed;
                System.out.println(c.algorithm()+","+c.workers()+","+c.backend()+","+rep+","+one+","+many);
            }
        }
    }
    static Selector load(Path profile) throws Exception {
        Map<Cell,List<Long>> one=new HashMap<>(), many=new HashMap<>();
        for(String line:Files.readAllLines(profile).subList(1,133)) {
            String[] r=line.split(",");
            var key=new Cell(Algorithm.valueOf(r[0]),Integer.parseInt(r[1]),Backend.valueOf(r[2]));
            one.computeIfAbsent(key,k->new ArrayList<>()).add(Long.valueOf(r[4]));
            many.computeIfAbsent(key,k->new ArrayList<>()).add(Long.valueOf(r[5]));
        }
        Map<Cell,Cost> fit=new HashMap<>();
        for(var c:cells()) {
            var lo=one.get(c); var hi=many.get(c);
            if (lo.size()!=11 || hi.size()!=11) throw new IllegalArgumentException("Calibration incomplete");
            Collections.sort(lo); Collections.sort(hi);
            fit.put(c,Cost.fit(lo.get(5),hi.get(5)));
        }
        return new Selector(fit);
    }
    private static void block(ExecutorService pool,Selector model,int id) throws Exception {
        var rng=new Random(91991L+id);
        var cases=new ArrayList<Scenario>();
        for(var a:Algorithm.values()) for(int w:new int[]{1,4}) for(int n:new int[]{2,8,32,64})
            cases.add(new Scenario(a,w,n));
        Collections.shuffle(cases,rng);
        System.out.println("block,order,algorithm,workers,calls,policy,backend,total_ns,latency_ns");
        int order=0;
        for(Scenario x:cases) {
            var policies=new ArrayList<>(List.of(Selector.Policy.values()));
            Collections.shuffle(policies,rng);
            for(var p:policies) {
                long t=System.nanoTime();
                Backend b=model.pick(p,x.algorithm,x.workers,x.calls,ALL);
                var sample=run(pool,x,b,t);
                StringJoiner join=new StringJoiner(" ");
                for(long v:sample.latencies) join.add(Long.toString(v));
                System.out.println(id+","+(order++)+","+x.algorithm+","+x.workers+","+x.calls+","+p+","+b+","+sample.elapsed+","+join);
            }
        }
    }
    public static void main(String[] args) throws Exception {
        try(var pool=Executors.newFixedThreadPool(4)) {
            var warm=cells();
            Collections.shuffle(warm,new Random(714L+Integer.parseInt(args[0])));
            for(int round=0;round<2;round++) for(Cell c:warm)
                run(pool,new Scenario(c.algorithm(),c.workers(),12),c.backend(),System.nanoTime());
            if(args.length==1) calibrate(pool);
            else block(pool,load(Path.of(args[1])),Integer.parseInt(args[0]));
        }
    }
}
