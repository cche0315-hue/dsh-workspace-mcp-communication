"""Rebuild missing client/archive from explicitly provided verified source files; never overwrites."""
from pathlib import Path
import argparse
import ast
import hashlib
import json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-client', type=Path, required=True)
    parser.add_argument('--source-guide', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    original = args.source_client.read_bytes()
    s = original.decode('utf-8')

    def change(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError('Source version differs; do not guess or overwrite: ' + old)
        s = s.replace(old, new)

    change("DEFAULT_KEY = 'C:/Users/Administrator/.config/codingns4dsh/workspace-mcp-api-key'\n", '')
    change("parser.add_argument('--key-file', default=DEFAULT_KEY)", "parser.add_argument('--key-file', required=True, help='dedicated credential file for the verified instance')")
    change('urllib.request.build_opener(NoRedirect())', 'urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())')
    change('    args = parser.parse_args()', "    sending.add_argument('--allow-running-target-queue', action='store_true', help='explicit native queue to an exact running recipient, normally for result return; does not interrupt')\n    args = parser.parse_args()")
    change("if not target or target.get('workspaceId') != args.workspace_id or target.get('title') != args.expected_title or target.get('status') != 'idle':\n        parser.error('Exact target is not idle/matching in first100 sessions; stop, do not guess or create a replacement')", "if not target or target.get('workspaceId') != args.workspace_id or target.get('title') != args.expected_title:\n        parser.error('Exact target identity does not match in first100 sessions; stop, do not create a replacement')\n    if target.get('status') != 'idle' and not (args.allow_running_target_queue and target.get('status') == 'running'):\n        parser.error('Target is not idle; only an explicitly authorized native running queue is allowed')")
    change("if target.get('agentAvailable') is not True and not args.allow_cold_session_queue:", "if target.get('agentAvailable') is not True and not (args.allow_cold_session_queue and target.get('status') == 'idle'):")
    change("'agentAvailableAtPreflight': target.get('agentAvailable'), 'allowColdSessionQueue': args.allow_cold_session_queue,", "'agentAvailableAtPreflight': target.get('agentAvailable'), 'allowColdSessionQueue': args.allow_cold_session_queue,\n              'statusAtPreflight': target.get('status'), 'allowRunningTargetQueue': args.allow_running_target_queue,")
    ast.parse(s)
    destination = root / 'scripts/dsh_session_message_once.py'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('x', encoding='utf-8', newline='\n') as handle:
        handle.write(s)
    guide = args.source_guide.read_bytes()
    prefix = ('# 历史验证指南归档\n\n原文中的当前实例、端口、会话和路径均是2026-10-29原项目当时的上下文，不是本技能的运行配置。绝对证据链接不随技能复制。实际使用先读技能入口与协议参考；下方原文按字节保留。\n\n---\n\n').encode('utf-8')
    with (root / 'references/verified-guide-20261029.md').open('xb') as handle:
        handle.write(prefix + guide)
    print(json.dumps({'clientSourceSha256': hashlib.sha256(original).hexdigest(), 'guideSourceSha256': hashlib.sha256(guide).hexdigest(), 'credentialRead': False, 'httpRequests': 0}))


if __name__ == '__main__':
    main()
