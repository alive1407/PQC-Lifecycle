package lab.pqc;

import static org.junit.jupiter.api.Assertions.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import org.bouncycastle.asn1.*;
import org.bouncycastle.asn1.pkcs.PrivateKeyInfo;
import org.bouncycastle.asn1.x509.AlgorithmIdentifier;
import org.bouncycastle.crypto.params.*;
import org.bouncycastle.crypto.signers.MLDSASigner;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class VectorTest {
    private final Properties data = new Properties();
    @BeforeEach void load() throws Exception {
        String fixtureRoot = System.getenv("PQC_TEST_DIR");
        if (fixtureRoot == null || !Files.isSameFile(Path.of(fixtureRoot),Path.of(".")))
            throw new IllegalStateException("Start through the isolated test runner");
        try (var in = getClass().getResourceAsStream("/acvp.properties")) { data.load(in); }
    }
    private byte[] field(int id, String name) {
        return HexFormat.of().parseHex(data.getProperty(id+"."+name));
    }

    @ParameterizedTest @ValueSource(ints={32,33})
    void publicSignature(int id) {
        var pk = new MLDSAPublicKeyParameters(MLDSAParameters.ml_dsa_65,field(id,"pk"));
        var verify = new MLDSASigner();
        verify.init(false,new ParametersWithContext(pk,field(id,"context")));
        byte[] message = field(id,"message");
        verify.update(message,0,message.length);
        assertEquals(id==32,verify.verifySignature(field(id,"signature")));
    }

    // This changes only a disposable fixture within the test runner's private directory.
    @ParameterizedTest @ValueSource(ints={86,87})
    void decapsulation(int id) throws Exception {
        var oid = new ASN1ObjectIdentifier("2.16.840.1.101.3.4.4.2");
        var der = new PrivateKeyInfo(new AlgorithmIdentifier(oid),new DEROctetString(field(id,"dk")));
        Path path = Path.of("test-fixtures","ML-KEM-768.der");
        byte[] original = Files.readAllBytes(path);
        try {
            Files.write(path,der.getEncoded());
            for (Backend b : Backend.values()) {
                try (var s = Session.open(b,Algorithm.KEM,Origin.IMPORT)) {
                    byte[] actual = s.decapsulate(field(id,"c"));
                    try { assertTrue(MessageDigest.isEqual(field(id,"k"),actual),b.name()); }
                    finally { Arrays.fill(actual,(byte)0); }
                }
            }
        } finally {
            try { Files.write(path,original); } finally { Arrays.fill(original,(byte)0); }
        }
    }

    @Test void damagedImport() throws Exception {
        Path path = Path.of("test-fixtures","ML-DSA-65.der");
        byte[] original = Files.readAllBytes(path);
        try {
            Files.write(path,new byte[]{1,2,3});
            for (Backend b : Backend.values()) {
                assertThrows(Exception.class, () -> Session.open(b,Algorithm.SIGN,Origin.IMPORT));
                assertEquals(0,Bridge.count());
            }
        } finally {
            try { Files.write(path,original); } finally { Arrays.fill(original,(byte)0); }
        }
    }
}
