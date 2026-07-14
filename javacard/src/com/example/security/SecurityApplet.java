package com.example.security;

import javacard.framework.APDU;
import javacard.framework.Applet;
import javacard.framework.ISO7816;
import javacard.framework.ISOException;
import javacard.security.KeyPair;
import javacard.security.RSAPrivateCrtKey;
import javacard.security.RSAPublicKey;
import javacard.security.Signature;

public final class SecurityApplet extends Applet {
    private static final byte CLA_SECURITY = (byte) 0x80;

    private static final byte INS_GEN_KEY = (byte) 0x10;
    private static final byte INS_GET_PUB = (byte) 0xCA;
    private static final byte INS_SIGN = (byte) 0x2A;

    private static final short CHALLENGE_LEN = (short) 32;
    private static final short RSA_KEY_LEN = (short) 512;
    private static final short MODULUS_LEN = (short) 64;
    private static final short EXPONENT_MAX_LEN = (short) 4;

    private final KeyPair kp;
    private final RSAPublicKey rpk;
    private final RSAPrivateCrtKey priKey;
    private final Signature signature;
    private final byte[] scratch;

    private SecurityApplet() {
        kp = new KeyPair(KeyPair.ALG_RSA_CRT, RSA_KEY_LEN);
        rpk = (RSAPublicKey) kp.getPublic();
        priKey = (RSAPrivateCrtKey) kp.getPrivate();
        signature = Signature.getInstance(Signature.ALG_RSA_SHA_PKCS1, false);
        scratch = new byte[(short) (MODULUS_LEN + EXPONENT_MAX_LEN + 4)];
        register();
    }

    public static void install(byte[] bArray, short bOffset, byte bLength) {
        new SecurityApplet();
    }

    public void process(APDU apdu) {
        if (selectingApplet()) {
            return;
        }

        byte[] buffer = apdu.getBuffer();
        if (buffer[ISO7816.OFFSET_CLA] != CLA_SECURITY) {
            ISOException.throwIt(ISO7816.SW_CLA_NOT_SUPPORTED);
        }

        switch (buffer[ISO7816.OFFSET_INS]) {
            case INS_GEN_KEY:
                generateKey();
                return;
            case INS_GET_PUB:
                exportPublicKey(apdu);
                return;
            case INS_SIGN:
                signChallenge(apdu);
                return;
            default:
                ISOException.throwIt(ISO7816.SW_INS_NOT_SUPPORTED);
        }
    }

    private void generateKey() {
        kp.genKeyPair();
    }

    private void exportPublicKey(APDU apdu) {
        short offset = 0;
        short modulusLen = rpk.getModulus(scratch, (short) 2);
        scratch[offset++] = (byte) (modulusLen >> 8);
        scratch[offset++] = (byte) modulusLen;

        offset = (short) (offset + modulusLen);
        short exponentLen = rpk.getExponent(scratch, (short) (offset + 2));
        scratch[offset++] = (byte) (exponentLen >> 8);
        scratch[offset++] = (byte) exponentLen;

        short totalLen = (short) (2 + modulusLen + 2 + exponentLen);
        apdu.setOutgoing();
        apdu.setOutgoingLength(totalLen);
        apdu.sendBytesLong(scratch, (short) 0, totalLen);
    }

    private void signChallenge(APDU apdu) {
        byte[] buffer = apdu.getBuffer();
        short incomingLen = apdu.setIncomingAndReceive();

        if (incomingLen != CHALLENGE_LEN || (buffer[ISO7816.OFFSET_LC] & 0xFF) != CHALLENGE_LEN) {
            ISOException.throwIt(ISO7816.SW_WRONG_LENGTH);
        }

        signature.init(priKey, Signature.MODE_SIGN);
        short signatureLen = signature.sign(buffer, ISO7816.OFFSET_CDATA, CHALLENGE_LEN, scratch, (short) 0);

        apdu.setOutgoing();
        apdu.setOutgoingLength(signatureLen);
        apdu.sendBytesLong(scratch, (short) 0, signatureLen);
    }
}
