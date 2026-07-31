# AI Agent 高危操作安全认证系统 - Challenge-Response 认证 SOP

## 1. 文档目标

本文定义高危操作进入安全 Gate 后的标准认证流程，说明 challenge 生成、硬件签名、验签、放行、阻断、短时认证复用和审计记录的处理规则。

## 2. 适用范围

| 范围 | 说明 |
|---|---|
| 适用操作 | HIGH / CRITICAL 风险等级操作，如文件删除、Shell 执行、数据库修改、批量写入、权限提升 |
| 不适用操作 | LOW 风险只读操作；无需硬件认证但仍可记录基础日志 |
| 复用边界 | 60 秒短时认证复用仅适用于同一会话、同类风险、同一用户意图上下文 |
| 阻断原则 | 验签失败、challenge 过期、通信失败、签名异常时默认阻断 |

## 3. 标准认证流程

| 步骤 | 处理方 | 动作 | 输出 |
|---|---|---|---|
| 1 | Agent | 生成工具调用请求 | command、参数、上下文 |
| 2 | Risk Router | 根据命令和参数判断风险等级 | LOW / MEDIUM / HIGH / CRITICAL |
| 3 | Auth Gate | 判断是否需要硬件认证 | auth_required |
| 4 | Auth Gate | 生成 challenge 与待签名 payload | challenge、payload |
| 5 | Java Card | 使用硬件私钥对 payload 签名 | signature |
| 6 | Auth Gate | 验证 signature、timestamp、challenge | allow / block |
| 7 | Tool Executor | 对允许操作执行工具调用 | execution result |
| 8 | Audit Log | 写入审计日志 | audit record |

## 4. 放行与阻断规则

| 条件 | 处理结果 | 说明 |
|---|---|---|
| LOW 风险操作 | 默认放行 | 记录基础日志 |
| MEDIUM 风险操作 | 根据规则提示或认证 | 敏感路径可升级认证 |
| HIGH 风险操作 + 验签成功 | 放行 | 写入完整审计字段 |
| HIGH 风险操作 + 验签失败 | 阻断 | 记录失败原因 |
| CRITICAL 风险操作 | 逐次认证 | 不使用普通复用策略 |
| challenge 过期 | 阻断 | 防止重放 |
| PC/SC 通信失败 | 阻断 | 失败默认安全 |

## 5. 60 秒短时认证复用机制

### 5.1 设计目的

在连续执行同类高危操作时，用户频繁插卡或重复确认会造成明显体验 Blocker。为降低重复认证成本，系统引入 60 秒短时认证复用机制。

### 5.2 复用条件

同时满足以下条件时可复用：

| 条件 | 要求 |
|---|---|
| 时间窗口 | 距上次认证成功不超过 60 秒 |
| 会话一致 | 与上次认证处于同一 Agent 会话 |
| 风险等级一致 | 不跨越 HIGH / CRITICAL 边界 |
| 操作类型一致 | 例如同类文件操作或同类数据库操作 |
| 审计字段完整 | command、timestamp、challenge、signature 均可追溯 |

### 5.3 不可复用场景

- CRITICAL 风险操作
- 签名异常、challenge 过期、验签失败
- 操作对象范围明显扩大，如从单文件删除变为批量删除
- 用户意图上下文发生变化

## 6. 审计记录要求

| 字段 | 说明 | 示例 |
|---|---|---|
| command | Agent 计划执行的原始命令 | `rm ./temp.txt` |
| risk_level | 风险等级 | HIGH |
| timestamp | 认证请求时间 | `2026-01-20T10:30:00` |
| challenge | 本次认证挑战值 | `a8f3...` |
| signature | Java Card 返回签名 | `3045...` |
| decision | 放行或阻断 | allow / block |
| failure_reason | 阻断原因 | signature_invalid |

## 7. SOP 可行性检查

| 检查项 | 结论 |
|---|---|
| 是否能支撑高危操作认证 | 能，高风险操作统一进入 Auth Gate |
| 是否能解释 60 秒复用 | 能，复用边界明确，不覆盖 CRITICAL |
| 是否能支撑审计追溯 | 能，关键字段已定义 |
| 是否存在过度承诺 | 无绝对安全表述，仅说明测试范围和默认阻断策略 |

## 8. 对应图示

- 认证时序图：`docs/figures/auth_sequence.svg`
