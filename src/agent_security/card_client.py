from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

from Crypto.Hash import SHA1
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15


PACKAGE_AID = bytes.fromhex("D07002CA4410")
APPLET_AID = bytes.fromhex("D07002CA441001")
SELECT_APPLET_APDU = [0x00, 0xA4, 0x04, 0x00, len(APPLET_AID), *APPLET_AID]
CLA_SECURITY = 0x80
INS_GEN_KEY = 0x10
INS_GET_PUB = 0xCA
INS_SIGN = 0x2A
GET_PUBLIC_KEY_APDU = [CLA_SECURITY, INS_GET_PUB, 0x00, 0x00, 0x47]
CHALLENGE_LEN = 32
RSA_KEY_BITS = 512
SW_OK = (0x90, 0x00)


class CardConnection(Protocol):
    def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
        ...


@dataclass
class JavaCardSecurityClient:
    connection: CardConnection
    public_key: RSA.RsaKey | None = None
    last_challenge: bytes | None = None
    last_signature: bytes | None = None

    @classmethod
    def connect_card(cls, aid_hex: str | None = None) -> "JavaCardSecurityClient":
        return cls(connect_card(aid_hex=aid_hex))

    def generate_key(self) -> None:
        data, sw1, sw2 = self.connection.transmit([CLA_SECURITY, INS_GEN_KEY, 0x00, 0x00, 0x00])
        _ensure_success(data, sw1, sw2)
        self.public_key = None

    def get_public_key(self) -> RSA.RsaKey:
        data, sw1, sw2 = self.connection.transmit(GET_PUBLIC_KEY_APDU)
        _ensure_success(data, sw1, sw2)
        self.public_key = parse_rsa_public_key(bytes(data))
        return self.public_key

    def sign_challenge(self, challenge_bytes: bytes) -> bytes:
        return send_challenge(self.connection, challenge_bytes)

    def send_challenge(self, challenge_bytes: bytes) -> bytes:
        return self.sign_challenge(challenge_bytes)

    def verify(self, challenge: bytes, signature: bytes, public_key: RSA.RsaKey | None = None) -> bool:
        key = public_key or self.public_key or self.get_public_key()
        return verify_signature(challenge, signature, key)

    def authenticate(self) -> bool:
        challenge = os.urandom(CHALLENGE_LEN)
        signature = self.sign_challenge(challenge)
        is_valid = self.verify(challenge, signature)
        if is_valid:
            self.last_challenge = challenge
            self.last_signature = signature
        return is_valid


def connect_card(aid_hex: str | None = None) -> CardConnection:
    try:
        from smartcard.Exceptions import CardConnectionException, NoCardException
        from smartcard.System import readers
    except ImportError as exc:
        raise RuntimeError("pyscard is required for PC/SC communication. Install requirements.txt.") from exc

    available_readers = readers()
    if not available_readers:
        raise RuntimeError("No PC/SC smart card readers or simulators were found.")

    last_error: Exception | None = None
    for reader in available_readers:
        connection = reader.createConnection()
        try:
            connection.connect()
            select_applet(connection, aid_hex=aid_hex)
            return connection
        except (CardConnectionException, NoCardException) as exc:
            last_error = exc

    raise RuntimeError("Readers were found, but no card/simulator could be connected.") from last_error


def select_applet(connection: CardConnection, aid_hex: str | None = None) -> bytes:
    aids = [_parse_aid(aid_hex)] if aid_hex else [APPLET_AID, PACKAGE_AID]
    failures: list[str] = []

    for aid in aids:
        apdu = _select_apdu(aid)
        data, sw1, sw2 = connection.transmit(apdu)
        if (sw1, sw2) == SW_OK:
            return aid
        failures.append(f"AID={aid.hex().upper()} APDU={_format_apdu(apdu)} SW={sw1:02X}{sw2:02X}")

    detail = "; ".join(failures)
    raise RuntimeError(
        "SELECT applet failed. Card returned application not found or rejected the SELECT. "
        f"Tried: {detail}. If jcshell installed a different instance AID, rerun with --aid <hex-aid>."
    )


def _select_apdu(aid: bytes) -> list[int]:
    return [0x00, 0xA4, 0x04, 0x00, len(aid), *aid]


def _parse_aid(aid_hex: str | None) -> bytes:
    if aid_hex is None:
        return APPLET_AID
    compact = aid_hex.replace(":", "").replace(" ", "")
    try:
        aid = bytes.fromhex(compact)
    except ValueError as exc:
        raise ValueError(f"invalid AID hex: {aid_hex}") from exc
    if not 5 <= len(aid) <= 16:
        raise ValueError(f"AID must be 5..16 bytes, got {len(aid)} bytes: {aid_hex}")
    return aid


def _format_apdu(apdu: list[int]) -> str:
    return " ".join(f"{byte:02X}" for byte in apdu)


def send_challenge(connection: CardConnection, challenge_bytes: bytes) -> bytes:
    if len(challenge_bytes) != CHALLENGE_LEN:
        raise ValueError(f"challenge must be exactly {CHALLENGE_LEN} bytes")

    # Windows PC/SC with T=0 can reject case-4 APDUs (Lc + data + Le)
    # before the command reaches the card. Send a case-3 APDU first, then
    # fetch the signature with GET RESPONSE if the card reports 61xx.
    apdu = [CLA_SECURITY, INS_SIGN, 0x00, 0x00, CHALLENGE_LEN, *challenge_bytes]
    data, sw1, sw2 = connection.transmit(apdu)

    if sw1 == 0x61:
        get_response_apdu = [0x00, 0xC0, 0x00, 0x00, sw2]
        data, sw1, sw2 = connection.transmit(get_response_apdu)

    _ensure_success(data, sw1, sw2)
    return bytes(data)

def parse_rsa_public_key(payload: bytes) -> RSA.RsaKey:
    if len(payload) < 4:
        raise ValueError("public key payload is too short")

    modulus_len = int.from_bytes(payload[0:2], "big")
    exponent_offset = 2 + modulus_len
    if len(payload) < exponent_offset + 2:
        raise ValueError("public key payload is truncated before exponent length")

    exponent_len = int.from_bytes(payload[exponent_offset : exponent_offset + 2], "big")
    exponent_start = exponent_offset + 2
    exponent_end = exponent_start + exponent_len
    if len(payload) != exponent_end:
        raise ValueError("public key payload length does not match encoded key lengths")

    modulus = int.from_bytes(payload[2:exponent_offset], "big")
    exponent = int.from_bytes(payload[exponent_start:exponent_end], "big")
    if modulus.bit_length() > RSA_KEY_BITS:
        raise ValueError("public key modulus is larger than RSA512")
    return RSA.construct((modulus, exponent))


def verify_signature(challenge: bytes, signature: bytes, public_key: RSA.RsaKey) -> bool:
    if len(challenge) != CHALLENGE_LEN:
        raise ValueError(f"challenge must be exactly {CHALLENGE_LEN} bytes")

    digest = SHA1.new(challenge)
    try:
        pkcs1_15.new(public_key).verify(digest, signature)
        return True
    except (ValueError, TypeError):
        return False


def _ensure_success(data: list[int], sw1: int, sw2: int) -> None:
    if (sw1, sw2) != SW_OK:
        body = bytes(data).hex()
        raise RuntimeError(f"APDU failed: SW={sw1:02X}{sw2:02X}, data={body}")
