from __future__ import annotations

from Crypto.Hash import SHA1
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from Crypto.Util.number import GCD, getPrime, inverse

from .card_client import APPLET_AID, CLA_SECURITY, CHALLENGE_LEN, INS_GEN_KEY, INS_GET_PUB, INS_SIGN, SW_OK


class MockCardConnection:
    def __init__(self, selected: bool = True) -> None:
        self.key = _generate_rsa512()
        self.selected = selected
        # 新增：用于暂存 T=0 协议产生的签名数据
        self._pending_signature: list[int] | None = None

    def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
        if apdu == [0x00, 0xA4, 0x04, 0x00, len(APPLET_AID), *APPLET_AID]:
            self.selected = True
            return [], *SW_OK

        if not self.selected:
            return [], 0x69, 0x99

        # === 新增：支持 T=0 协议标准的 GET RESPONSE (0x00, 0xC0) 指令 ===
        if len(apdu) >= 2 and apdu[0] == 0x00 and apdu[1] == 0xC0:
            if self._pending_signature is not None:
                sig = self._pending_signature
                self._pending_signature = None
                return sig, *SW_OK
            return [], 0x6F, 0x00

        if len(apdu) < 4 or apdu[0] != CLA_SECURITY:
            return [], 0x6E, 0x00

        ins = apdu[1]
        if ins == INS_GEN_KEY:
            self.key = _generate_rsa512()
            return [], *SW_OK
        if ins == INS_GET_PUB:
            return list(self._public_key_payload()), *SW_OK

        if ins == INS_SIGN:
            if apdu[4] != CHALLENGE_LEN:
                return [], 0x67, 0x00

            # 精确截取前 32 字节作为 Challenge，无视末尾的 Le 长度限制字节
            challenge_bytes = bytes(apdu[5:5 + CHALLENGE_LEN])
            if len(challenge_bytes) != CHALLENGE_LEN:
                return [], 0x67, 0x00

            digest = SHA1.new(challenge_bytes)
            signature = pkcs1_15.new(self.key).sign(digest)

            # === 新增：如果检测到追加了 Le 字节（总长 38），完美复现真卡的 61 40 行为 ===
            if len(apdu) == 38:
                self._pending_signature = list(signature)
                return [], 0x61, 0x40

            return list(signature), *SW_OK

        return [], 0x6D, 0x00

    def _public_key_payload(self) -> bytes:
        public_key = self.key.publickey()
        modulus = int(public_key.n).to_bytes(64, "big")
        exponent = int(public_key.e).to_bytes((int(public_key.e).bit_length() + 7) // 8, "big")
        return len(modulus).to_bytes(2, "big") + modulus + len(exponent).to_bytes(2, "big") + exponent


def _generate_rsa512() -> RSA.RsaKey:
    exponent = 65537
    while True:
        p = getPrime(256)
        q = getPrime(256)
        if p == q:
            continue
        modulus = p * q
        phi = (p - 1) * (q - 1)
        if modulus.bit_length() == 512 and GCD(exponent, phi) == 1:
            private_exponent = inverse(exponent, phi)
            return RSA.construct((modulus, exponent, private_exponent, p, q), consistency_check=True)