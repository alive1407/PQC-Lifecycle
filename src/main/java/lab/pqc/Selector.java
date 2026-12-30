package lab.pqc;

import java.util.*;

/** Frozen two-point cost model, fitted separately by algorithm and worker count. */
final class Selector {
    enum Policy { MANAGED, BYTES, HANDLE, RULE, SLOPE, ADAPTIVE }
    record Cell(Algorithm algorithm,int workers,Backend backend) {}
    record Cost(double fixed,double perCall) {
        Cost {
            if (!Double.isFinite(fixed+perCall) || fixed<0 || perCall<=0)
                throw new IllegalArgumentException("Invalid calibration");
        }
        static Cost fit(long one,long many) {
            double slope=Math.max(1.0,(many-(double)one)/23.0);
            return new Cost(Math.max(0,one-slope),slope);
        }
    }
    private final Map<Cell,Cost> costs;
    Selector(Map<Cell,Cost> values) {costs=Map.copyOf(values);}
    Backend pick(Policy policy,Algorithm a,int workers,int predicted,Set<Backend> eligible) {
        if (eligible.isEmpty()||workers<1||predicted<1) throw new IllegalArgumentException();
        Backend fixed=switch (policy) {
            case MANAGED -> Backend.MANAGED;
            case BYTES -> Backend.BYTES;
            case HANDLE -> Backend.HANDLE;
            case RULE -> a==Algorithm.SIGN?Backend.MANAGED:Backend.HANDLE;
            default -> null;
        };
        if (fixed!=null) {
            if(!eligible.contains(fixed)) throw new SecurityException("Fixed backend denied");
            return fixed;
        }
        Backend best=null;
        double min=Double.POSITIVE_INFINITY;
        for (Backend b:Backend.values()) if(eligible.contains(b)) {
            Cost c=costs.get(new Cell(a,workers,b));
            if(c==null) throw new IllegalStateException("Missing profile");
            double score=(policy==Policy.SLOPE?0:c.fixed)+predicted*c.perCall;
            if(score<min){ min=score; best=b; }
        }
        return Objects.requireNonNull(best);
    }
}
