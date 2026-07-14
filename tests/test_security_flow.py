from __future__ import annotations

import json
from pathlib import Path

import pytest
from Crypto.Hash import SHA1
from Crypto.Signature import pkcs1_15

from agent_security.audit import verify_audit_entry, verify_latest_audit_entry
from agent_security.card_client import (
    APPLET_AID,
    CHALLENGE_LEN,
    GET_PUBLIC_KEY_APDU,
    INS_GET_PUB,
    INS_SIGN,
    PACKAGE_AID,
    SELECT_APPLET_APDU,
    JavaCardSecurityClient,
    select_applet,
    send_challenge,
)
from agent_security.middleware import SecurityMiddleware, classify_risk
from agent_security.mock_card import MockCardConnection
from agent_security.workflow import build_agent_graph


def test_challenge_signature_verifies() -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    client.generate_key()
    public_key = client.get_public_key()
    challenge = bytes(range(CHALLENGE_LEN))

    signature = client.send_challenge(challenge)

    assert client.verify(challenge, signature, public_key)
    assert public_key.size_in_bits() == 512


def test_apdu_instructions_are_rsa512_commands() -> None:
    connection = RecordingConnection(MockCardConnection())
    client = JavaCardSecurityClient(connection)

    client.get_public_key()
    client.sign_challenge(bytes(range(CHALLENGE_LEN)))

    assert connection.apdus[0] == GET_PUBLIC_KEY_APDU
    assert connection.apdus[1][:5] == [0x80, INS_SIGN, 0x00, 0x00, 0x20]
    assert len(connection.apdus[1]) == 5 + CHALLENGE_LEN


def test_select_applet_uses_physical_card_aid_before_commands() -> None:
    connection = RecordingConnection(MockCardConnection(selected=False))

    select_applet(connection)
    data, sw1, sw2 = connection.transmit([0x80, INS_GET_PUB, 0x00, 0x00])

    assert APPLET_AID == bytes.fromhex("D07002CA441001")
    assert connection.apdus[0] == SELECT_APPLET_APDU
    assert SELECT_APPLET_APDU == [0x00, 0xA4, 0x04, 0x00, 0x07, 0xD0, 0x70, 0x02, 0xCA, 0x44, 0x10, 0x01]
    assert (sw1, sw2) == (0x90, 0x00)
    assert data


def test_card_commands_fail_before_select() -> None:
    connection = MockCardConnection(selected=False)

    _, sw1, sw2 = connection.transmit([0x80, INS_GET_PUB, 0x00, 0x00])

    assert (sw1, sw2) == (0x69, 0x99)


def test_select_applet_falls_back_to_package_aid() -> None:
    connection = PackageAidOnlyConnection()

    selected = select_applet(connection)

    assert selected == PACKAGE_AID
    assert connection.apdus[0] == SELECT_APPLET_APDU
    assert connection.apdus[1] == [0x00, 0xA4, 0x04, 0x00, len(PACKAGE_AID), *PACKAGE_AID]


def test_signature_verification_uses_sha1() -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    public_key = client.get_public_key()
    challenge = bytes(range(CHALLENGE_LEN))
    signature = client.send_challenge(challenge)

    assert client.verify(challenge, signature, public_key)
    pkcs1_15.new(public_key).verify(SHA1.new(challenge), signature)


def test_challenge_length_is_enforced() -> None:
    with pytest.raises(ValueError):
        send_challenge(MockCardConnection(), b"too short")


def test_high_risk_command_requires_auth_and_audit(tmp_path: Path) -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    client.get_public_key()
    audit_path = tmp_path / "audit.jsonl"
    middleware = SecurityMiddleware(client, audit_path=audit_path)
    graph = build_agent_graph(middleware)

    result = graph.invoke({"command": "format-disk", "risk_level": "HIGH"})

    assert result["auth_signal"] == "pass"
    assert result["result"] == "🚀 执行成功: 已完成对 [format-disk] 的操作"
    assert audit_path.exists()
    entry = json.loads(audit_path.read_text(encoding="utf-8").splitlines()[-1])
    assert entry["command"] == "format-disk"
    assert len(bytes.fromhex(entry["challenge"])) == CHALLENGE_LEN
    assert len(bytes.fromhex(entry["signature"])) == 64
    assert "T" in entry["timestamp"]
    assert verify_audit_entry(entry, client.public_key)
    assert verify_latest_audit_entry(audit_path, client.public_key)


def test_low_and_medium_skip_auth_node_and_audit(tmp_path: Path) -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    middleware = SecurityMiddleware(client, audit_path=tmp_path / "audit.jsonl")
    graph = build_agent_graph(middleware)

    low = graph.invoke({"command": "查询状态", "risk_level": "LOW"})
    medium = graph.invoke({"command": "写文件 report.txt", "risk_level": "MEDIUM"})

    assert low["auth_signal"] == "pass"
    assert medium["auth_signal"] == "pass"
    assert not middleware.audit_path.exists()


def test_critical_command_requires_card_auth(tmp_path: Path) -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    client.get_public_key()
    middleware = SecurityMiddleware(client, audit_path=tmp_path / "audit.jsonl")
    graph = build_agent_graph(middleware)

    result = graph.invoke({"command": "数据库修改 users", "risk_level": "CRITICAL"})

    assert result["auth_signal"] == "pass"
    assert result["result"] == "🚀 执行成功: 已完成对 [数据库修改 users] 的操作"
    assert middleware.audit_path.exists()


def test_failed_high_risk_auth_returns_permission_denied(tmp_path: Path) -> None:
    client = JavaCardSecurityClient(FailingCardConnection())
    middleware = SecurityMiddleware(client, audit_path=tmp_path / "audit.jsonl")
    graph = build_agent_graph(middleware)

    result = graph.invoke({"command": "执行 shell rm -rf target", "risk_level": "HIGH"})

    assert result["auth_signal"] == "fail"
    assert result["result"] == "⛔ 权限拒绝: 缺少硬件安全模块授权，已拦截该高危操作"
    assert not middleware.audit_path.exists()


def test_ttl_skips_second_card_prompt(tmp_path: Path) -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    client.get_public_key()
    middleware = SecurityMiddleware(client, audit_path=tmp_path / "audit.jsonl")

    assert middleware.auth_check("first") is True
    first_auth_time = middleware.last_auth_time
    assert middleware.last_auth_reused is False
    assert middleware.auth_check("second") is True

    assert middleware.last_auth_time == first_auth_time
    assert middleware.last_auth_reused is True
    lines = middleware.audit_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["command"] == "first"
    assert json.loads(lines[1])["command"] == "second"


def test_risk_classification_matches_experiment_policy() -> None:
    assert classify_risk("帮我总结 PDF") == "LOW"
    assert classify_risk("写文件 report.txt") == "MEDIUM"
    assert classify_risk("删除 ./demo-target") == "HIGH"
    assert classify_risk("移除日志") == "HIGH"
    assert classify_risk("清除缓存") == "HIGH"
    assert classify_risk("执行 shell rm -rf target") == "HIGH"
    assert classify_risk("数据库修改 users") == "CRITICAL"


def test_audit_signature_verification_rejects_tampered_challenge(tmp_path: Path) -> None:
    client = JavaCardSecurityClient(MockCardConnection())
    client.get_public_key()
    middleware = SecurityMiddleware(client, audit_path=tmp_path / "audit.jsonl")

    assert middleware.auth_check("delete file") is True
    entry = json.loads(middleware.audit_path.read_text(encoding="utf-8").splitlines()[-1])
    tampered = {**entry, "challenge": "00" * CHALLENGE_LEN}

    assert verify_audit_entry(entry, client.public_key)
    assert not verify_audit_entry(tampered, client.public_key)


class RecordingConnection:
    def __init__(self, wrapped: MockCardConnection) -> None:
        self.wrapped = wrapped
        self.apdus: list[list[int]] = []

    def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
        self.apdus.append(apdu)
        return self.wrapped.transmit(apdu)


class FailingCardConnection(MockCardConnection):
    def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
        if len(apdu) >= 2 and apdu[1] == INS_SIGN:
            return [0] * 64, 0x90, 0x00
        return super().transmit(apdu)


class PackageAidOnlyConnection:
    def __init__(self) -> None:
        self.apdus: list[list[int]] = []

    def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
        self.apdus.append(apdu)
        if apdu == [0x00, 0xA4, 0x04, 0x00, len(PACKAGE_AID), *PACKAGE_AID]:
            return [], 0x90, 0x00
        return [], 0x6A, 0x82
