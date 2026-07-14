from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent_security.card_client import INS_SIGN, JavaCardSecurityClient
from agent_security.middleware import classify_risk, SecurityMiddleware
from agent_security.mock_card import MockCardConnection
from agent_security.workflow import build_agent_graph


DEFAULT_APPLET_AID = "D07002CA441001"
RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
PURPLE = "\033[95m"
CYAN = "\033[96m"
BLUE = "\033[94m"
DIM = "\033[2m"


def color(text: str, ansi: str) -> str:
    return f"{ansi}{text}{RESET}"


def render_mode(client: JavaCardSecurityClient) -> str:
    if isinstance(client.connection, MockCardConnection):
        return f"💻 运行模式: {color('纯软件内存模拟', YELLOW)}"
    return f"🔌 运行模式: {color('物理智能卡直连', GREEN)}"


def render_risk(risk_level: str | None) -> str:
    level = (risk_level or "LOW").upper()
    risk_mapping = {
        "LOW": f"🟢 风险等级: {color('LOW', GREEN)} (低风险，免密放行)",
        "MEDIUM": f"🟡 风险等级: {color('MEDIUM', YELLOW)} (中风险，策略放行)",
        "HIGH": f"🔴 风险等级: {color('HIGH', RED)} (高风险，触发硬件拦截)",
        "CRITICAL": f"🟣 风险等级: {color('CRITICAL', PURPLE)} (极高风险，触发硬件拦截)",
    }
    return risk_mapping.get(level, f"⚪ 风险等级: {level}")


def render_auth(auth_signal: str | None) -> str:
    if auth_signal == "pass":
        return f"✅ 网关认证: {color('允许通行', GREEN)} (Pass)"
    if auth_signal == "fail":
        return f"❌ 网关认证: {color('拒绝访问', RED)} (Fail)"
    return f"⚪ 网关认证: {auth_signal or '未知'}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Java Card 硬件背书的 AI Agent 安全网关演示")
    parser.add_argument("--real-card", action="store_true", help="使用物理 PC/SC Java Card")
    parser.add_argument(
        "--aid",
        default=DEFAULT_APPLET_AID,
        help=f"覆盖 SELECT 使用的 Applet 实例 AID，默认 {DEFAULT_APPLET_AID}",
    )
    parser.add_argument("--interactive", action="store_true", help="启动交互式 Agent 指令循环")
    parser.add_argument("--fail-auth", action="store_true", help="使用会返回无效签名的模拟卡")
    parser.add_argument("--command", default="delete ./demo-target", help="需要 Agent 执行的指令")
    parser.add_argument("--risk", help="覆盖风险等级：LOW、MEDIUM、HIGH 或 CRITICAL")
    args = parser.parse_args()

    if args.real_card:
        client = JavaCardSecurityClient.connect_card(aid_hex=args.aid)
    elif args.fail_auth:
        client = JavaCardSecurityClient(FailingMockCardConnection())
    else:
        client = JavaCardSecurityClient(MockCardConnection())
    client.generate_key()
    client.get_public_key()

    middleware = SecurityMiddleware(client, audit_path=Path("logs/audit.jsonl"))
    graph = build_agent_graph(middleware)

    if args.interactive:
        print(color("╔════════════════════════════════════════════════════╗", CYAN))
        print(color("║      🛡️  Java Card AI Agent 安全网关控制台      ║", CYAN))
        print(color("╚════════════════════════════════════════════════════╝", CYAN))
        print(render_mode(client))
        print(f"🪪 当前 Applet AID: {color(args.aid, CYAN)}")
        print("🤖 AI 助理已就绪 | 输入指令开始，或输入 'exit' 退出程序")
        while True:
            command = input(f"\n{color('💬 用户指令 > ', BLUE)}").strip()
            if command.lower() == "exit":
                print(color("👋 安全会话已结束，期待下次调用。", DIM))
                break
            run_command(graph, middleware, client, command, args.risk)
        return

    run_command(graph, middleware, client, args.command, args.risk)


def run_command(graph, middleware: SecurityMiddleware, client: JavaCardSecurityClient, command: str, risk: str | None) -> None:
    risk_level = (risk or classify_risk(command)).upper()
    result = graph.invoke({"command": command, "risk_level": risk_level})

    print(render_mode(client))
    print(f"📜 解析指令: {color(command, CYAN)}")
    print(render_risk(str(result.get("risk_level", risk_level))))
    print(render_auth(str(result.get("auth_signal", ""))))
    if result.get("auth_signal") == "pass" and risk_level in {"HIGH", "CRITICAL"}:
        if middleware.last_auth_reused:
            print(f"⏳ 认证来源: {color('60秒免密短时令牌复用', YELLOW)} (Cached Token)")
        else:
            print(f"🛡️ 认证来源: {color('全新硬件物理刷卡', GREEN)} (Fresh Challenge)")
        if client.last_challenge is not None:
            print(f"🎲 随机挑战码 (Challenge): {color(client.last_challenge.hex().upper(), BLUE)}")
        if client.last_signature is not None:
            print(f"✍️ 硬件签名值 (Signature): {color(client.last_signature.hex().upper(), PURPLE)}")
            print(f"🔓 {color('硬件签名密码学校验通过！', GREEN)}")
        if middleware.last_audit_entry is not None:
            print(f"📝 审计日志已写入: {color(str(middleware.audit_path), CYAN)}")
    print(f"📦 执行结果: {result.get('result')}")
    print("-" * 50)


class FailingMockCardConnection(MockCardConnection):
    def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
        if len(apdu) >= 2 and apdu[1] == INS_SIGN:
            return [0] * 64, 0x90, 0x00
        return super().transmit(apdu)


if __name__ == "__main__":
    main()
