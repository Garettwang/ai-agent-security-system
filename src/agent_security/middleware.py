from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .audit import assert_audit_persisted, audit_log
from .card_client import JavaCardSecurityClient


RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]

POLICY_MAPPING: dict[str, tuple[str, ...]] = {
    "LOW": ("query", "summarize", "read", "查询", "总结", "读取"),
    "MEDIUM": ("write_file", "write", "create", "写文件", "写入", "创建"),
    "HIGH": ("delete", "remove", "shell", "rm ", "删除", "执行 shell", "移除", "清除"),
    "CRITICAL": ("network_upload", "database_modify", "upload", "database", "网络上传", "数据库修改"),
}

AUTH_REQUIRED_LEVELS = {"HIGH", "CRITICAL"}


@dataclass
class SecurityMiddleware:
    card_client: JavaCardSecurityClient
    audit_path: Path = Path("logs/audit.jsonl")
    ttl_seconds: int = 60
    last_auth_time: float = 0.0
    last_audit_entry: dict[str, Any] | None = None
    last_auth_reused: bool = False

    def auth_check(self, command: str) -> bool:
        if not self.authenticate():
            return False
        challenge = self.card_client.last_challenge
        signature = self.card_client.last_signature
        if challenge is None or signature is None:
            return False

        self.last_audit_entry = audit_log(self.audit_path, command, challenge, signature)
        assert_audit_persisted(self.audit_path, self.last_audit_entry)
        return True

    def authenticate(self) -> bool:
        now = time.time()
        if now - self.last_auth_time <= self.ttl_seconds:
            self.last_auth_reused = True
            return True
        if not self.card_client.authenticate():
            self.last_auth_reused = False
            return False
        self.last_auth_time = now
        self.last_auth_reused = False
        return True

    def tool_permission(self, command: str, risk_level: str | None = None) -> bool:
        level = (risk_level or classify_risk(command)).upper()
        if level in AUTH_REQUIRED_LEVELS:
            return self.auth_check(command)
        return True


def auth_node(state: dict[str, Any], middleware: SecurityMiddleware) -> dict[str, Any]:
    risk_level = str(state.get("risk_level", "LOW")).upper()
    if risk_level not in AUTH_REQUIRED_LEVELS:
        return {**state, "auth_signal": "pass"}

    command = str(state.get("command", ""))
    if middleware.auth_check(command):
        return {**state, "auth_signal": "pass"}
    return {**state, "auth_signal": "fail", "permission_error": "Permission Denied"}


def classify_risk(command: str) -> str:
    normalized = command.lower()
    for risk_level in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        for marker in POLICY_MAPPING[risk_level]:
            if marker.lower() in normalized:
                return risk_level
    return "LOW"


def policy_node(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("risk_level"):
        risk_level = str(state["risk_level"]).upper()
    else:
        risk_level = classify_risk(str(state.get("command", "")))
    if risk_level in AUTH_REQUIRED_LEVELS:
        return {**state, "risk_level": risk_level}
    return {**state, "risk_level": risk_level, "auth_signal": "pass"}


def route_after_policy(state: dict[str, Any]) -> str:
    risk_level = str(state.get("risk_level", "LOW")).upper()
    return "auth" if risk_level in AUTH_REQUIRED_LEVELS else "tool_execution"


def route_after_auth(state: dict[str, Any]) -> str:
    return "tool_execution" if state.get("auth_signal") == "pass" else "reject"
