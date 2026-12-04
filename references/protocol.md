# Workspace MCP 协议与故障处理

本参考不包含真实key、当前端口或当前会话配置。先从现有插件面板取得当前URL；历史地址不能作默认值。

## HTTP与只读列表

```text
POST <当前MCP URL>
Authorization: Bearer <仅内存读取的专用key>
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-11-25
```

```json
{
  "jsonrpc": "2.0",
  "id": "list-once",
  "method": "tools/call",
  "params": {
    "name": "session_list",
    "arguments": {"workspaceId": "<当前真实workspaceId>", "limit": 100, "offset": 0}
  }
}
```

历史实测响应数组位于 `result.structuredContent.sessions`。核原ID、工作区、标题、status和agentAvailable。它们是公开元数据，不是私有对话历史。

## 给原对话投递／反向回传

```json
{
  "jsonrpc": "2.0",
  "id": "specific-message-attempt-1",
  "method": "tools/call",
  "params": {
    "name": "session_continue",
    "arguments": {
      "sessionId": "<目标原sessionId>",
      "message": "<自包含消息；回传时把目标改为原收件人>"
    }
  }
}
```

历史实测准入字段是 `result.structuredContent.accepted`；必须同时核JSON-RPC id与error、工具isError、structuredContent形状，不能只凭HTTP200。该接口按原ID使用原生queue，不自动共享上下文，也不等于创建会话或修改模型。

## 单次台账状态机

```text
精确身份预检
  → 独占创建attempt台账并fsync
  → ATTEMPT_MARKED_OUTCOME_UNKNOWN
  → 仅尝试一次session_continue
      accepted=true → QUEUED_ACCEPTED_NOT_DELIVERY_ACK
      未确认接纳   → ADMISSION_UNCONFIRMED_NO_RETRY
      断线/异常    → OUTCOME_UNCERTAIN_DO_NOT_RESEND
```

任何已发出或未知的mutation均不能自动重发。相同JSON-RPC id不是已验证的服务端幂等键；本地台账也不是跨机器exactly-once保证。接收方按票/批次/会话/完成件SHA去重。

## 客户端开关的边界

- 默认send只接受idle且agentAvailable=true的精确原会话。
- `--allow-cold-session-queue`：仅显式允许idle未加载原会话；不能用它绕过真正的不可用或权限限制。
- `--allow-running-target-queue`：仅显式允许running原收件人的queue，例如完成回传；不是抢占或重复派工许可。running且agentAvailable=false仍拒绝。
- 两种开关不放宽工作区、精确ID、精确标题、首100项或台账去重。
- key参数必填；本技能副本不使用原项目脚本里机器专属的默认key路径。禁止重定向和环境HTTP代理，以免转发专用认证头。
- SSE解码只处理有限响应，不提供持久订阅、自动重连或轮询。

## 常见情况

| 情况 | 处理 |
|---|---|
| GUI或MCP重启、连接拒绝 | 重新确认当前面板/status URL；不猜端口，不向多个服务发key |
| 401/403、模块没启用、缺key | 停止并说明缺项；由有权限者正常配置，不取cookie/token冒owner |
| 列表缺原对话／标题不符 | 明确分页只读核实；不创建替代岗，不改模型 |
| 目标繁忙 | 普通派单默认停；明确的结果回传才使用running队列开关 |
| accepted=true但无结果 | 只算接纳；等真实结果或在正常工作中核具名交付，不恢复提醒 |
| OUTBOX=PENDING但已有attempt | 检查真实台账；不能把PENDING当从未发送的证据 |
| 结果晚到但SHA已核收 | 记录到达并去重，不重开任务 |
| 完成件SHA变更 | 报冲突；若是订正，须有独立新版本/新SHA，旧固定件不改 |

## 验证来源与封装范围

2026-10-29原项目实际完成01→06→01及01→09→01的派单、回传、SHA核收；实例切换后的原06冷会话继续也产出了固定revision-02，随后直接回传匹配完成件SHA。归档指南保存了历史证据索引，指向原项目的绝对链接不随技能复制。

本包从该实测Python客户端封装，保留原协议与单次台账机制；新增key路径必填、显式running queue开关及禁用环境代理。新增分支仅离线mock验证，**没有为打包读取真实key、连接当前实例或发送业务/测试消息**。源文件SHA、封装差异和包内身份见包清单。
