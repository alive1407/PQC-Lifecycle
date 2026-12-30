package lab.pqc;

/** Package-private JNI boundary. The handle API has no private-key getter. */
@SuppressWarnings("restricted") // JNI enabled explicitly for this isolated lab process.
final class Bridge {
    private Bridge() {}
    static { System.loadLibrary("pqc"); }

    static native String version();
    static native byte[] generateBytes(int algorithm);
    static native byte[] publicBytes(int algorithm, byte[] encoded);
    static native byte[] useBytes(int algorithm, byte[] encoded, byte[] input);

    static native long open(int algorithm, boolean fromFixture);
    static native byte[] publicHandle(long token, int algorithm);
    static native byte[] useHandle(long token, int algorithm, byte[] input);
    static native void release(long token);
    static native int count();
}
