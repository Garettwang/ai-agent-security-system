# AI Agent 高危操作安全认证系统 - 文档索引

本目录用于沉淀项目管理、风险控制、测试验证和安全审计相关文档，帮助读者从 PMO / 研发项目管理视角理解项目从 0 到 1 的推进过程。

## 文档清单

| 文档 | 说明 | 支撑能力 |
|---|---|---|
| `01_requirement_breakdown.md` | 需求拆解、高危场景、四级权限模型 | 需求拆解、风险识别 |
| `02_milestone_plan.md` | 三个核心 Milestone、阶段任务、Blocker 处理 | 项目拆解、进度推进 |
| `03_auth_sop.md` | Challenge-Response 认证 SOP、60 秒复用边界 | 流程设计、体验优化 |
| `04_test_matrix.md` | 14 项核心链路测试与测试口径 | 质量把控、测试验证 |
| `05_audit_log_spec.md` | 审计字段、样例日志、失败记录 | 知识沉淀、可追溯性 |

## 图示清单

| 图示 | 说明 |
|---|---|
| `figures/system_architecture.svg` | 系统架构图 |
| `figures/risk_flow.svg` | 风险分级与认证流转图 |
| `figures/milestone_plan.svg` | Milestone 推进图 |
| `figures/auth_sequence.svg` | Challenge-Response 认证时序图 |
| `figures/test_coverage_matrix.svg` | 14 项测试覆盖矩阵图 |

## 简历量化点对应

| 简历量化点 | 对应文档 |
|---|---|
| 10+ 类高危 / 异常场景 | `01_requirement_breakdown.md` |
| LOW 至 CRITICAL 四级权限模型 | `01_requirement_breakdown.md` |
| 3 个核心 Milestone | `02_milestone_plan.md` |
| 60 秒短时认证复用 | `03_auth_sop.md` |
| 14 项核心链路测试 | `04_test_matrix.md` |
| command、timestamp、challenge、signature 审计字段 | `05_audit_log_spec.md` |

## 口径说明

本文档集用于说明课程 / 个人项目范围内的设计、实现和验证过程。文档中的测试结论均指项目测试用例范围内的结果，不等同于生产级安全认证或完整企业安全审计。
