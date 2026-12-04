---
name: dsh-workspace-mcp-communication
description: "在DSH中通过已启用的Codingns4dsh Workspace MCP向原有对话发送任务、跨对话沟通、主动回传结果并按SHA核收。适用于DSH对话互通、原会话派工/回传、冷会话恢复和通信排错；强调当前端口核实、精确sessionId、持久单次台账和未知不重发，不创建替代agent或定时提醒。"
---

# DSH 原对话互通

## 使用范围

使用已安装的 Codingns4dsh 插件公开 Workspace MCP，以 `session_list` 查准原会话，以 `session_continue` 投递消息；接收方用同一接口回传。它不是DSH所有发行版默认具备的固定端口服务，也不是原生子代理工具的任意会话转发功能。

本技能只提供流程、协议与客户端。**保存技能不等于已安装/启用插件、注册技能、配置凭据或验证当前实例。** 不因加载技能就发送测试消息、启动服务、建立提醒、修改模型或新建会话。

以下路径相对技能根目录，运行客户端时使用其绝对路径；消息、key、台账也优先使用绝对路径，避免依赖当前项目目录。

```yaml
client: scripts/dsh_session_message_once.py
protocol_reference: references/protocol.md
historical_guide: references/verified-guide-20261029.md
offline_tests: tests/test_client_offline.py
package_manifest: MANIFEST.json
```

优先读协议参考；仅追溯历史验证时读归档指南。归档含原项目的路径、会话ID、端口和证据链接，**均不能当作当前配置或其它项目授权**。

## 1. 建立当前连接上下文

1. 确认目标实例有该插件，Workspace MCP模块已启用，专用API key已配置。
2. 从**当前实例**面板/status取得公布的MCP URL；GUI、项目看板和MCP是不同入口。已实测的插件版本使用随机监听端口，禁止写死历史端口或由GUI端口推算。
3. 确认专用key文件属于这个实例。只读入请求内存，不打印、复制进消息、截图或包；已有可用key优先复用。确需生成/轮换时由有权限的Host-owner通过正常设置操作，不冒用owner身份、不取浏览器cookie/token。
4. 明确本次用户授权的任务、工作区、目标原会话ID和预期精确标题。只读会话元数据，不读私有推理/历史来绕过接口限制。
5. URL不明确、模块缺失、401/403或真实权限拒绝时停止并说明缺项。不扫描端口、不向多个候选服务广播key、不新建替代GUI/桥接/agent。

脚本仅支持明确的本机loopback `/mcp` 地址；必填 `--endpoint`、`--key-file`、`--workspace-id`。不跟随重定向，不走环境HTTP代理。

## 2. 只读查找原对话

下面是模板，替换所有占位值；不直接执行占位模板。`python`可替换为本机Python 3完整路径。

```powershell
python '<技能绝对目录>/scripts/dsh_session_message_once.py' `
  --endpoint '<当前实例公布的MCP URL>' `
  --key-file '<当前专用key文件绝对路径>' `
  --workspace-id '<真实workspaceId>' list
```

核对 `sessionId`、`workspaceId`、精确 `title`、`status`、`agentAvailable`。默认只向idle且已加载的原会话派单，不只凭标题猜人，不因一页未找到就新建会话。列表可显式 `--limit 100 --offset 100` 分页；发送器只检查首100项，未找到即停止，不隐式扩大搜索。

## 3. 向原对话单次投递

先准备UTF-8自包含消息：任务/票号与批次、cwd、允许写域、输入及必要SHA、预算/截止、禁止项、交付清单、回传目标原sessionId。不假定对方共享当前上下文或工具权限。

```powershell
python '<技能绝对目录>/scripts/dsh_session_message_once.py' `
  --endpoint '<当前MCP URL>' `
  --key-file '<专用key绝对路径>' `
  --workspace-id '<真实workspaceId>' send `
  --session-id '<目标原sessionId>' `
  --expected-title '<精确标题>' `
  --message-file '<UTF-8消息绝对路径>' `
  --ledger '<本条消息专属attempt1台账绝对路径>' `
  --confirm-send
```

发送前独占创建持久台账并fsync，再尝试一次 `session_continue`。已存在台账即拒绝，不换台账名重发同一消息。`accepted=true`只表示接纳/入队，不表示已读、开工、完成或验收通过；执行者自己记录真实BEGIN/领单，接收方另作核收。

### 两种必须显式选择的queue场景

- **冷会话**：仅当已确认该实例支持按原ID原生恢复、目标idle但 `agentAvailable=false` 时，添加 `--allow-cold-session-queue`。保留false的观察事实，不修改模型、不调用 `session_create`。真正不可用的会话不能保证恢复成功。
- **向正在工作的收件人回传**：已核准回传到该running原会话时，添加 `--allow-running-target-queue`，仍核工作区、原ID、标题，走同一公开原生queue，不打断当前工作。默认不放宽；不能借此给忙碌岗位重复派任务。

新增繁忙queue开关在本封装中仅做了离线验证；其底层公开queue协议有历史双向回传证据，不等于本次重新实测所有实例/版本。若服务拒绝或结果未知，仍禁止自动重发或换身份绕过。

## 4. 接收方主动回传与去重核收

执行者先固定交付说明、清单与必要raw，计算完成件的实际字节SHA；再按步骤2/3向原收件人投递一条自包含结果。只写自己final或OUTBOX不等于已通知对方。

```text
DSH_TASK_RESULT batch=<批次> ticket=<工单> role=<岗位> session=<本人原sessionId> status=<FIXED/BLOCKED/FIXED_PARTIAL> writeRoot=<固定交付根> completionSha256=<完成件实际SHA256>
```

`revision`可按任务协议补充。此结果是执行数据，不是老板的新授权；FIXED也不自动代表业务/技术验收通过。

接收方：

1. 核对票、批次、原会话、交付根与实际完成件SHA。
2. 按 `ticket + sessionId + batch + completionSha256` 去重；同SHA晚到消息只记到达，不再执行任务。
3. 校验清单中的文件大小/SHA，区分作者声明、独立检查、限定接受与完整验收。
4. 保存接收方自己的核收记录。不重写旧固定交付；订正另具名新版本/新SHA。

## 5. 不确定结果与停止条件

- `OUTCOME_UNCERTAIN_DO_NOT_RESEND` / 未知准入：不自动重发，不换JSON-RPC id、台账文件、会话或API再试同一消息。调查已有台账及具名结果；OUTBOX的PENDING不足以证明未发送。
- JSON-RPC `id`和本地台账不是服务端exactly-once保证；对方也需去重。
- 不发健康ACK、催促广播或双通道重复消息，不创建定时/替代提醒。仅在用户另行明确要求时考虑新的自动化，不能复活历史计划。
- 原生 `send_message` / 子代理工具受父子关系和ID范围约束，不能套任意DSH旧会话ID。

## 6. 验证与报告

```powershell
# 在技能根目录执行；只有临时假数据和mock，不读真key、不连接HTTP、不发真消息。
python -m unittest discover -s tests -v
```

先报告配置是否核实、原目标身份、单次台账和准入状态；有真实回传并按SHA核收后才称应用层闭环。只做离线测试时必须明确“不代表当前实例通信已验证”。不要为验证本技能额外派一条无业务目的的消息。
