#!/usr/bin/env python3
"""发现当前 DSH workspace MCP 端点（端口每次重启都会变）。

用法：
    python find-mcp.py            # 打印可用端点，如 http://127.0.0.1:9873/mcp
    python find-mcp.py --json     # 输出 JSON

逻辑：
1. 找 DeepSeek Harness 进程的监听端口（Windows: netstat + tasklist）；
2. 对每个端口 POST /mcp + Bearer key（~/.config/codingns4dsh/workspace-mcp-api-key）；
3. 首个返回 tools/list 的端口即当前端点。
"""
import json
import os
import subprocess
import sys
import urllib.request

KEY_PATH = os.path.expanduser("~/.config/codingns4dsh/workspace-mcp-api-key")
PROTO = "2025-11-25"


def read_key():
    try:
        with open(KEY_PATH, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def listen_ports():
    ports = set()
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-NetTCPConnection -State Listen | Select-Object LocalPort,OwningProcess | "
             "ForEach-Object { $p=(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue); "
             "if($p -and $p.ProcessName -match 'DeepSeek'){ $_.LocalPort } }"],
            capture_output=True, text=True, timeout=30,
        ).stdout
        for line in out.splitlines():
            line = line.strip()
            if line.isdigit():
                ports.add(int(line))
    except Exception:
        pass
    if not ports:
        # 兜底：常见端口段
        ports = {4360, 4361, 4362, 9873, 4598}
    return sorted(ports)


def probe(port, key):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/mcp",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": "Bearer " + key,
            "MCP-Protocol-Version": PROTO,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            payload = json.loads(resp.read().decode())
        tools = (payload.get("result") or {}).get("tools") or []
        if any(t.get("name") == "session_list" for t in tools):
            return True
    except Exception:
        return False
    return False


def main():
    key = read_key()
    if not key:
        print("ERROR: 找不到 key 文件 " + KEY_PATH, file=sys.stderr)
        return 2
    found = []
    for port in listen_ports():
        if probe(port, key):
            found.append(f"http://127.0.0.1:{port}/mcp")
    if "--json" in sys.argv:
        print(json.dumps({"endpoints": found, "keyPath": KEY_PATH}, ensure_ascii=False))
    else:
        if not found:
            print("ERROR: 没有找到可用端点（DSH 是否启动？Workspace MCP 是否开启？）", file=sys.stderr)
        for url in found:
            print(url)
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
