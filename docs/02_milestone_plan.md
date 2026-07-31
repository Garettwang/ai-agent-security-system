# AI Agent 高危操作安全认证系统 - Milestone 计划

## 1. 文档目标

本文用于记录项目从 0 到 1 的拆解方式、阶段目标、交付物和验证方式。项目采用轻量敏捷迭代方式推进，重点围绕三个核心 Milestone 完成端到端链路交付。

## 2. 总体推进路径

项目主链路为：

```text
风险场景识别 -> 权限模型定义 -> 硬件认证接入 -> 安全 Gate 拦截 -> 审计日志记录 -> 链路测试验证
```

## 3. Milestone 拆解

| Milestone | 阶段目标 | 核心任务 | 交付物 | 验证方式 |
|---|---|---|---|---|
| M1 Java Card Applet | 提供硬件私钥签名能力 | 生成 challenge、卡片签名、验签流程定义、异常返回处理 | Java Card Applet、模拟卡逻辑、签名样例 | challenge 能被签名，错误 challenge 不能通过 |
| M2 PC/SC 通信层 | 打通软件与硬件卡通信 | 连接读卡器、发送 APDU、读取签名、处理通信失败 | PC/SC 通信模块、错误处理逻辑 | 模拟卡 / 实卡通信链路可跑通 |
| M3 LangGraph 安全 Gate | 接入 Agent 执行链路并拦截高危指令 | 风险分级、认证触发、放行 / 阻断、审计记录 | 安全 Gate、风险路由、审计日志 | 14 项核心链路测试通过 |

## 4. 阶段任务清单

### M1 Java Card Applet

| 任务 | 输入 | 输出 | 关键风险 | 处理方式 |
|---|---|---|---|---|
| 定义签名数据结构 | command、timestamp、challenge | 待签名 payload | 字段缺失导致审计不可追溯 | 固定 payload 字段 |
| 实现卡端签名 | challenge payload | signature | 签名不可验证 | 使用固定测试样例回归 |
| 处理异常状态 | 错误 challenge、空 payload | error code | 异常被误放行 | 默认失败即阻断 |

### M2 PC/SC 通信层

| 任务 | 输入 | 输出 | 关键风险 | 处理方式 |
|---|---|---|---|---|
| 建立卡片连接 | 读卡器状态 | card session | 设备不可用 | 返回明确错误原因 |
| 发送 APDU 指令 | challenge payload | raw response | 通信失败或超时 | 失败不进入放行逻辑 |
| 解析签名结果 | raw response | signature | 响应格式不一致 | 统一响应解析函数 |

### M3 LangGraph 安全 Gate

| 任务 | 输入 | 输出 | 关键风险 | 处理方式 |
|---|---|---|---|---|
| 风险分级 | Agent command | risk level | 低估高危操作风险 | HIGH / CRITICAL 默认认证 |
| 认证触发 | risk level | auth request | 重复认证影响效率 | 60 秒短时认证复用 |
| 决策执行 | signature result | allow / block | 认证失败被放行 | 失败默认阻断 |
| 审计记录 | command、signature、result | audit log | 后续不可追溯 | 写入关键审计字段 |

## 5. 轻量敏捷迭代方式

| 迭代 | 主要目标 | 产出 | 复盘重点 |
|---|---|---|---|
| Iteration 1 | 跑通硬件签名最小链路 | Applet + 签名样例 | 签名字段是否足够支持审计 |
| Iteration 2 | 打通 PC/SC 通信 | 通信模块 + 异常处理 | 通信失败是否会误放行 |
| Iteration 3 | 接入 LangGraph Gate | 风险路由 + 放行 / 阻断 | 高危操作是否都进入认证 |
| Iteration 4 | 完成测试与文档沉淀 | 测试矩阵 + 架构图 + README | 文档是否能让他人复现链路 |

## 6. 关键 Blocker 与处理

| Blocker | 影响 | 处理策略 | 结果 |
|---|---|---|---|
| 高频操作重复认证影响体验 | 用户需要频繁插卡 / 认证 | 引入 60 秒短时认证复用 | 减少同一会话下重复认证 |
| 硬件通信失败路径复杂 | 可能导致状态不一致 | 将通信失败统一视为认证失败 | 降低误放行风险 |
| 高危命令边界不清 | 风险分级不稳定 | 先用规则表覆盖典型命令 | 支撑测试范围内验证 |
| 文档和代码链路难对应 | 面试或复盘时难解释 | 按需求、Milestone、SOP、测试矩阵拆文档 | 形成可追溯证据链 |

## 7. 成果对齐

| 简历表述 | 仓库证据 |
|---|---|
| 3 个核心 Milestone | 本文第 3 节 Milestone 拆解 |
| 端到端链路交付 | 本文第 2 节总体推进路径 |
| 识别体验 Blocker | 本文第 6 节 Blocker 与处理 |
| 支撑项目复盘和后续维护 | 本文第 5、7 节与配套文档 |

## 8. 对应图示

- Milestone 推进图：`docs/figures/milestone_plan.svg`
