# Java Card AI Agent 安全认证网关

本项目将 Java Card Challenge-Response 身份认证接入 LangGraph Agent 工作流。Agent 在执行删除文件、Shell 命令、数据库修改等高风险操作前，必须通过智能卡签名验证；低风险请求可由策略引擎直接放行。

项目默认使用软件模拟卡，方便在没有实体卡和读卡器时运行测试。加入 `--real-card` 参数后，可切换到 PC/SC 物理 Java Card。

## 核心能力

- Java Card 内部生成 RSA512 密钥，私钥不导出。
- 使用 APDU 获取公钥，并对 32 字节随机 Challenge 签名。
- Python 主机端执行 RSA/SHA-1 PKCS#1 v1.5 验签。
- LangGraph 按 LOW、MEDIUM、HIGH、CRITICAL 风险等级路由请求。
- HIGH 和 CRITICAL 操作必须经过认证 Gate。
- 支持 60 秒短时认证状态复用，同时每次危险操作仍写入审计日志。
- 审计记录包含时间、命令、Challenge 和 Signature，可再次验签。

## 项目结构

```text
.
├── main.py                         命令行与交互式演示入口
├── src/agent_security/             Python 安全网关实现
├── tests/                          自动化测试
├── javacard/                       Eclipse/JCOP Applet 工程
├── scripts/                        图示生成脚本
├── docs/
│   ├── reports/                    匿名化项目说明文档
│   ├── figures/                    架构图和流程图
│   └── screenshots/                实验过程截图
├── requirements.txt
└── pyproject.toml
```

本地虚拟环境、Oracle/JCOP SDK、编译产物、运行日志和 IDE 缓存均通过 `.gitignore` 排除，不应上传到 GitHub。

## 快速开始

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

软件模拟卡交互模式：

```powershell
python main.py --interactive
```

认证失败演示：

```powershell
python main.py --fail-auth --command "delete ./demo-target"
```

物理卡交互模式：

```powershell
python main.py --real-card --interactive
```

默认 Applet AID 为 `D07002CA441001`，可通过 `--aid` 临时覆盖。

## Java Card APDU

- Package AID：`D07002CA4410`
- Applet AID：`D07002CA441001`
- CLA：`0x80`

| INS | 功能 | APDU |
| --- | --- | --- |
| `0x10` | 生成 RSA512 密钥 | `80 10 00 00 00` |
| `0xCA` | 获取公钥 | `80 CA 00 00 47` |
| `0x2A` | Challenge 签名 | `80 2A 00 00 20 <32-byte challenge>` |

## 构建 Java Card Applet

在 Eclipse/JCOP 中将 `javacard` 目录作为 Existing Project 导入。命令行构建需要本机安装 Java Card 2.2.x SDK：

```powershell
$env:JAVA_CARD_HOME = "你的 Java Card SDK 路径"
cd javacard
powershell -ExecutionPolicy Bypass -File .\build-cap.ps1
```

如果使用 JCOP 2.2.1 API，可设置：

```powershell
$env:JCOP_JC221_API_JAR = "你的 jc221.jar 路径"
```

生成的 CAP/JCA/EXP 文件位于 `javacard/build/`，属于可再生成产物，不上传仓库。

> Oracle Java Card SDK 和 JCOP API JAR 受许可约束，不包含在本仓库中，请在本机自行配置。

## 测试

```powershell
python -m pytest -q
```

当前回归测试覆盖 APDU、Applet 选择、Challenge 签名验签、风险分类、认证成功/失败、60 秒 Token、审计落盘和审计篡改检测。
