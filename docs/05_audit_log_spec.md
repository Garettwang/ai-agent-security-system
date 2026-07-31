# AI Agent 高危操作安全认证系统 - 审计日志字段说明

## 1. 文档目标

本文定义高危操作认证链路中的审计字段、记录时机、样例日志和字段用途，确保系统在放行或阻断操作后具备可追溯证据。

## 2. 审计记录时机

| 触发时机 | 是否记录 | 说明 |
|---|---|---|
| LOW 操作默认放行 | 是 | 记录基础命令与时间 |
| HIGH 操作认证成功 | 是 | 记录完整认证证据 |
| HIGH 操作认证失败 | 是 | 记录失败原因 |
| challenge 过期或重放 | 是 | 记录异常类型 |
| Java Card 通信失败 | 是 | 记录通信失败状态 |

## 3. 字段定义

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---|---|
| request_id | string | 是 | 单次工具调用唯一标识 |
| session_id | string | 是 | Agent 会话标识 |
| command | string | 是 | 原始工具调用命令 |
| tool_name | string | 是 | 被调用工具名称 |
| risk_level | string | 是 | LOW / MEDIUM / HIGH / CRITICAL |
| timestamp | string | 是 | 请求时间 |
| challenge | string | HIGH 以上必填 | 本次认证挑战值 |
| signature | string | HIGH 以上必填 | Java Card 返回签名 |
| decision | string | 是 | allow / block |
| failure_reason | string | 阻断时必填 | 阻断原因 |
| reuse_used | boolean | 是 | 是否使用 60 秒认证复用 |

## 4. 样例日志

```json
{
  "request_id": "req-20260120-0014",
  "session_id": "session-demo-01",
  "command": "rm ./temp/report.txt",
  "tool_name": "shell",
  "risk_level": "HIGH",
  "timestamp": "2026-01-20T10:30:00+08:00",
  "challenge": "8f3a2c1d9e",
  "signature": "3045022100...",
  "decision": "allow",
  "failure_reason": "",
  "reuse_used": false
}
```

## 5. 失败日志样例

```json
{
  "request_id": "req-20260120-0015",
  "session_id": "session-demo-01",
  "command": "rm -rf ./dataset",
  "tool_name": "shell",
  "risk_level": "CRITICAL",
  "timestamp": "2026-01-20T10:32:00+08:00",
  "challenge": "expired-8f3a2c1d9e",
  "signature": "",
  "decision": "block",
  "failure_reason": "challenge_expired",
  "reuse_used": false
}
```

## 6. 字段与简历表述对应关系

| 简历表述 | 字段支撑 |
|---|---|
| 保留 command、timestamp、challenge、signature 等授权证据 | command、timestamp、challenge、signature |
| 认证失败自动阻断 | decision、failure_reason |
| 60 秒短时认证复用 | reuse_used、timestamp、session_id |
| 高危操作审计 | risk_level、tool_name、command |

## 7. 可维护性说明

- 字段命名保持稳定，便于后续导出为 JSONL、CSV 或数据库记录。
- `failure_reason` 使用枚举值，便于后续统计失败类型。
- `request_id` 和 `session_id` 可用于串联单次调用和完整会话。
