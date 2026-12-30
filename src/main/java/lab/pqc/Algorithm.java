package lab.pqc;

public enum Algorithm {
    SIGN(1, "ML-DSA-65"), KEM(2, "ML-KEM-768");

    final int id;
    final String name;
    Algorithm(int id, String name) { this.id = id; this.name = name; }
}
