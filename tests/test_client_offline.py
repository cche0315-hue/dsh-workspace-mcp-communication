"""Offline mocks only: no real credential, HTTP, service, or session mutation."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('skill_client', ROOT / 'scripts/dsh_session_message_once.py')
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dsh_skill_offline_')
        self.root = Path(self.temp.name).resolve()
        assert self.root.name.startswith('dsh_skill_offline_')
        self.addCleanup(self.temp.cleanup)
        self.key = self.root / 'fake-key'
        self.key.write_text('OFFLINE_DUMMY_NOT_A_CREDENTIAL', encoding='utf-8')
        self.message = self.root / 'message.txt'
        self.message.write_text('offline fixture only', encoding='utf-8')
        self.ledger = self.root / 'attempt.json'
        self.row = dict(sessionId='session-offline', workspaceId='workspace-offline', title='offline', status='idle', agentAvailable=True)
        self.calls = []
        self.uncertain = False

    def fake_rpc(self, endpoint, key, request_id, tool, arguments):
        self.calls.append(tool)
        if tool == 'session_list':
            return {'sessions': [self.row]}
        self.assertEqual(tool, 'session_continue')
        before = json.loads(self.ledger.read_text(encoding='utf-8'))
        self.assertEqual(before['state'], 'ATTEMPT_MARKED_OUTCOME_UNKNOWN')
        self.assertEqual(before['attemptCount'], 1)
        if self.uncertain:
            raise TimeoutError('offline fixture')
        return {'accepted': True, 'sessionId': self.row['sessionId']}

    def run_cli(self, flags=(), action='send'):
        args = ['client', '--endpoint', 'http://127.0.0.1:1/mcp', '--key-file', str(self.key), '--workspace-id', 'workspace-offline', action]
        if action == 'send':
            args += ['--session-id', 'session-offline', '--expected-title', 'offline', '--message-file', str(self.message), '--ledger', str(self.ledger), '--confirm-send']
        args += list(flags)
        with patch.object(sys, 'argv', args), patch.object(client, 'rpc', side_effect=self.fake_rpc), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            client.main()

    def test_list_readonly(self):
        self.run_cli(action='list')
        self.assertEqual(self.calls, ['session_list'])
        self.assertFalse(self.ledger.exists())

    def test_send_accepted_once_and_ledger_before_mutation(self):
        self.run_cli()
        self.assertEqual(self.calls, ['session_list', 'session_continue'])
        data = json.loads(self.ledger.read_text(encoding='utf-8'))
        self.assertTrue(data['accepted'])
        self.assertEqual(data['state'], 'QUEUED_ACCEPTED_NOT_DELIVERY_ACK')
        self.assertNotIn(self.key.read_text(), self.ledger.read_text())

    def test_existing_ledger_blocks_even_preflight(self):
        self.ledger.write_text('{}', encoding='utf-8')
        with self.assertRaises(SystemExit):
            self.run_cli()
        self.assertEqual(self.calls, [])

    def test_unknown_mutation_is_not_retried(self):
        self.uncertain = True
        self.run_cli()
        self.assertEqual(self.calls.count('session_continue'), 1)
        self.assertEqual(json.loads(self.ledger.read_text())['state'], 'OUTCOME_UNCERTAIN_DO_NOT_RESEND')

    def test_wrong_title_blocks(self):
        self.row['title'] = 'another'
        with self.assertRaises(SystemExit):
            self.run_cli()
        self.assertFalse(self.ledger.exists())
        self.assertEqual(self.calls, ['session_list'])

    def test_busy_requires_explicit_queue_flag(self):
        self.row['status'] = 'running'
        with self.assertRaises(SystemExit):
            self.run_cli()
        self.assertFalse(self.ledger.exists())

    def test_explicit_busy_queue(self):
        self.row['status'] = 'running'
        self.run_cli(['--allow-running-target-queue'])
        self.assertEqual(self.calls.count('session_continue'), 1)
        data = json.loads(self.ledger.read_text())
        self.assertEqual(data['statusAtPreflight'], 'running')
        self.assertTrue(data['allowRunningTargetQueue'])

    def test_cold_requires_explicit_flag(self):
        self.row['agentAvailable'] = False
        with self.assertRaises(SystemExit):
            self.run_cli()
        self.assertFalse(self.ledger.exists())

    def test_explicit_idle_cold_queue(self):
        self.row['agentAvailable'] = False
        self.run_cli(['--allow-cold-session-queue'])
        self.assertEqual(self.calls.count('session_continue'), 1)

    def test_running_unavailable_stays_blocked(self):
        self.row.update(status='running', agentAvailable=False)
        with self.assertRaises(SystemExit):
            self.run_cli(['--allow-cold-session-queue', '--allow-running-target-queue'])
        self.assertFalse(self.ledger.exists())

    def test_json_and_finite_sse(self):
        value = {'jsonrpc': '2.0', 'id': 'offline', 'result': {'structuredContent': {'accepted': True}}}
        raw = json.dumps(value).encode()
        self.assertEqual(client.decode_response(raw), value)
        self.assertEqual(client.decode_response(b'event: message\ndata: ' + raw + b'\n\n'), value)

    def test_redirect_denied(self):
        self.assertIsNone(client.NoRedirect().redirect_request(None, None, 302, 'moved', {}, 'http://example.invalid/'))

    def test_rpc_uses_direct_connection_without_proxy(self):
        reply = {'id': 'offline', 'result': {'structuredContent': {'accepted': True}}}
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return json.dumps(reply).encode()
        with patch.object(client.urllib.request, 'build_opener') as build:
            build.return_value.open.return_value = Response()
            result = client.rpc('http://127.0.0.1:1/mcp', 'DUMMY', 'offline', 'session_continue', {})
            self.assertTrue(result['accepted'])
            self.assertTrue(any(isinstance(h, client.urllib.request.ProxyHandler) and h.proxies == {} for h in build.call_args.args))


if __name__ == '__main__':
    unittest.main()
