"""Public Workspace MCP: read-only list, or ONE ledger-guarded message attempt.
No imports read credentials or start a service. Python 3 standard library only.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request



def decode_response(raw):
    text = raw.decode('utf-8-sig').strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Finite response only; not a persistent SSE connection or polling loop.
        for event in text.replace('\r\n', '\n').split('\n\n'):
            data = '\n'.join(line[5:].lstrip() for line in event.splitlines() if line.startswith('data:'))
            if not data:
                continue
            try:
                value = json.loads(data)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and ('result' in value or 'error' in value):
                return value
        raise ValueError('No finite JSON-RPC response found; do not resend a mutation')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward the dedicated credential to a redirected URL.


def rpc(endpoint, key, request_id, tool, arguments):
    body = {'jsonrpc': '2.0', 'id': request_id, 'method': 'tools/call',
            'params': {'name': tool, 'arguments': arguments}}
    headers = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
               'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-11-25'}
    request = urllib.request.Request(endpoint, data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
                                     headers=headers, method='POST')
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=30) as response:
        reply = decode_response(response.read())
    if reply.get('id') != request_id:
        raise ValueError('JSON-RPC response id mismatch')
    if reply.get('error') or reply.get('result', {}).get('isError'):
        raise RuntimeError('JSON-RPC or MCP tool error; do not resend a mutation')
    result = reply.get('result', {}).get('structuredContent')
    if not isinstance(result, dict):
        raise ValueError('Unexpected response shape; do not resend a mutation')
    return result


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True, help='current explicitly verified Workspace MCP URL; never reuse a stale port')
    parser.add_argument('--key-file', required=True, help='dedicated credential file for the verified instance')
    parser.add_argument('--workspace-id', required=True)
    sub = parser.add_subparsers(dest='action', required=True)
    listing = sub.add_parser('list', help='one read-only session_list request')
    listing.add_argument('--limit', type=int, default=100, choices=range(1, 101))
    listing.add_argument('--offset', type=int, default=0)
    sending = sub.add_parser('send', help='one explicit, ledger-guarded session_continue attempt')
    sending.add_argument('--session-id', required=True)
    sending.add_argument('--expected-title', required=True)
    sending.add_argument('--message-file', type=Path, required=True)
    sending.add_argument('--ledger', type=Path, required=True)
    sending.add_argument('--confirm-send', action='store_true')
    sending.add_argument('--allow-cold-session-queue', action='store_true', help='explicitly allow native queue to the same persisted idle session when its live agent is not loaded; never creates/replaces a session')
    sending.add_argument('--allow-running-target-queue', action='store_true', help='explicit native queue to an exact running recipient, normally for result return; does not interrupt')
    args = parser.parse_args()
    url = urllib.parse.urlsplit(args.endpoint)
    if url.scheme not in ('http', 'https') or url.hostname not in ('127.0.0.1', 'localhost', '::1') or url.path.rstrip('/') != '/mcp' or url.username or url.password or url.query or url.fragment:
        parser.error('Use only an explicitly verified local Workspace MCP endpoint; never scan or guess ports')
    key_path = Path(args.key_file)
    if args.action == 'send':
        if not args.confirm_send:
            parser.error('Sending requires --confirm-send; no mutation was made')
        if args.ledger.exists():
            parser.error('Attempt ledger already exists; no resend is allowed')
        if args.message_file.resolve() == key_path.resolve():
            parser.error('Credential files cannot be sent as messages')
        message = args.message_file.read_text(encoding='utf-8-sig')
        if not message.strip():
            parser.error('Message is empty')
    key = key_path.read_text(encoding='utf-8-sig').strip()
    if not key:
        parser.error('Dedicated MCP credential is empty')
    limit, offset = (args.limit, args.offset) if args.action == 'list' else (100, 0)
    if offset < 0:
        parser.error('offset must not be negative')
    listed = rpc(args.endpoint, key, 'readonly-list', 'session_list',
                 {'workspaceId': args.workspace_id, 'limit': limit, 'offset': offset})
    sessions = listed.get('sessions', [])
    if args.action == 'list':
        print(json.dumps({'workspaceId': args.workspace_id, 'limit': limit, 'offset': offset,
                          'sessions': [{k: row.get(k) for k in ('sessionId', 'title', 'status', 'agentAvailable', 'workspaceId')} for row in sessions]}, ensure_ascii=False, indent=2))
        return
    target = next((row for row in sessions if row.get('sessionId') == args.session_id), None)
    if not target or target.get('workspaceId') != args.workspace_id or target.get('title') != args.expected_title:
        parser.error('Exact target identity does not match in first100 sessions; stop, do not create a replacement')
    if target.get('status') != 'idle' and not (args.allow_running_target_queue and target.get('status') == 'running'):
        parser.error('Target is not idle; only an explicitly authorized native running queue is allowed')
    if target.get('agentAvailable') is not True and not (args.allow_cold_session_queue and target.get('status') == 'idle'):
        parser.error('Live agent is not loaded; stop unless explicitly using documented native cold-session queue')
    if key in message:
        parser.error('Message contains the dedicated credential; refusing to send')
    record = {'purpose': 'one explicit message, NOT a server-side exactly-once guarantee',
              'workspaceId': args.workspace_id, 'sessionId': args.session_id,
              'expectedTitle': args.expected_title, 'endpoint': args.endpoint,
              'agentAvailableAtPreflight': target.get('agentAvailable'), 'allowColdSessionQueue': args.allow_cold_session_queue,
              'statusAtPreflight': target.get('status'), 'allowRunningTargetQueue': args.allow_running_target_queue,
              'attemptStartedAt': stamp(), 'attemptCount': 1,
              'state': 'ATTEMPT_MARKED_OUTCOME_UNKNOWN', 'accepted': None,
              'messageSha256': hashlib.sha256(message.encode('utf-8')).hexdigest(), 'message': message}
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    with args.ledger.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        result = rpc(args.endpoint, key, 'one-message-' + record['messageSha256'][:16],
                     'session_continue', {'sessionId': args.session_id, 'message': message})
        record.update({'responseObservedAt': stamp(), 'response': result,
                       'accepted': result.get('accepted'),
                       'state': 'QUEUED_ACCEPTED_NOT_DELIVERY_ACK' if result.get('accepted') is True else 'ADMISSION_UNCONFIRMED_NO_RETRY'})
    except Exception as error:
        record.update({'responseObservedAt': stamp(), 'state': 'OUTCOME_UNCERTAIN_DO_NOT_RESEND',
                       'errorType': type(error).__name__})
    args.ledger.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: record[k] for k in ('sessionId', 'attemptCount', 'accepted', 'state')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
