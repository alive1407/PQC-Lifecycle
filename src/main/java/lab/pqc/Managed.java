package lab.pqc;

import java.io.IOException;
import java.security.*;
import java.security.spec.PKCS8EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.security.auth.DestroyFailedException;
import org.bouncycastle.jcajce.interfaces.MLDSAPrivateKey;
import org.bouncycastle.jcajce.interfaces.MLKEMPrivateKey;
import org.bouncycastle.jce.provider.BouncyCastleProvider;

final class Managed extends Session {
    static final Provider BC = new BouncyCastleProvider();
    private final Algorithm alg;
    private final PublicKey pub;
    private PrivateKey key;

    Managed(Algorithm alg, Origin origin) throws IOException, GeneralSecurityException {
        super(alg);
        this.alg = alg;
        if (!BC.getVersionStr().equals("1.87")) throw new ProviderException("Unexpected BC");
        if (origin == Origin.GENERATE) {
            KeyPair pair = KeyPairGenerator.getInstance(alg.name, BC).generateKeyPair();
            key = pair.getPrivate();
            pub = pair.getPublic();
        } else {
            byte[] input = readFixture(alg);
            try {
                key = KeyFactory.getInstance(alg.name, BC).generatePrivate(new PKCS8EncodedKeySpec(input));
                pub = switch (alg) {
                    case SIGN -> ((MLDSAPrivateKey)key).getPublicKey();
                    case KEM -> ((MLKEMPrivateKey)key).getPublicKey();
                };
            } catch (RuntimeException | Error e) {
                if (key != null) {
                    try { dispose(); } catch (DestroyFailedException cleanup) { e.addSuppressed(cleanup); }
                }
                throw e;
            } finally { Arrays.fill(input, (byte)0); }
        }
    }

    @Override byte[] publicDer() { return pub.getEncoded(); }

    @Override byte[] operate(byte[] input) throws GeneralSecurityException {
        if (alg == Algorithm.SIGN) {
            Signature signer = Signature.getInstance(alg.name, BC);
            signer.initSign(key);
            signer.update(input);
            return signer.sign();
        }
        return KEM.getInstance(alg.name, BC).newDecapsulator(key)
                .decapsulate(input).getEncoded();
    }

    @Override void dispose() throws DestroyFailedException {
        try {
            key.destroy();
            if (!key.isDestroyed()) throw new DestroyFailedException("BC destruction unconfirmed");
        } finally { key = null; }
    }
}
