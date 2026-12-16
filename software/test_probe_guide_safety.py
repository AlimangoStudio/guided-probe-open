"""Photo guide safety gates (PR 1 review). Synthetic fixtures only: no real board, no camera, no network.

Written against the old API before the fix and run on ea6c1c4 (recorded output in the PR comment): all fail there
except two guards for behaviour that already held (bad check-1 readings stay locked; a new session starts empty).
Passing tests show that the gates hold for these synthetic cases. They say nothing about real-world safety.
"""
from pathlib import Path
from io import BytesIO
from dataclasses import replace
import ast, copy, json, re, tempfile, threading, unittest, urllib.request, urllib.error

from PIL import Image
from workstation import Rejected
from probe_guide import GuideSession, FakeProvider, SavedGuideProvider, Marker, DISCHARGE_ID
from demo_board import draw_charger_board

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / 'guide_fixtures/demo_charger_checks.json'


def png(w, h, colour=(40, 60, 50)):
    out = BytesIO(); Image.new('RGB', (w, h), colour).save(out, format='PNG'); return out.getvalue()


def fixture_with(**changes):
    data = json.loads(FIXTURE.read_text(encoding='utf-8'))
    for k, v in changes.items(): data[k] = v
    tmp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8')
    json.dump(data, tmp); tmp.close()
    return Path(tmp.name)


def demo(tmp, provider=None, **kw):
    from guide_app import demo_guide
    g = demo_guide(tmp) if provider is None else GuideSession(tmp, provider, demo_photo=draw_charger_board(), **kw)
    g.acknowledge_safety(); g.import_photo(g.demo_photo, 'demo.png'); g.give_consent(g.photo_sha256); g.propose()
    return g


def confirm_all(g):
    for k in list(g.proposals): g.decide(k, 'CONFIRMED')
    g.decide(DISCHARGE_ID, 'CONFIRMED')


def current_id(g):
    cur = g.state()['current']
    return cur and cur['id']


class MarkerPairTests(unittest.TestCase):
    """F1: the stored-charge markers were never checked for being two different points."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def test_identical_capacitor_markers_are_refused_and_nothing_starts(self):
        g = demo(self.tmp.name)
        g.move(DISCHARGE_ID, 'red', .3, .3); g.move(DISCHARGE_ID, 'black', .3, .3)
        for k in list(g.proposals): g.decide(k, 'CONFIRMED')
        with self.assertRaises(Rejected): g.decide(DISCHARGE_ID, 'CONFIRMED')
        with self.assertRaises(Rejected): g.begin()
        self.assertIsNone(g.session); self.assertNotEqual(g.status, 'READING')

    def test_close_capacitor_markers_on_a_large_photo_are_refused(self):
        # 4000 x 3000 photo: 0.003 of the width is 12 px, far closer than two probe tips can sit
        g = GuideSession(self.tmp.name, None); g.acknowledge_safety(); g.import_photo(png(4000, 3000), 'big.png')
        g.add_manual('continuity', {'x': .2, 'y': .3, 'label': 'left end of the fuse'}, {'x': .4, 'y': .3, 'label': 'right end of the fuse'})
        g.decide('my-continuity-1', 'CONFIRMED')
        g.move(DISCHARGE_ID, 'red', .500, .5); g.move(DISCHARGE_ID, 'black', .503, .5)
        with self.assertRaises(Rejected): g.decide(DISCHARGE_ID, 'CONFIRMED')
        with self.assertRaises(Rejected): g.begin()
        self.assertIsNone(g.session)

    def test_close_check_markers_on_a_large_photo_are_refused(self):
        # 0.006 apart passed the old 0.005 view-box rule; on a 4000 px photo that is 24 px
        g = GuideSession(self.tmp.name, None); g.acknowledge_safety(); g.import_photo(png(4000, 3000), 'big.png')
        with self.assertRaises(Rejected):
            g.add_manual('continuity', {'x': .5, 'y': .5, 'label': 'a'}, {'x': .506, 'y': .5, 'label': 'b'})
        self.assertEqual(len(g.proposals), 0)

    def test_ai_capacitor_proposal_on_one_spot_is_not_offered(self):
        same = {'red': {'x': .2, 'y': .69, 'label': '+ leg of C1'}, 'black': {'x': .2, 'y': .69, 'label': '- leg of C1'}}
        g = demo(self.tmp.name, FakeProvider(fixture_with(bulk_capacitor=same)))
        for k in list(g.proposals): g.decide(k, 'CONFIRMED')
        with self.assertRaises(Rejected): g.decide(DISCHARGE_ID, 'CONFIRMED')
        with self.assertRaises(Rejected): g.begin()
        self.assertIsNone(g.session)

    def test_ai_check_with_close_markers_is_dropped(self):
        data = json.loads(FIXTURE.read_text(encoding='utf-8'))
        data['checks'][0]['black'] = dict(data['checks'][0]['red'], x=data['checks'][0]['red']['x'] + .006, label='x')
        g = demo(self.tmp.name, FakeProvider(fixture_with(checks=data['checks'])))
        self.assertNotIn(data['checks'][0]['id'], g.proposals)  # 0.006 of 1200 px is 7 px


class StoredChargeGateTests(unittest.TestCase):
    """F2: 'no big capacitor' removed the stored-charge check and the lock on every other check."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def test_no_capacitor_claim_still_needs_the_stored_charge_reading_first(self):
        g = demo(self.tmp.name)
        g.set_no_capacitor(True)
        for k in list(g.proposals): g.decide(k, 'CONFIRMED')
        with self.assertRaises(Rejected): g.begin()  # two points still have to be placed and confirmed
        self.assertIsNone(g.session)

    def test_no_capacitor_claim_then_points_and_reading_unlock_in_order(self):
        g = demo(self.tmp.name)
        g.set_no_capacitor(True)
        g.move(DISCHARGE_ID, 'red', .05, .45); g.move(DISCHARGE_ID, 'black', .05, .6)
        confirm_all(g); g.begin()
        self.assertEqual(current_id(g), DISCHARGE_ID)
        with self.assertRaises(Rejected): g.submit('fuse', '0.3', overload=False, beep='yes')
        g.submit(DISCHARGE_ID, '0.3')
        self.assertEqual(current_id(g), 'fuse')

    def test_restart_after_a_no_capacitor_attempt_needs_the_reading_again(self):
        g = demo(self.tmp.name)
        g.set_no_capacitor(True); g.move(DISCHARGE_ID, 'red', .05, .45); g.move(DISCHARGE_ID, 'black', .05, .6)
        confirm_all(g); g.begin()
        self.assertEqual(current_id(g), DISCHARGE_ID)
        g.submit(DISCHARGE_ID, '0.2')
        g.restart(); g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin()  # check 1's points get a new Yes every attempt
        self.assertEqual(current_id(g), DISCHARGE_ID)
        with self.assertRaises(Rejected): g.submit('fuse', '0.3', beep='yes')

    def test_bad_readings_keep_everything_locked(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin()
        for text in ('', '   ', 'safe', '0..3', 'nan', 'inf', '1e9'):
            with self.assertRaises(Rejected): g.submit(DISCHARGE_ID, text)
            self.assertEqual(current_id(g), DISCHARGE_ID)
        g.submit(DISCHARGE_ID, None, None, overload=True)  # OL on the 600 V range: over the limit
        self.assertEqual(current_id(g), DISCHARGE_ID); self.assertTrue(g.discharge_wait)
        g.submit(DISCHARGE_ID, '230')
        self.assertEqual(current_id(g), DISCHARGE_ID)
        with self.assertRaises(Rejected): g.submit('fuse', '0.1', beep='yes')  # a reassuring reading for another check

    def test_millivolt_override_cannot_shrink_a_high_reading(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin()
        try:
            g.submit(DISCHARGE_ID, '300', 'MV')  # the 600 V range shows volts: 300 here is 300 V
        except Rejected:
            pass
        self.assertEqual(current_id(g), DISCHARGE_ID)

    def test_locked_check_cannot_be_brought_up_by_type_again(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin()
        try:
            g.retype('fuse')
        except Rejected:
            pass
        self.assertEqual(current_id(g), DISCHARGE_ID)

    def test_unknown_device_input_stays_at_marker_confirmation(self):
        for value in ('unknown', 'mains', 'powered', 7):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as tmp:
                g = demo(tmp, FakeProvider(FIXTURE), context={'device_input': value}); confirm_all(g)
                with self.assertRaises(Rejected): g.begin()
                self.assertIsNone(g.session)


class InvalidationTests(unittest.TestCase):
    """A confirmation belongs to one photo and one set of marker coordinates."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def test_changed_capacitor_markers_after_confirmation_block_begin(self):
        g = demo(self.tmp.name); confirm_all(g)
        g.capacitor['black'] = replace(g.capacitor['black'], x=g.capacitor['red'].x, y=g.capacitor['red'].y)  # tampered or restored state
        with self.assertRaises(Rejected): g.begin()
        self.assertIsNone(g.session)

    def test_changed_check_markers_after_confirmation_block_begin(self):
        g = demo(self.tmp.name); confirm_all(g)
        p = g.proposals['fuse']; p['check'] = replace(p['check'], red=Marker(.9, .9, 'moved'))
        with self.assertRaises(Rejected): g.begin()
        self.assertIsNone(g.session)

    def test_changed_markers_during_a_session_block_do_the_checks_again(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin(); g.submit(DISCHARGE_ID, '0.4')
        g.capacitor['red'] = Marker(.6, .6, '+ leg')  # tampered or restored state
        with self.assertRaises(Rejected): g.restart()
        self.assertNotEqual(g.status, 'READING'); self.assertEqual(g.capacitor['decision'], 'PENDING')

    def test_confirmation_cannot_be_reused_for_another_photo(self):
        g = demo(self.tmp.name); confirm_all(g)
        from photos import store_original, decode_original
        path, manifest = store_original(png(1200, 800, (9, 9, 9)), g.out / 'photos', 'other.png', 'FILE_UPLOAD')
        g.photo_path, g.manifest, g.view = path, manifest, decode_original(path.read_bytes())  # restored state with another photo
        with self.assertRaises(Rejected): g.begin()
        self.assertIsNone(g.session)

    def test_ai_reproposal_with_other_capacitor_markers_needs_a_new_yes(self):
        g = demo(self.tmp.name); g.decide(DISCHARGE_ID, 'CONFIRMED')
        moved = {'red': {'x': .25, 'y': .69, 'label': '+ leg of C1'}, 'black': {'x': .4, 'y': .69, 'label': '- leg of C1'}}
        g.provider = FakeProvider(fixture_with(bulk_capacitor=moved)); g.propose()
        self.assertEqual(g.capacitor['decision'], 'PENDING'); self.assertEqual(g.capacitor['red'].x, .25)

    def test_a_new_session_over_the_same_folder_starts_from_nothing(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin(); g.submit(DISCHARGE_ID, '0.4')
        again = GuideSession(self.tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        self.assertEqual((again.status, again.capacitor['decision'], again.session), ('SAFETY', 'PENDING', None))
        with self.assertRaises(Rejected): again.begin()


class SimulatedLabelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def run_demo(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin()
        g.submit(DISCHARGE_ID, '0.3')
        while g.status == 'READING':
            cur = g.state()['current']
            if cur['kind'] == 'continuity': g.submit(cur['id'], '0.4', beep='yes')
            elif cur['kind'] == 'diode': g.submit(cur['id'], '.550')
            else: g.submit(cur['id'], None, None, overload=True)
        return g

    def test_demo_outputs_say_simulated_everywhere(self):
        g = self.run_demo()
        s = g.state()
        self.assertIs(s.get('simulated'), True)
        self.assertIn('SIMULATED', (s.get('summary') or {}).get('headline', '').upper())
        self.assertTrue(all(r.get('simulated') is True for r in s['results']))
        readings = [json.loads(x) for x in (g.out / 'guide-readings.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertTrue(readings and all(r['verification'] == 'SIMULATED' for r in readings))
        answers = [json.loads(x) for x in (g.out / 'guide-answers.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertTrue(answers and all(a.get('simulated') is True for a in answers))
        self.assertIn('SIMULATED', (g.last or {}).get('words', '').upper())

    def test_restart_keeps_the_demo_simulated(self):
        g = self.run_demo(); g.restart()
        self.assertIs(g.state().get('simulated'), True)

    def test_saved_real_board_guide_is_not_labelled_simulated(self):
        g = GuideSession(self.tmp.name, SavedGuideProvider(FIXTURE), demo_photo=png(1200, 800))
        self.assertIs(g.state().get('simulated'), False)


class ReconfirmEveryAttemptTests(unittest.TestCase):
    """Owner decision 2026-12-16: the two check-1 points are looked at and confirmed again before every attempt."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def finish(self, g):
        g.submit(DISCHARGE_ID, '0.3')
        while g.status == 'READING':
            cur = g.state()['current']
            if cur['kind'] == 'continuity': g.submit(cur['id'], '0.4', beep='yes')
            elif cur['kind'] == 'diode': g.submit(cur['id'], '.550')
            else: g.submit(cur['id'], None, None, overload=True)

    def test_do_the_checks_again_needs_a_new_yes_for_check_1(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin(); self.finish(g)
        g.restart()
        self.assertEqual(g.capacitor['decision'], 'PENDING')
        self.assertNotEqual(g.state()['status'], 'READING')
        with self.assertRaises(Rejected): g.submit(DISCHARGE_ID, '0.3')
        self.assertTrue(all(p['decision'] == 'CONFIRMED' for p in g.proposals.values()))  # other checks keep their Yes
        with self.assertRaises(Rejected): g.begin()  # nothing starts until check 1's points get a new Yes
        g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin()
        s = g.state()
        self.assertEqual((s['attempt'], s['current']['id']), (2, DISCHARGE_ID))
        self.assertEqual([a['attempt'] for a in s['attempts']], [1, 2])  # attempt history is kept

    def test_start_over_mid_attempt_needs_a_new_yes_too(self):
        g = demo(self.tmp.name); confirm_all(g); g.begin(); g.submit(DISCHARGE_ID, '0.3')
        g.restart()
        self.assertEqual(g.capacitor['decision'], 'PENDING')
        with self.assertRaises(Rejected): g.submit('fuse', '0.3', beep='yes')


class CheckOneLookTests(unittest.TestCase):
    """Check 1 under 5 V is shown as a caution, never as a green pass."""

    def test_check_1_tone_is_caution_or_stop_never_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = demo(tmp); confirm_all(g); g.begin()
            g.submit(DISCHARGE_ID, '48')
            self.assertEqual((g.state()['results'][0].get('tone'), (g.last or {}).get('tone')), ('stop', 'stop'))
            g.submit(DISCHARGE_ID, '0.3')
            s = g.state()
            self.assertEqual((s['results'][0].get('tone'), s['last'].get('tone')), ('caution', 'caution'))
            self.assertEqual(s['results'][1].get('tone'), None)  # the fuse is still waiting
            g.submit('fuse', '0.4', beep='yes')
            self.assertEqual(g.state()['results'][1].get('tone'), 'ok')


BANNED = re.compile(r"\bsafe\b|\bsafely\b|\bsafe to touch\b|\bproves?\b|\bproven\b|\bproof\b|\bempty\b|\bharmless\b|"
                    r"\bno charge\b|\bok to touch\b|\byou can go on\b|\bcleared\b|\bdischarged\b", re.I)
# Exact phrases that may contain a banned word. Each says the opposite of clearance, or is not about the board.
ALLOWED = ('does not prove the board is safe', 'not safe', 'unsafe', 'The recording is empty',
           'Photo exceeds the 20 MiB import limit or is empty', 'Empty instrument identity',
           # session_engine.state(), used by the other workstation page: it says a skipped test is NOT assumed safe
           'prevents dependent tests from being assumed safe')


def banned_hits(text, where):
    for phrase in ALLOWED:
        text = re.sub(re.escape(phrase), ' ', text, flags=re.I)
    return [f'{where}: {m.group(0)!r} in ...{text[max(0, m.start() - 40):m.end() + 40]!r}...' for m in BANNED.finditer(text)]


def python_strings(path):
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
    return out


def json_strings(obj):
    if isinstance(obj, str): yield obj
    elif isinstance(obj, dict):
        for v in obj.values(): yield from json_strings(v)
    elif isinstance(obj, list):
        for v in obj: yield from json_strings(v)


class WordingTests(unittest.TestCase):
    """F3 and item 4: no text claims the board is electrically clear."""

    def test_no_clearance_words_in_source_text(self):
        hits = []
        # every module whose strings (including Rejected errors) can reach the guide page or its files
        for name in ('probe_guide.py', 'guide_app.py', 'demo_board.py', 'photos.py', 'session_engine.py', 'workstation.py', 'planning.py', 'learning.py'):
            for s in python_strings(HERE / name): hits += banned_hits(s, name)
        html = (HERE / 'visual/guide.html').read_text(encoding='utf-8')
        hits += banned_hits(re.sub(r'<style>.*?</style>', '', html, flags=re.S), 'guide.html')
        js = (HERE / 'visual/guide.js').read_text(encoding='utf-8')
        for m in re.finditer(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`", js):
            hits += banned_hits(m.group(0), 'guide.js')
        for f in (HERE / 'guide_fixtures').glob('*.json'):
            for s in json_strings(json.loads(f.read_text(encoding='utf-8'))): hits += banned_hits(s, f.name)
        self.assertEqual(hits, [])

    def test_no_clearance_words_in_a_whole_demo_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = demo(tmp); confirm_all(g); g.begin()
            texts = [json.dumps(g.state(), ensure_ascii=False)]
            g.submit(DISCHARGE_ID, '0.3'); texts.append(json.dumps(g.state(), ensure_ascii=False))
            while g.status == 'READING':
                cur = g.state()['current']
                if cur['kind'] == 'continuity': g.submit(cur['id'], '0.4', beep='yes')
                elif cur['kind'] == 'diode': g.submit(cur['id'], '.550')
                else: g.submit(cur['id'], None, None, overload=True)
                texts.append(json.dumps(g.state(), ensure_ascii=False))
            for f in Path(tmp).glob('*.jsonl'): texts.append(f.read_text(encoding='utf-8'))
            hits = [h for t in texts for h in banned_hits(t, 'demo run')]
            self.assertEqual(hits, [])

    def test_stored_charge_pass_says_what_was_measured_and_that_it_proves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = demo(tmp); confirm_all(g); g.begin(); g.submit(DISCHARGE_ID, '0.3')
            words = g.last['words']
            self.assertIn('0.3 V DC between the two points you marked', words)
            self.assertIn('does not prove the board is safe', words)
            self.assertIn('Keep your fingers off the metal', words)

    def test_provider_text_claiming_clearance_is_dropped(self):
        data = json.loads(FIXTURE.read_text(encoding='utf-8'))
        data['checks'][0]['if_pass'] = 'The board is safe to touch now.'
        with tempfile.TemporaryDirectory() as tmp:
            g = demo(tmp, FakeProvider(fixture_with(checks=data['checks'])))
            self.assertNotIn(data['checks'][0]['id'], g.proposals)


class DirectRequestTests(unittest.TestCase):
    """The same gates through the local page's /action endpoint, with no help from the page's buttons."""

    def setUp(self):
        from guide_app import make_server, demo_guide
        self.tmp = tempfile.TemporaryDirectory(); self.guide = demo_guide(self.tmp.name)
        self.server = make_server(self.guide, 0); self.t = threading.Thread(target=self.server.serve_forever, daemon=True); self.t.start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'
        with urllib.request.urlopen(self.base) as r: html = r.read().decode()
        self.token = html.split('name="session-token" content="')[1].split('"')[0]

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.t.join(); self.tmp.cleanup()

    def post(self, body):
        req = urllib.request.Request(self.base + '/action', data=json.dumps(body).encode(), method='POST',
                                     headers={'Content-Type': 'application/json', 'X-Session-Token': self.token, 'Origin': self.base})
        try:
            with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            data = e.read(); e.close(); return e.code, json.loads(data)

    def ready(self):
        self.post({'action': 'safety_ack'}); self.post({'action': 'use_demo_photo'})
        self.post({'action': 'consent', 'photo_sha256': self.guide.photo_sha256}); self.post({'action': 'propose'})
        for k in list(self.guide.proposals): self.post({'action': 'decide', 'check_id': k, 'decision': 'CONFIRMED'})

    def test_identical_markers_by_direct_request(self):
        self.ready()
        self.post({'action': 'move', 'check_id': DISCHARGE_ID, 'which': 'red', 'x': .3, 'y': .3})
        self.post({'action': 'move', 'check_id': DISCHARGE_ID, 'which': 'black', 'x': .3, 'y': .3})
        code, _ = self.post({'action': 'decide', 'check_id': DISCHARGE_ID, 'decision': 'CONFIRMED'})
        self.assertEqual(code, 409)
        code, state = self.post({'action': 'begin'})
        self.assertEqual(code, 409); self.assertNotEqual(state['status'], 'READING')

    def test_no_capacitor_and_a_reassuring_reading_by_direct_request(self):
        self.ready()
        self.post({'action': 'no_capacitor', 'value': True})
        code, state = self.post({'action': 'begin'})
        self.assertEqual(code, 409)  # the claim alone starts nothing: check 1 needs two points
        self.post({'action': 'move', 'check_id': DISCHARGE_ID, 'which': 'red', 'x': .05, 'y': .45})
        self.post({'action': 'move', 'check_id': DISCHARGE_ID, 'which': 'black', 'x': .05, 'y': .6})
        self.post({'action': 'decide', 'check_id': DISCHARGE_ID, 'decision': 'CONFIRMED'})
        code, state = self.post({'action': 'begin'})
        self.assertEqual((code, state['current']['id']), (200, DISCHARGE_ID))
        for body in ({'action': 'reading', 'step_id': 'fuse', 'text': '0.2'}, {'action': 'retype', 'step_id': 'fuse'},
                     {'action': 'skip', 'step_id': 'fuse'}, {'action': 'skip', 'step_id': DISCHARGE_ID},
                     {'action': 'reading', 'step_id': DISCHARGE_ID, 'text': ''}, {'action': 'reading', 'step_id': DISCHARGE_ID, 'text': 'ok'},
                     {'action': 'reading', 'step_id': DISCHARGE_ID, 'text': '300', 'unit': 'MV'}):
            code, state = self.post(body)
            self.assertEqual(code, 409, body); self.assertEqual(state['current']['id'], DISCHARGE_ID, body)
        self.assertFalse(any(r['ok'] for r in state['results']))

    def test_do_the_checks_again_by_direct_request_needs_a_new_yes(self):
        self.ready(); self.post({'action': 'decide', 'check_id': DISCHARGE_ID, 'decision': 'CONFIRMED'})
        self.assertEqual(self.post({'action': 'begin'})[0], 200)
        self.post({'action': 'reading', 'step_id': DISCHARGE_ID, 'text': '0.3'})
        code, state = self.post({'action': 'restart'})
        self.assertEqual(code, 200); self.assertEqual(state['capacitor']['decision'], 'PENDING')
        code, state = self.post({'action': 'reading', 'step_id': DISCHARGE_ID, 'text': '0.3'})
        self.assertEqual(code, 409)
        code, state = self.post({'action': 'begin'})
        self.assertEqual(code, 409)
        self.post({'action': 'decide', 'check_id': DISCHARGE_ID, 'decision': 'CONFIRMED'})
        code, state = self.post({'action': 'begin'})
        self.assertEqual((code, state['attempt'], state['current']['id']), (200, 2, DISCHARGE_ID))

    def test_saved_guide_for_another_photo_does_not_start_by_itself(self):
        from guide_app import make_server
        with tempfile.TemporaryDirectory() as tmp:
            guide = GuideSession(tmp, SavedGuideProvider(FIXTURE), demo_photo=draw_charger_board())
            server = make_server(guide, 0); t = threading.Thread(target=server.serve_forever, daemon=True); t.start()
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                with urllib.request.urlopen(base) as r: token = r.read().decode().split('name="session-token" content="')[1].split('"')[0]
                def post(path, data, ctype):
                    req = urllib.request.Request(base + path, data=data, method='POST',
                                                 headers={'Content-Type': ctype, 'X-Session-Token': token, 'Origin': base})
                    try:
                        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
                    except urllib.error.HTTPError as e:
                        d = e.read(); e.close(); return e.code, json.loads(d)
                post('/action', json.dumps({'action': 'safety_ack'}).encode(), 'application/json')
                post('/photo', png(1200, 800, (5, 50, 5)), 'image/png')  # NOT the photo the guide was made for
                post('/action', json.dumps({'action': 'consent', 'photo_sha256': guide.photo_sha256}).encode(), 'application/json')
                code, state = post('/action', json.dumps({'action': 'propose'}).encode(), 'application/json')
                self.assertNotEqual(state['status'], 'READING')
                self.assertNotEqual(state['capacitor']['decision'], 'CONFIRMED')
            finally:
                server.shutdown(); server.server_close(); t.join()


if __name__ == '__main__':
    unittest.main()
