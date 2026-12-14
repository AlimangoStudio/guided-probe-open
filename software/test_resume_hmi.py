"""Offline regressions; no serial devices or energized hardware are used."""
import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from visual_app import demo_session, make_server
from panel_link import PanelProtocol


class ResumeHmiTests(unittest.TestCase):
    def test_reboot_keeps_mapping_but_discards_draft_and_old_events(self):
        with tempfile.TemporaryDirectory() as folder:
            panel = PanelProtocol(demo_session(Path(folder)))
            mapping = ('MODE', 'RANGE', 'FUNCTION', 'WORKFLOW')
            panel.navigator.direct_fields = mapping
            panel.accept('HMI:HELLO ABCD1234')
            panel.navigator.draft = {'MODE': 'MANUAL'}
            panel.last_event = 99
            panel.accept('HMI:HELLO ABCD5678')
            self.assertEqual(panel.navigator.direct_fields, mapping)
            self.assertIsNone(panel.navigator.draft)
            self.assertEqual(panel.last_event, -1)
            panel.accept('HMI:EVT ' + json.dumps(dict(boot='ABCD5678', seq=1,
                revision=0, kind='DIRECT_ADJUST', encoder=0, delta=1)))
            self.assertEqual(panel.navigator.draft['MODE'], 'MANUAL')

    def test_photo_headers_stop_acquisition_before_body_arrives(self):
        with tempfile.TemporaryDirectory() as folder:
            session = demo_session(Path(folder))
            session.start()
            stopped = threading.Event()
            original_stop = session.stop
            def stop():
                original_stop()
                stopped.set()
            session.stop = stop
            server = make_server(session, 0)
            server.stop_worker()
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                import urllib.request
                import re
                base = f'http://127.0.0.1:{server.server_port}'
                with urllib.request.urlopen(base) as response:
                    token = re.search('name="session-token" content="([^"]+)"', response.read().decode()).group(1)
                with socket.create_connection(('127.0.0.1', server.server_port), timeout=2) as client:
                    headers = (f'POST /photo HTTP/1.1\r\nHost: 127.0.0.1:{server.server_port}\r\n'
                        f'Origin: {base}\r\nX-Session-Token: {token}\r\nContent-Length: 4\r\n\r\n')
                    client.sendall(headers.encode())
                    self.assertTrue(stopped.wait(1), 'Acquisition continued while upload body was pending')
                    self.assertEqual(session.status, 'STOPPED')
                    client.sendall(b'bad!')
                    self.assertIn(b'400', client.recv(4096))
                    self.assertEqual(session.status, 'STOPPED')
            finally:
                server.shutdown()
                server.server_close()
                thread.join(2)


if __name__ == '__main__':
    unittest.main()
