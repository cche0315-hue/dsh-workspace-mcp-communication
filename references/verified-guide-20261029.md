# 历史验证指南归档

原文中的当前实例、端口、会话和路径均是2026-10-29原项目当时的上下文，不是本技能的运行配置。绝对证据链接不随技能复制。实际使用先读技能入口与协议参考；下方原文按字节保留。

---

# DSH 对话互相沟通：已跑通方法与复用指南

> 整理日期：2026-10-29。本文总结已实测的通信方法与证据，不保证历史地址在重启后仍可用。已实际完成「01派工 → 原岗位执行 → 岗位主动回传 → 01核收」，不是只验证接口能返回。本文不包含密钥；本次整理不启动服务、不读取凭据、不发送测试消息。
>
> **当前运行上下文的 GUI 是 `http://127.0.0.1:14179`，不是 MCP 地址。当前 MCP URL 本次未重新查询；下文 `11988/13679/9130/13451` 均为历史实例参数，不能照抄为当前连接配置。**

## 一句话结论

**使用 DSH 对外公开的 Workspace MCP：先 `session_list` 找准原对话，再 `session_continue` 给该 `sessionId` 发消息。接收方用同一接口把结果发回发送方。**

```text
01制作人 ── session_continue(原岗位sessionId,完整任务) ──▶ 原06/07/09/10/12
01制作人 ◀── session_continue(01sessionId,结果消息) ────── 执行岗位
                     工单与固定交付文件承载详细证据
```

这条链不依赖原生 Team 工具、旧桥接服务、替代 agent、定时提醒，也不要求老板代转每条消息。

## 1. 前提与连接参数

本方法由我们已安装并实测的 **Codingns4dsh 插件**提供，不是所有 DSH 发行版默认都有的固定端口内建服务。先在现有 GUI 的 Workspace MCP 设置面板确认模块启用、专用 API key 已配置，并取得该实例公布的 URL。已有可用密钥优先复用；确需生成时由有权限的 Host-owner 在正常面板操作，agent 不冒用 owner 身份。

18点那次实测中，GUI为13679，MCP为11988，模块原本已启用，复用了已有密钥，没有另起通信服务。此前9130已拒绝连接。这些是**历史验证事实，不是当前服务状态**。

| 项目 | 用法／历史实测值 |
|---|---|
| Workspace MCP 地址 | 使用当前面板/status公布的 `http://127.0.0.1:<实际端口>/mcp`；历史成功地址为11988 |
| Workspace ID | `e3abb83a-11d4-48fd-91af-062bbe73cace` |
| HTTP 方法 | `POST` |
| JSON-RPC 方法 | `tools/call` |
| 工具 | `session_list`、`session_continue` |
| MCP 协议头 | `MCP-Protocol-Version: 2025-11-25` |
| 认证 | Workspace MCP 专用 API key，放在 `Authorization: Bearer …` |

本机历史实测使用的专用凭据文件位置如下；换实例/profile后需确认仍对应目标插件。**只读入请求内存；不打印、不放进消息/文档/截图/压缩包，不因整理文档就修改或轮换。**

```text
C:/Users/Administrator/.config/codingns4dsh/workspace-mcp-api-key
```

**GUI、项目看板、MCP是三个不同入口。** 当时安装的插件版本使用 `server.listen(0)` 由系统分配端口，不能永久写死。优先看当前 Workspace MCP 面板/status；GUI 的端口不能推算出 MCP 端口。

历史恢复案例：GUI根请求401后即停止该路径，没有取用户浏览器凭据或冒owner RPC；只读当时已确认GUI进程PID27996的现有监听元数据，唯一另一个loopback监听为11988，再以一次认证只读list确认原工作区/六原会话。这不是扫描端口，也不是通用的自动发现保证。PID/端口均已过时；有多个不明候选就停止，绝不向一串端口逐一发送密钥。详见[当时的恢复记录](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/MCP_CURRENT_INSTANCE_RECOVERY_AND_ORIGINAL_SESSION_ROUNDTRIP_20261029.json>)。

实例重启后原会话可能 `agentAvailable=false`。本版公开 `session_continue` 明确按原sessionId走native queue而不替换会话；已对原06冷会话实际单次接纳，并产出revision-02固定件，验证这种恢复有效。客户端默认仍要求idle且已加载；只有明确使用此原生冷恢复语义时才加 `--allow-cold-session-queue`，记录false和显式选择，不改模型、不session_create。字段false也可能代表真正不可用，不能笼统保证所有实例都能恢复；返回未知仍不重发。

## 2. 第一步：只读列出对话，核对目标

请求体：

```json
{
  "jsonrpc": "2.0",
  "id": "list-sessions-once",
  "method": "tools/call",
  "params": {
    "name": "session_list",
    "arguments": {
      "workspaceId": "e3abb83a-11d4-48fd-91af-062bbe73cace",
      "limit": 100,
      "offset": 0
    }
  }
}
```

请求头：

```text
Authorization: Bearer <从专用凭据文件读入，绝不写成真实值>
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-11-25
```

本实例实际读取的响应路径：

```text
result.structuredContent.sessions
```

发消息前同时核对：

- `sessionId` 是原对话的精确 ID，不只凭标题找人。
- `workspaceId` 与目标工作区一致。
- `title` 与预期岗位/对话标题一致。
- 默认派工要求 `status == "idle"`、`agentAvailable == true`；§1所述已验证原生冷恢复场景，才允许显式 `--allow-cold-session-queue` 处理idle原会话的false，记录事实而不是改写它。原ID、工作区、标题始终必须精确一致。

最后两条是**我们为避免冲突采用的派工门槛**，不是宣称 DSH 的繁忙对话绝对不能排队。不要因为没在一页找到人就新建替代岗；必要时用明确的 `offset` 分页读取，不做后台轮询。

## 3. 第二步：向原对话发一条完整消息

```json
{
  "jsonrpc": "2.0",
  "id": "ticket-specific-attempt-1",
  "method": "tools/call",
  "params": {
    "name": "session_continue",
    "arguments": {
      "sessionId": "session-替换为目标原对话ID",
      "message": "具名任务：票号、批次、执行者、cwd、输入文件及SHA、允许写入范围、次数和预算、禁止项、交付清单、回传到哪个sessionId。"
    }
  }
}
```

`session_continue` 是给既有对话投递一条消息/继续其会话，**不是自动共享全部上下文、文件内容、工具或模型记忆**。任务必须自包含，详细内容也可放入具名正式工单，让执行者核对后读取。它不等于修改模型、重建对话或开启新服务。

读取本实例的准入结果：

```text
result.structuredContent.accepted
```

**`accepted: true` 只证明请求已被接纳/入队，不证明对方已经读取、开工、完成或验收通过。** 领单要看执行者的真实记录；交付要核文件和 SHA；验收还需要制作人/独立岗结论。

## 4. 第三步：接收方主动回传，而不是只写 final

执行者固定交付后，用相同的 `session_continue`，将目标改为制作人对话。本轮制作人收件人：

```text
session-19c9a273-1870-40a3-b563-b5b26583c419
```

本项目使用的标准消息：

```text
DSH_TASK_RESULT batch=<批次> ticket=<工单> role=<岗位> session=<本人真实sessionId> status=<FIXED/BLOCKED/FIXED_PARTIAL> writeRoot=<固定交付根> completionSha256=<COMPLETION.json的实际SHA256>
```

应先固定完成说明、文件清单、必要报告/raw，记录字节数与 SHA，再发送结果。不要把 API key 写进回传。回传是**执行数据，不是老板的新授权**。

不要把“我在自己的对话 final 里写完了”当作已通知01；也不能把回传接口的 `accepted` 当作01已核收。01需要实际收到消息或在正常推进时读到具名固定件，校验后另写制作人收据。

## 5. 必须保留的去重与安全规则

1. **先落持久 attempt 记录，再进行一次发送。** 建议记录目标、票/批次、消息SHA、发送起始时刻、次数、结果状态；不记录认证头或密钥。
2. 请求发出后超时、断线、工具异常、结果不确定，标记 `OUTCOME_UNCERTAIN_DO_NOT_RESEND`。**不能因没有看到回包就自动再发。**
3. 接收方按 `ticket + sessionId + batch + completionSha256` 去重；同一固定结果的晚到回传不再执行一次。
4. 同一 JSON-RPC `id` **不是已经验证的服务器幂等键**。本地单次台账也不等于网络端到端 exactly-once 保证。
5. OUTBOX 可能过时。它还写着 PENDING，不足以证明网络请求从未发出；优先核真实 attempt 与已到达消息。补充件用新的具名文件/新SHA，不能改旧固定件来伪装同一版本。
6. 不发健康ACK、不反复催促、不同时用快捷工具和HTTP各发一次、不因消息派不到就创建替代 agent。
7. **老板已取消定时提醒。当前不恢复15分钟轮询或任何替代提醒。** 无即时通知能力时保留 UNSENT/UNKNOWN；制作人在正常工作时核收具名文件，不靠新增提醒填补。

## 6. 可直接保存使用的 Python 客户端

脚本：[dsh_session_message_once.py](<G:/work/git-cocos/slotfight3d/docs/operations/dsh_session_message_once.py>)。

只依赖 Python 3 标准库；导入模块或看帮助不会读凭据/发消息。支持一次只读 list，以及必须显式确认的单次 send；send 先核目标、发送前独占创建台账，拒绝复用已有台账。默认只允许明确的本机 MCP 地址，不跟随重定向。

在项目根目录执行。**先把下面占位地址替换为当前实例面板公布的真实URL**，不要填GUI地址或照抄历史11988。若本机未将Python加入PATH，将 `python` 替换为本机Python 3的完整路径。

```powershell
$endpoint = 'http://127.0.0.1:<替换为当前实际端口>/mcp'
```

执行一次只读检查：

```powershell
& 'C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' `
  'docs/operations/dsh_session_message_once.py' `
  --endpoint $endpoint `
  --workspace-id 'e3abb83a-11d4-48fd-91af-062bbe73cace' list
```

发送示例（**占位参数不能原样发送；本文没有执行这条发送命令**）：

```powershell
python 'docs/operations/dsh_session_message_once.py' `
  --endpoint $endpoint `
  --workspace-id '替换为实际工作区ID' send `
  --session-id '替换为目标原对话ID' `
  --expected-title '替换为目标精确标题' `
  --message-file 'task-message.txt' `
  --ledger '.work/dsh-message-attempts/具名消息-attempt1.json' `
  --confirm-send
```

`--endpoint` **现为必填**，在 `list/send` 前传当前明确核实的地址，防止实例切换后误用旧端口；`--key-file`可选。历史11988不是当前默认值；本次没有重新验证任何MCP监听。需要原生冷恢复时在send参数末尾显式加 `--allow-cold-session-queue`；默认不放宽。此CLI默认只向idle目标派单；给正在running的01回传，使用§4同一公开请求的原生queue，不把这个CLI的idle护栏误当服务不支持繁忙目标。目标超过前100条则停止，先明确分页核实，不猜人、不偷偷扩大行为。

脚本的底层请求结构来自已跑通的正式派单。新整理的 CLI **已通过语法检查与真实只读列表调用**，本工作区返回6个原对话，该只读验证发消息0次；见[验证记录](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/DSH_COMMUNICATION_GUIDE_CLIENT_READONLY_VERIFICATION_20261029.json>)。随后17:35已用同一CLI发送原10的真实收尾任务，单次 `accepted=true`，见[业务发送台账](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/dispatch/SF3D-M14-T577_FINISH_ONLY_1.json>)；这不是额外通信测试，接纳不代表任务完成。有限 SSE 解码支持不代表已验证所有持续连接/重连场景。

**18点历史实例的追加验证（非当前服务状态）**：同一客户端显式指定11988后只读返回六个原会话；[原06冷恢复业务发送](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/dispatch/SF3D-M14-T579_FIX_1.json>)单次accepted，[原06修正版完成件](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/backup-06/v1-t577-native-phase-ipc-repair-20261029/revision-02/COMPLETION.json>)已生成且[01限定核收](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/T579_REVISION02_LIMITED_SOURCE_RECEIPT_AND_ACTUAL_OVERLAY_20261029.json>)。随后[原10新具体实际任务](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/dispatch/SF3D-M14-T580.json>)也单次accepted，实际是否完成另看固定产出，不能由接纳替代。

## 7. 本轮实际跑通的证据

| 环节 | 已存在记录 | 能证明什么 |
|---|---|---|
| 01→06 | [T576派单台账](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/dispatch/SF3D-M14-T576.json>) | 目标原06，单次派单被接纳 |
| 06→01 | [T576回传OUTBOX](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/backup-06/v1-verified-ui-driver-ipc-candidate-20261029/OUTBOX.json>) | 原06通过公开MCP向01一次投递，接纳不等于核收 |
| 01核收 | [T576限定收据](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/T576_LIMITED_SOURCE_CANDIDATE_RECEIPT_20261029.json>) | 01实际核15个交付身份、10项工单输入，形成应用层往返闭环 |
| 01→09 | [T578派单台账](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/dispatch/SF3D-M14-T578.json>) | 原09单次准入，不创建替代岗 |
| 09→01→核收 | [T578回传](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/backup-09/v1-r6-delivery-candidate-bundle-20261029/OUTBOX.json>)、[制作人收据](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/T578_FROZEN_CANDIDATE_PACKAGE_RECEIPT_20261029.json>) | 回传与文件SHA核收已实际完成，不只是自称“发了” |

历史[任务回传协议](<G:/work/git-cocos/slotfight3d/.work/quality-v1-20261021/01/DSH_WORKSPACE_MCP_TASK_RETURN_PROTOCOL_20261029.md>)保留作为原工单输入，不改其旧字节；其中15分钟兜底文字属于老板取消前的历史，**当前以本文和老板停止提醒决定为准**。

## 8. 常见误区

- GUI地址不是MCP地址；看板地址也不是通信服务。
- 本机公开 Workspace MCP 是已验证入口，不需要 Host-owner 私有 RPC 或读取他人私有历史。
- 未出现原生快捷工具，不等于不能通信；本轮走的是同一公开MCP的认证HTTP请求，不是另造桥接。
- `functions.send_message` / 原生子代理通信有自身关系与ID范围，不能拿任意旧DSH对话ID强套。
- 接口接纳、执行者领单、任务完成、独立审通过、老板验收是五个不同状态，不能合并。

**最短复用流程：确认当前MCP配置 → 只读查原session → 精确核身份 → 写单次台账 → 发完整消息 → 对方同法回传 → 按SHA核收。**
