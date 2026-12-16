"""Photo to probe guide, MANUAL mode (experimental). Run: python software/guide_app.py --demo

Local page on 127.0.0.1 only. The photo goes to an AI provider only after the
person presses the consent button for that photo. --demo uses a fixed fixture
provider and a drawn generic charger board: no network call at all.
Without --demo the OpenAI provider is used when OPENAI_API_KEY is set; with no
key the person places the markers by hand.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import argparse, hashlib, json, secrets

from workstation import Rejected
from probe_guide import GuideSession, FakeProvider, OpenAIProvider, SavedGuideProvider

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / 'guide_fixtures/demo_charger_checks.json'
MAX_ACTION = 4096


def demo_guide(out):
    from demo_board import draw_charger_board
    return GuideSession(out, FakeProvider(FIXTURE), demo_photo=draw_charger_board(), simulated=True)


def make_server(guide, port=8766):
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def send(self, code, data, ctype='application/json'):
            if isinstance(data, str): data = data.encode()
            self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store'); self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'")
            self.send_header('Permissions-Policy', 'camera=(self), microphone=()')
            self.end_headers(); self.wfile.write(data)

        def state(self, code=200, error=None):
            s = guide.state()
            if error: s['error'] = error
            return self.send(code, json.dumps(s, allow_nan=False, ensure_ascii=False))

        def valid_host(self):
            return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')

        def do_GET(self):
            if not self.valid_host(): return self.send(403, b'Host rejected', 'text/plain')
            path = self.path.split('?', 1)[0]  # the page adds ?<photo hash> to bust image caches
            if self.path == '/':
                return self.send(200, (ROOT / 'visual/guide.html').read_text(encoding='utf-8').replace('__TOKEN__', token), 'text/html; charset=utf-8')
            if self.path == '/guide.js': return self.send(200, (ROOT / 'visual/guide.js').read_bytes(), 'application/javascript')
            if self.path == '/state': return self.state()
            with guide.lock:
                if path == '/photo.png' and guide.view is not None: return self.send(200, guide.view.png, 'image/png')
                if path == '/overlay.svg' and guide.session is not None and guide.status == 'READING':
                    try: return self.send(200, guide.session.svg(), 'image/svg+xml')
                    except (Rejected, OSError) as exc: return self.send(409, str(exc), 'text/plain')
            self.send(404, b'Not found', 'text/plain')

        def do_POST(self):
            expected = (f'http://127.0.0.1:{self.server.server_port}', f'http://localhost:{self.server.server_port}')
            if not self.valid_host() or self.headers.get('X-Session-Token') != token or self.headers.get('Origin') not in expected:
                return self.send(403, b'Request rejected', 'text/plain')
            try:
                count = int(self.headers.get('Content-Length', '0'))
                if self.path == '/recording':
                    from probe_guide import MAX_RECORDING_BYTES
                    if count > MAX_RECORDING_BYTES:
                        guide.save_recording(None, count, 0, 'video/webm')  # raises the plain-words refusal before reading anything
                    self.connection.settimeout(30)
                    check = self.headers.get('X-Check')
                    guide.save_recording(self.rfile, count, float(self.headers.get('X-Duration', '0')), (self.headers.get('Content-Type') or '').split(';')[0],
                                         int(check) if check and check.isdigit() else None)
                    return self.state()
                if self.path == '/photo':
                    from photos import MAX_BYTES
                    from urllib.parse import unquote
                    if not 0 < count <= MAX_BYTES: raise ValueError('Photo exceeds import size limit')
                    self.connection.settimeout(10); data = self.rfile.read(count)
                    if len(data) != count: raise ValueError('Truncated original photo')
                    guide.import_photo(data, unquote(self.headers.get('X-Photo-Name', 'original')), self.headers.get('X-Photo-Source', 'FILE_UPLOAD'))
                    return self.state()
                if self.path != '/action': return self.send(404, b'Not found', 'text/plain')
                if not 0 < count <= MAX_ACTION or self.headers.get('Content-Type') != 'application/json':
                    raise ValueError('Bounded JSON action required')
                self.connection.settimeout(2); body = self.rfile.read(count)
                if len(body) != count: raise ValueError('Truncated action')
                cmd = json.loads(body, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))
                if not isinstance(cmd, dict): raise ValueError('Action must be an object')
                run(cmd)
                return self.state()
            except Rejected as exc:
                return self.state(409, str(exc))
            except (ValueError, OSError, KeyError, TypeError) as exc:
                return self.state(400, str(exc) or 'Bad request')

    def run(cmd):
        a = cmd.get('action')
        if a == 'safety_ack': guide.acknowledge_safety()
        elif a == 'use_demo_photo':
            if guide.demo_photo is None: raise Rejected('No demo photo in this mode')
            guide.import_photo(guide.demo_photo, 'demo-charger-board.png')
        elif a == 'consent': guide.give_consent(cmd['photo_sha256'])
        elif a == 'propose':
            guide.propose()
            saved_for = hashlib.sha256(guide.demo_photo).hexdigest() if guide.demo_photo else None
            if getattr(guide.provider, 'name', '') == 'SAVED_GUIDE' and saved_for == guide.photo_sha256:
                # A saved guide was prepared and checked by a person for this exact photo (same SHA-256): confirm its markers
                # and start. Every marker still passes the same pair and binding checks, and check 1 still needs a reading.
                # Any other photo stays at marker confirmation.
                from probe_guide import DISCHARGE_ID
                if guide.capacitor['red'] and guide.capacitor['black']: guide.decide(DISCHARGE_ID, 'CONFIRMED')
                for k in list(guide.proposals): guide.decide(k, 'CONFIRMED')
                guide.begin()
        elif a == 'add_manual': guide.add_manual(cmd['template'], cmd['red'], cmd['black'])
        elif a == 'move': guide.move(cmd['check_id'], cmd['which'], cmd['x'], cmd['y'])
        elif a == 'decide': guide.decide(cmd['check_id'], cmd['decision'])
        elif a == 'no_capacitor': guide.set_no_capacitor(cmd['value'] is True)
        elif a == 'begin': guide.begin()
        elif a == 'reading': guide.submit(cmd['step_id'], cmd.get('text'), cmd.get('unit'), cmd.get('overload') is True)
        elif a == 'answer': guide.answer(cmd['step_id'], cmd['question'], cmd['choice'])
        elif a == 'cancel_question': guide.cancel_question()
        elif a == 'restart': guide.restart()
        elif a == 'retype': guide.retype(cmd['step_id'])
        elif a == 'skip': guide.skip(cmd['step_id'])
        else: raise ValueError('Unknown action')

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True; server.guide = guide
    return server


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--demo', action='store_true', help='Drawn demo board and fixture answers; no network')
    p.add_argument('--port', type=int, default=8766)
    p.add_argument('--output', type=Path, default=ROOT.parent / '.tooling/guide-session')
    p.add_argument('--no-ai', action='store_true', help='Never call an AI provider; place markers by hand')
    p.add_argument('--guide', type=Path, help='A saved guide file (checks JSON) prepared for one board photo; no network')
    p.add_argument('--photo', type=Path, help='The board photo the saved guide belongs to')
    a = p.parse_args()
    if bool(a.guide) != bool(a.photo): p.error('--guide and --photo go together')
    if a.guide:
        guide = GuideSession(a.output, SavedGuideProvider(a.guide), demo_photo=a.photo.read_bytes())
    elif a.demo:
        guide = demo_guide(a.output)
    else:
        provider = None if a.no_ai else OpenAIProvider()
        if provider is not None and not provider.available: provider = None
        guide = GuideSession(a.output, provider)
    srv = make_server(guide, a.port)
    print(f'Photo to probe guide: http://127.0.0.1:{srv.server_port} (' + ('SAVED GUIDE, NO NETWORK' if a.guide else 'SIMULATED DEMO, NO NETWORK' if a.demo else ('AI: ' + guide.provider.name if guide.provider else 'NO AI, MARKERS BY HAND')) + ')', flush=True)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close()
