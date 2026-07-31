# AI Agent 高危操作安全认证系统 - 需求拆解与风险模型

## 1. 文档目标

本文用于记录 AI Agent 高危操作安全认证系统的需求拆解过程，说明系统为什么需要引入硬件认证、风险分级、指令拦截和审计追踪机制。

该文档重点支撑以下项目结论：

- 梳理 Agent 工具调用中的 **10+ 类高危 / 异常场景**
- 定义 **LOW / MEDIUM / HIGH / CRITICAL 四级权限模型**
- 为 **Challenge-Response 认证 SOP**、链路测试矩阵和审计日志设计提供依据

## 2. 项目背景

AI Agent 在调用本地工具、Shell、文件系统、数据库或外部 API 时，可能具备较强的自动执行能力。若缺少安全边界，Agent 可能在用户无感知的情况下执行删除、修改、外发、提权等高风险操作。

本项目面向“Agent 执行链路中的高危工具调用”设计一套软硬件结合的认证与管控机制：由软件层识别风险，由硬件私钥完成认证，由安全 Gate 决定是否放行，并通过审计日志保留操作证据。

## 3. 目标用户与使用场景

| 角色 | 核心诉求 | 典型场景 |
|---|---|---|
| 普通用户 | 避免 Agent 误删、误改或越权执行 | 使用 Agent 自动整理文件、执行脚本、修改配置 |
| 开发者 | 在不明显降低效率的前提下控制高危操作 | 调试工具链、运行 Shell、访问数据库 |
| 系统维护者 | 需要可追溯的操作证据 | 追查异常指令、复盘风险操作、验证签名 |

## 4. 高危 / 异常场景拆解

| 编号 | 场景 | 风险等级 | 风险描述 | 认证策略 | 审计字段 |
|---|---|---:|---|---|---|
| S01 | 读取普通配置或状态信息 | LOW | 风险较低，主要涉及信息查看 | 默认放行，记录基础日志 | command, timestamp |
| S02 | 读取敏感目录文件 | MEDIUM | 可能暴露本地隐私或密钥线索 | 触发风险提示，必要时认证 | command, path, timestamp |
| S03 | 修改普通文件内容 | MEDIUM | 可能造成配置错误或数据污染 | 根据路径与命令类型判断是否认证 | command, path, timestamp |
| S04 | 删除文件或目录 | HIGH | 可能造成数据丢失 | 必须硬件认证后放行 | command, path, challenge, signature |
| S05 | 执行 Shell 命令 | HIGH | 可能触发系统级副作用 | 必须硬件认证后放行 | command, timestamp, challenge, signature |
| S06 | 修改数据库记录 | HIGH | 可能造成业务数据异常 | 必须硬件认证后放行 | command, db_target, challenge, signature |
| S07 | 批量写入或批量删除 | CRITICAL | 影响范围大，错误成本高 | 逐次认证，禁止复用低风险授权 | command, scope, challenge, signature |
| S08 | 网络外发敏感数据 | CRITICAL | 可能造成数据泄露 | 必须认证并记录目标地址 | command, target, challenge, signature |
| S09 | 权限提升或系统配置修改 | CRITICAL | 可能破坏系统安全边界 | 必须认证，失败自动阻断 | command, privilege, challenge, signature |
| S10 | 认证失败后重复尝试 | HIGH | 可能存在绕过或暴力尝试 | 阻断并记录失败次数 | command, failure_reason, timestamp |
| S11 | challenge 过期或重放 | HIGH | 可能产生重放攻击风险 | 拒绝放行，要求重新认证 | challenge, timestamp, failure_reason |
| S12 | 签名异常或验签失败 | CRITICAL | 可能存在伪造授权风险 | 自动阻断并记录异常 | challenge, signature, failure_reason |

## 5. 四级权限模型

| 等级 | 风险定位 | 操作示例 | 放行策略 | 日志要求 |
|---|---|---|---|---|
| LOW | 只读或低副作用操作 | 查看状态、读取非敏感信息 | 默认放行 | 基础日志 |
| MEDIUM | 有局部副作用或敏感读取 | 修改普通配置、读取敏感路径 | 视命令和路径触发提示或认证 | 记录命令、对象和时间 |
| HIGH | 可能造成明显数据或系统影响 | 删除文件、Shell 执行、数据库修改 | 必须硬件认证 | 记录 challenge 和 signature |
| CRITICAL | 影响范围大或具备安全绕过风险 | 批量删除、外发敏感数据、权限提升、签名异常 | 必须逐次认证，异常自动阻断 | 记录失败原因与完整审计字段 |

## 6. 需求优先级

| 优先级 | 需求 | 说明 |
|---|---|---|
| P0 | 高危操作拦截 | HIGH / CRITICAL 操作必须进入认证 Gate |
| P0 | Challenge-Response 认证 | 通过硬件私钥完成授权确认 |
| P0 | 认证失败自动阻断 | 验签失败、challenge 过期、认证失败均不能放行 |
| P1 | 60 秒短时认证复用 | 降低同一安全上下文下的重复认证成本 |
| P1 | 审计日志留存 | 保留 command、timestamp、challenge、signature 等证据 |
| P2 | 风险分级可配置 | 后续可扩展更多命令和工具类型 |

## 7. 边界与假设

- 本项目验证范围聚焦于 Agent 工具调用链路，不覆盖完整企业级权限系统。
- “认证失败自动阻断”指在项目测试用例范围内阻断高危操作，不等同于声明系统具备绝对安全性。
- 60 秒短时认证复用仅适用于同一会话、同类风险操作和有效 challenge 上下文，不用于 CRITICAL 异常场景。

## 8. 对应图示

- 风险分级与认证流转图：`docs/figures/risk_flow.svg`
- 系统架构图：`docs/figures/system_architecture.svg`
