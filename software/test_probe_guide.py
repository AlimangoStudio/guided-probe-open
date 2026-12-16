"""Photo to probe guide (manual mode): validator, consent, typed readings, OpenAI adapter offline."""
from pathlib import Path
from io import BytesIO
from dataclasses import replace
import copy, json, os, tempfile, threading, unittest, urllib.request, urllib.error
from unittest import mock

from PIL import Image
from workstation import Rejected, ProbePlan, Point, Reading, record_measurement, overlay_svg
from probe_guide import (GuideSession, FakeProvider, OpenAIProvider, PoweredCheck, validate_check, validate_response,
                         RESPONSE_SCHEMA, PROMPT, suspect_words, POSITIONS, meter_position, knob_words, look_alike_warning, lcd_example, meter_words, POSITION_UNIT, display_unit_rule, unit_fixed, readings_differ, DISPLAY_STEP, OPENAI_DEFAULT_MODEL, OPENAI_URL, DISCHARGE_ID, provider_image)
from demo_board import draw_charger_board

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / 'guide_fixtures/demo_charger_checks.json'
OPENAI_EXAMPLE = HERE / 'guide_fixtures/openai_response_example.json'


def good():
    return copy.deepcopy(json.loads(FIXTURE.read_text(encoding='utf-8'))['checks'][0])


def other_photo():
    out = BytesIO(); Image.new('RGB', (320, 200), (90, 30, 30)).save(out, format='PNG'); return out.getvalue()


EXPECTED_IDS = ['off', 'vac600', 'vac200', 'hfe', 'bat', 'adc2m', 'adc20m', 'adc200m', 'a10', 'diode', 'ohm200', 'ohm2k', 'ohm20k',
                'ohm200k', 'ohm2m', 'vdc200m', 'vdc2', 'vdc20', 'vdc200', 'vdc600']  # same list as KNOB in visual/guide.js


class MeterPositionTests(unittest.TestCase):
    def test_the_starter_face_has_twenty_positions_in_clockwise_order(self):
        self.assertEqual(list(POSITIONS), EXPECTED_IDS)

    def test_position_rule_per_check_kind(self):
        self.assertEqual(meter_position('dc_volts'), 'vdc600')
        self.assertEqual(meter_position('continuity'), 'diode')
        self.assertEqual(meter_position('diode'), 'diode')
        # smallest range >= 10 x the minimum pass value, capped at 2M
        self.assertEqual(meter_position('resistance', expected_min=0), 'ohm200')
        self.assertEqual(meter_position('resistance', expected_min=15), 'ohm200')
        self.assertEqual(meter_position('resistance', expected_min=100), 'ohm2k')
        self.assertEqual(meter_position('resistance', expected_min=4700), 'ohm200k')
        self.assertEqual(meter_position('resistance', expected_min=9e6), 'ohm2m')
        # a "should be high" check never goes below 200k
        self.assertEqual(meter_position('resistance', expected_min=100, ol_is_pass=True), 'ohm200k')
        self.assertEqual(meter_position('resistance', expected_min=0, ol_is_pass=True), 'ohm200k')
        self.assertEqual(meter_position('resistance', expected_min=50000, ol_is_pass=True), 'ohm2m')
        with self.assertRaises(ValueError): meter_position('amps')

    def test_every_instruction_carries_group_symbol_and_colour(self):
        for pos, (name, group, colour) in POSITIONS.items():
            words = knob_words(pos)
            self.assertIn(f'Turn the knob to {name}', words)
            self.assertIn(f'{colour} {group} group', words)

    def test_look_alike_positions_get_the_warning(self):
        self.assertEqual(look_alike_warning('vdc200'), 'Not the 200 on the V~ or Ω side.')
        self.assertIn('V⎓', look_alike_warning('vac600')); self.assertIn('Ω', look_alike_warning('vac200'))
        self.assertIn('A⎓', look_alike_warning('vdc200m'))
        for pos in POSITIONS:
            same = [p for p, (n, g, _c) in POSITIONS.items() if p != pos and len(n.split(' ')) > 1 and n.split(' ')[-1] == POSITIONS[pos][0].split(' ')[-1]
                    and g != POSITIONS[pos][1]]
            self.assertEqual(bool(look_alike_warning(pos)), bool(same) and len(POSITIONS[pos][0].split(' ')) > 1, pos)
        self.assertEqual(look_alike_warning('ohm2k'), ''); self.assertEqual(look_alike_warning('diode'), '')

    def test_words_say_over_limit_is_a_single_one(self):
        self.assertIn('single 1 at the left', meter_words('diode')['screen'])
        self.assertIn('COM', meter_words('diode')['black_socket']); self.assertIn('VΩmA', meter_words('diode')['red_socket'])
        self.assertIn('Different meter? Use the same setting: DC volts, 600 V range or higher', meter_words('dc_volts')['other_meter'])

    def test_every_step_sent_to_the_page_has_a_valid_position_and_matching_words(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        g = GuideSession(tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        g.acknowledge_safety(); g.import_photo(g.demo_photo, 'demo.png'); g.give_consent(g.photo_sha256); g.propose()
        steps = [c.public() for c in (p['check'] for p in g.proposals.values())]
        for key in list(g.proposals): g.decide(key, 'CONFIRMED')
        g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin()
        cur = g.state()['current']; self.assertEqual(cur['id'], DISCHARGE_ID); steps.append(cur)
        self.assertEqual(cur['meter_position'], 'vdc600'); self.assertEqual(cur['lcd'], {'text': '0.00', 'align': 'right'})
        for st in steps:
            self.assertIn(st['meter_position'], POSITIONS)
            name, group, colour = POSITIONS[st['meter_position']]
            self.assertEqual(st['tile'], {'text': name, 'group': group, 'colour': colour})
            self.assertTrue(st['meter_guide']['dial'].startswith(f'Turn the knob to {name}'))
            self.assertIn(st['lcd']['align'], ('left', 'right')); self.assertTrue(st['lcd']['text'])
        kinds = {s['kind']: s['meter_position'] for s in steps if s['kind'] != 'resistance'}
        self.assertEqual(kinds['continuity'], 'diode')

    def test_screen_examples(self):
        c = validate_check(good())
        self.assertEqual(lcd_example(None, 'vdc600'), ('0.00', 'right'))
        self.assertEqual(lcd_example(c, 'diode')[1], 'right')


class NumberedChecksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.g = GuideSession(self.tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        self.g.acknowledge_safety(); self.g.import_photo(self.g.demo_photo, 'demo.png'); self.g.give_consent(self.g.photo_sha256); self.g.propose()
        for key in list(self.g.proposals): self.g.decide(key, 'CONFIRMED')
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()

    def test_numbers_come_from_the_server_and_stay_stable(self):
        s = self.g.state()
        self.assertEqual([r['id'] for r in s['results']], [DISCHARGE_ID, 'fuse', 'bridge', 'bulk-cap', 'switch', 'output'])
        self.assertEqual([r['n'] for r in s['results']], [1, 2, 3, 4, 5, 6])
        self.assertEqual((s['current']['n'], s['current']['total']), (1, 6))
        self.g.submit(DISCHARGE_ID, '0.02', 'V')
        self.assertEqual((self.g.state()['current']['id'], self.g.state()['current']['n']), ('fuse', 2))
        self.g.skip('fuse'); self.assertEqual(self.g.state()['current']['n'], 3)
        self.assertEqual([r['n'] for r in self.g.state()['results']], [1, 2, 3, 4, 5, 6])  # skipping renumbers nothing

    def test_results_list_is_ordered_and_fills_in(self):
        self.g.submit(DISCHARGE_ID, '0.02', 'V'); self.g.submit('fuse', '0.3', 'OHM', beep='yes'); self.g.submit('bridge', None, None, overload=True)
        rows = {r['id']: r for r in self.g.state()['results']}
        self.assertEqual((rows[DISCHARGE_ID]['status'], rows[DISCHARGE_ID]['ok'], rows[DISCHARGE_ID]['unit']), ('done', True, 'V'))
        self.assertIsNone(rows['fuse']['value']); self.assertEqual((rows['fuse']['beep'], rows['fuse']['shown'], rows['fuse']['source']), (True, 'beep', 'TYPED_BY_USER'))
        self.assertTrue(rows['bridge']['overload']); self.assertIs(rows['bridge']['ok'], False); self.assertTrue(rows['bridge']['words'])
        self.assertEqual((rows['bulk-cap']['status'], rows['bulk-cap']['value'], rows['bulk-cap']['ok']), ('current', None, None))
        self.assertEqual(rows['output']['status'], 'waiting')
        self.assertEqual(set(rows['fuse']), {'n', 'id', 'title', 'value', 'unit', 'overload', 'ok', 'source', 'words', 'status', 'suspect', 'shown', 'typed', 'display_unit', 'beep', 'lone_one', 'unit_source', 'differs', 'verdict_differs', 'same_as_last', 'simulated', 'tone'})

    def test_skipped_row_and_failed_capacitor_do_not_advance(self):
        self.g.submit(DISCHARGE_ID, '12', 'V')
        s = self.g.state(); self.assertEqual(s['current']['id'], DISCHARGE_ID)
        self.assertEqual((s['results'][0]['status'], s['results'][0]['ok']), ('current', False))
        self.assertEqual((s['last']['n'], s['last']['ok']), (1, False))
        self.g.submit(DISCHARGE_ID, '0.1', 'V'); self.g.skip('fuse')
        s = self.g.state(); self.assertEqual(s['results'][1]['status'], 'skipped'); self.assertEqual(s['last'], {'n': 2, 'id': 'fuse', 'ok': None, 'words': 'SIMULATED: Skipped.', 'tone': None})

    def test_last_result_carries_the_banner_words(self):
        self.assertIsNone(self.g.state()['last'])
        self.g.submit(DISCHARGE_ID, '0.02', 'V'); self.g.submit('fuse', '0.3', 'OHM', beep='yes')
        last = self.g.state()['last']; self.assertEqual((last['n'], last['ok']), (2, True)); self.assertIn('fuse', last['words'])

    def test_points_on_the_same_spot_share_one_marker_label(self):
        ov = self.g.state()['overview']; labels = {m['label']: m for m in ov}
        self.assertIn('1+4 RED', labels); self.assertIn('1+4 BLACK', labels)  # the capacitor check and the "capacitor shorted" check share pads
        self.assertEqual(labels['1+4 RED']['numbers'], [1, 4]); self.assertEqual(len(labels['1+4 RED']['titles']), 2)
        self.assertEqual(len(ov), 12 - 2)  # 6 checks x 2 points, minus the two merged pairs
        self.assertEqual(labels['1+4 RED']['state'], 'current')
        self.g.submit(DISCHARGE_ID, '0.02', 'V'); self.g.submit('fuse', '0.3', 'OHM', beep='yes'); self.g.submit('bridge', '0.55', 'V')
        st = {m['label']: m['state'] for m in self.g.state()['overview']}
        self.assertEqual((st['2 RED'], st['3 BLACK'], st['4 RED'] if '4 RED' in st else st['1+4 RED'], st['5 RED']), ('ok', 'ok', 'current', 'waiting'))
        self.g.submit('bulk-cap', None, None, overload=True); self.g.submit('switch', '0.2', 'OHM')
        self.assertEqual({m['label']: m['state'] for m in self.g.state()['overview']}['5 RED'], 'bad')


class PartMarkerTests(unittest.TestCase):
    def test_part_marker_is_validated_like_the_other_markers(self):
        c = good(); self.assertEqual(validate_check(c).part_marker.label, c['part_marker']['label'])
        c = good(); c['part_marker'] = None; self.assertIsNone(validate_check(c).part_marker)
        cases = {'x out of range': lambda c: c['part_marker'].__setitem__('x', 1.2), 'y negative': lambda c: c['part_marker'].__setitem__('y', -0.1),
                 'nan': lambda c: c['part_marker'].__setitem__('x', float('nan')), 'missing label': lambda c: c['part_marker'].pop('label'),
                 'extra key': lambda c: c['part_marker'].__setitem__('z', 1), 'long label': lambda c: c['part_marker'].__setitem__('label', 'x' * 200),
                 'multi-line label': lambda c: c['part_marker'].__setitem__('label', 'a\nb'), 'not an object': lambda c: c.__setitem__('part_marker', 'fuse')}
        for name, mutate in cases.items():
            c = good(); mutate(c)
            with self.assertRaises(Rejected, msg=name): validate_check(c)
        c = good(); c['part_marker']['label'] = 'mains input fuse'
        with self.assertRaises(PoweredCheck): validate_check(c)

    def test_the_key_is_required_with_no_backward_tolerance(self):
        c = good(); del c['part_marker']
        with self.assertRaises(Rejected): validate_check(c)

    def test_schema_and_prompt_ask_for_it(self):
        item = RESPONSE_SCHEMA['properties']['checks']['items']
        self.assertIn('part_marker', item['required']); self.assertIn('part_marker', item['properties'])
        self.assertEqual(item['properties']['part_marker']['anyOf'][0], {'type': 'null'})
        self.assertIn('part_marker', PROMPT); self.assertIn('or null if you cannot see', PROMPT)

    def test_fixture_markers_sit_on_the_drawn_parts(self):
        for c in validate_response(json.loads(FIXTURE.read_text(encoding='utf-8')))[0]:
            self.assertIsNotNone(c.part_marker, c.id)


class SuspectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.g = GuideSession(self.tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        self.g.acknowledge_safety(); self.g.import_photo(self.g.demo_photo, 'demo.png'); self.g.give_consent(self.g.photo_sha256); self.g.propose()
        for key in list(self.g.proposals): self.g.decide(key, 'CONFIRMED')
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin(); self.g.submit(DISCHARGE_ID, '0.1', 'V')

    def finish(self, bad):
        good_values = {'fuse': ('0.2', 'OHM'), 'bridge': ('0.55', 'V'), 'bulk-cap': ('900', 'KOHM'), 'switch': ('2', 'MOHM'), 'output': ('20', 'KOHM')}
        for key, (text, unit) in good_values.items():
            if key in bad: self.g.submit(key, None, None, overload=(key == 'bridge')) if key == 'bridge' else self.g.submit(key, '0.1', 'OHM')
            else: self.g.submit(key, text, unit, beep='yes')
        return self.g.state()

    def test_one_failed_check_gives_one_lettered_suspect_with_its_marker(self):
        s = self.finish({'bridge'})
        su = s['summary']['suspects']; self.assertEqual(len(su), 1)
        self.assertEqual((su[0]['letter'], su[0]['n'], su[0]['id'], su[0]['part']), ('A', 3, 'bridge', 'the bridge rectifier BD1'))
        self.assertEqual(su[0]['marker']['label'], 'bridge rectifier BD1'); self.assertEqual(su[0]['fallback_points'], [])
        self.assertEqual(s['summary']['pointer'], 'Check 3 failed. The part to look at is ringed on the photo.')
        self.assertEqual({r['id']: r['suspect'] for r in s['results']}['bridge'], 'A')
        self.assertIsNone({r['id']: r['suspect'] for r in s['results']}['fuse'])

    def test_several_failed_checks_are_ordered_by_check_number(self):
        s = self.finish({'switch', 'bridge'})
        su = s['summary']['suspects']; self.assertEqual([(x['letter'], x['n'], x['id']) for x in su], [('A', 3, 'bridge'), ('B', 5, 'switch')])
        self.assertEqual(s['summary']['pointer'], 'Checks 3 and 5 failed. The parts to look at are ringed on the photo, marked A, B.')
        self.assertEqual([f['letter'] for f in s['summary']['failed']], ['A', 'B'])
        self.assertEqual(suspect_words([{'n': 2, 'marker': {}, 'letter': 'A'}, {'n': 3, 'marker': {}, 'letter': 'B'}, {'n': 4, 'marker': {}, 'letter': 'C'}]).split(' failed')[0], 'Checks 2, 3 and 4')

    def test_a_failed_check_without_a_part_marker_falls_back_to_its_probe_points(self):
        c = self.g.proposals['bridge']['check']; self.g.proposals['bridge']['check'] = replace(c, part_marker=None)
        su = self.finish({'bridge'})['summary']['suspects'][0]
        self.assertIsNone(su['marker']); self.assertEqual([p['label'] for p in su['fallback_points']], ['~ leg of BD1', '+ leg of BD1'])
        self.assertIn('between the two ringed points', self.g.state()['summary']['pointer'])

    def test_all_pass_has_no_suspects(self):
        s = self.finish(set())
        self.assertEqual(s['summary']['suspects'], []); self.assertEqual(s['summary']['pointer'], '')
        self.assertTrue(all(r['suspect'] is None for r in s['results']))

    def test_manual_checks_have_no_part_marker(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        g = GuideSession(tmp.name, None, demo_photo=draw_charger_board()); g.acknowledge_safety(); g.import_photo(g.demo_photo, 'd.png')
        c = g.add_manual('continuity', {'x': .2, 'y': .3, 'label': 'a'}, {'x': .3, 'y': .3, 'label': 'b'}); self.assertIsNone(c.part_marker)


class UnitAndAmbiguityTests(unittest.TestCase):
    """The knob position fixes the unit; a bare 1 is asked about; a continuity check follows the beep."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.g = GuideSession(self.tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        self.g.acknowledge_safety(); self.g.import_photo(self.g.demo_photo, 'demo.png'); self.g.give_consent(self.g.photo_sha256); self.g.propose()
        for key in list(self.g.proposals): self.g.decide(key, 'CONFIRMED')
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin(); self.g.submit(DISCHARGE_ID, '0.1', 'V')
        self.g.submit('fuse', '0.3', beep='yes'); self.g.submit('bridge', '0.55')

    def rows(self): return {r['id']: r for r in self.g.state()['results']}

    def test_unit_table_matches_the_face(self):
        self.assertEqual(POSITION_UNIT['ohm200k'], 'KOHM'); self.assertEqual(POSITION_UNIT['vdc200m'], 'MV'); self.assertEqual(POSITION_UNIT['vdc600'], 'V')
        self.assertEqual(POSITION_UNIT['ohm200'], 'OHM'); self.assertEqual(POSITION_UNIT['ohm2m'], 'MOHM')
        self.assertTrue(set(POSITION_UNIT) <= set(POSITIONS)); self.assertNotIn('diode', POSITION_UNIT)  # diode/beep unit is not verified
        self.assertEqual(unit_fixed('resistance', 'ohm200k')['label'], 'kΩ'); self.assertIn('Ω 200k', unit_fixed('resistance', 'ohm200k')['because'])
        self.assertEqual(display_unit_rule('.550'), 'V'); self.assertEqual(display_unit_rule('550'), 'MV')

    def test_the_unit_comes_from_the_position_not_the_user(self):
        cur = self.g.state()['current']; self.assertEqual(cur['id'], 'bulk-cap')
        self.assertEqual(cur['meter_position'], 'ohm200k'); self.assertEqual(cur['unit_fixed']['unit'], 'KOHM')
        self.g.submit('bulk-cap', '62')  # no unit sent: 62 kΩ, which is over the 10 kΩ minimum, so a pass
        r = self.rows()['bulk-cap']
        self.assertEqual((r['value'], r['unit'], r['shown'], r['ok'], r['unit_source']), (62000.0, 'OHM', '62 kΩ', True, 'POSITION'))

    def test_the_old_wrong_unit_cannot_happen_without_the_user_choosing_it(self):
        self.g.submit('bulk-cap', '5')  # 5 kΩ on the 200k range: below the 10 kΩ minimum, a real short
        self.assertEqual((self.rows()['bulk-cap']['value'], self.rows()['bulk-cap']['ok']), (5000.0, False))

    def test_a_bare_1_asks_and_blocks_advance(self):
        for typed in ('1', '1.', '1 .', '-1', ' 1 '):
            self.assertIsNone(self.g.submit('bulk-cap', typed))
            q = self.g.state()['question']; self.assertEqual((q['kind'], q['step_id']), ('lone_one', 'bulk-cap'))
            self.assertEqual(self.g.state()['current']['id'], 'bulk-cap'); self.assertEqual(self.rows()['bulk-cap']['status'], 'current')
            with self.assertRaises(Rejected): self.g.submit('switch', '5')
            self.g.cancel_question(); self.assertIsNone(self.g.state()['question'])
        self.g.submit('bulk-cap', '1.00')  # other digits or a decimal: a real number, no question
        self.assertIsNone(self.g.state()['question']); self.assertEqual(self.g.state()['current']['id'], 'switch')
        self.assertEqual(self.rows()['bulk-cap']['value'], 1000.0)

    def test_lone_1_answered_over_the_limit_records_ol(self):
        self.g.submit('bulk-cap', '1'); self.g.answer('bulk-cap', 'lone_one', 'ol')
        r = self.rows()['bulk-cap']; self.assertEqual((r['overload'], r['shown'], r['ok'], r['lone_one']), (True, 'OL', True, 'ol'))  # OL is the pass for "not shorted"
        self.assertEqual(self.g.state()['current']['id'], 'switch'); self.assertIsNone(self.g.state()['question'])

    def test_lone_1_answered_as_the_number_one_records_one_in_the_position_unit(self):
        self.g.submit('bulk-cap', '1'); self.g.answer('bulk-cap', 'lone_one', 'one')
        r = self.rows()['bulk-cap']; self.assertEqual((r['value'], r['overload'], r['shown'], r['ok'], r['lone_one']), (1000.0, False, '1 kΩ', False, 'one'))

    def test_wrong_or_stray_answers_are_refused(self):
        with self.assertRaises(Rejected): self.g.answer('bulk-cap', 'lone_one', 'ol')  # nothing asked yet
        self.g.submit('bulk-cap', '1')
        with self.assertRaises(Rejected): self.g.answer('bulk-cap', 'beep', 'yes')
        with self.assertRaises(Rejected): self.g.answer('bulk-cap', 'lone_one', 'maybe')
        with self.assertRaises(Rejected): self.g.answer('switch', 'lone_one', 'ol')

    def test_skipping_clears_the_question(self):
        self.g.submit('bulk-cap', '1'); self.g.skip('bulk-cap'); self.assertIsNone(self.g.state()['question'])

    def test_continuity_follows_the_beep_and_records_both(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        g = GuideSession(tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        g.acknowledge_safety(); g.import_photo(g.demo_photo, 'd.png'); g.give_consent(g.photo_sha256); g.propose()
        for key in list(g.proposals): g.decide(key, 'CONFIRMED')
        g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin(); g.submit(DISCHARGE_ID, '0.1')
        self.assertIsNone(g.submit('fuse', '0.3')); q = g.state()['question']; self.assertEqual(q['kind'], 'beep')
        self.assertEqual(g.state()['current']['id'], 'fuse')  # no advance before the beep answer
        g.answer('fuse', 'beep', 'no')  # a small number but no beep: not connected
        r = {x['id']: x for x in g.state()['results']}['fuse']
        self.assertEqual((r['ok'], r['beep'], r['typed'], r['shown']), (False, False, '0.3', 'no beep'))
        self.assertEqual(g.state()['current']['id'], 'bridge')
        rows = [json.loads(x) for x in (Path(tmp.name) / 'guide-answers.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual([x['step'] for x in rows], [DISCHARGE_ID, 'fuse']); self.assertIs(rows[1]['beep'], False)

    def test_continuity_lone_1_then_no_beep_fails_and_beep_yes_with_a_number_passes(self):
        # continuity is not in this session's current step; rebuild a session where the fuse is first
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        g = GuideSession(tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        g.acknowledge_safety(); g.import_photo(g.demo_photo, 'd.png'); g.give_consent(g.photo_sha256); g.propose()
        for key in list(g.proposals): g.decide(key, 'CONFIRMED')
        g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin(); g.submit(DISCHARGE_ID, '0.1')
        g.submit('fuse', '1'); self.assertEqual(g.state()['question']['kind'], 'lone_one'); g.answer('fuse', 'lone_one', 'ol')
        self.assertEqual(g.state()['question']['kind'], 'beep'); g.answer('fuse', 'beep', 'no')
        r = {x['id']: x for x in g.state()['results']}['fuse']; self.assertEqual((r['ok'], r['shown'], r['overload']), (False, 'OL, no beep', True))

    def test_expected_ranges_still_judge_in_base_units(self):
        self.g.submit('bulk-cap', '900'); self.g.submit('switch', '2')  # 900 kΩ and 2 kΩ... on their own positions
        rows = self.rows(); self.assertEqual(rows['bulk-cap']['value'], 900000.0)
        self.assertEqual(rows['switch']['unit'], 'OHM')

    def test_diode_number_uses_the_decimal_point_rule(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        g = GuideSession(tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        g.acknowledge_safety(); g.import_photo(g.demo_photo, 'd.png'); g.give_consent(g.photo_sha256); g.propose()
        for key in list(g.proposals): g.decide(key, 'CONFIRMED')
        g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin(); g.submit(DISCHARGE_ID, '0.1'); g.submit('fuse', '0.3', beep='yes')
        g.submit('bridge', '550'); r = {x['id']: x for x in g.state()['results']}['bridge']
        self.assertEqual((r['display_unit'], r['unit_source'], r['ok'], r['shown']), ('MV', 'RULE', True, '550 mV'))


GOOD = {'fuse': ('0.3', 'yes'), 'bridge': ('0.55', None), 'bulk-cap': ('900', None), 'switch': ('2000', None), 'output': ('20', None)}


class AttemptTests(unittest.TestCase):
    """Do the checks again: same photo, guide and markers; the capacitor check again; attempts are kept and compared."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.g = GuideSession(self.tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        self.g.acknowledge_safety(); self.g.import_photo(self.g.demo_photo, 'demo.png'); self.g.give_consent(self.g.photo_sha256); self.g.propose()
        for key in list(self.g.proposals): self.g.decide(key, 'CONFIRMED')
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()

    def again(self):
        """Do the checks again: check 1's two points get a new Yes every attempt (owner decision 2026-12-16), then Start."""
        self.g.restart(); self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()

    def run_attempt(self, override=None):
        self.g.submit(DISCHARGE_ID, '0.02')
        for key, (text, beep) in GOOD.items():
            o = (override or {}).get(key)
            if o == 'OL': self.g.submit(key, None, None, overload=True, beep=beep)
            else: self.g.submit(key, o or text, beep=beep)

    def rows(self): return {r['id']: r for r in self.g.state()['results']}

    def test_readings_differ_rule(self):
        step = DISPLAY_STEP['ohm200k']
        n = lambda v: {'overload': False, 'value': v}; ol = {'overload': True, 'value': None}
        self.assertTrue(readings_differ(ol, n(5000.0), step)); self.assertFalse(readings_differ(ol, ol, step))
        self.assertTrue(readings_differ(n(5000.0), n(20000.0), step))
        self.assertFalse(readings_differ(n(5000.0), n(5800.0), step), 'under 25%')
        self.assertFalse(readings_differ(n(100.0), n(300.0), step), 'over 25% but within 5 display steps')

    def test_new_attempt_keeps_markers_and_numbers_and_needs_the_capacitor_again(self):
        before = {k: (p['check'].red, p['check'].black, p['decision']) for k, p in self.g.proposals.items()}
        cap = dict(self.g.capacitor); self.run_attempt()
        self.g.restart()
        self.assertEqual({k: (p['check'].red, p['check'].black, p['decision']) for k, p in self.g.proposals.items()}, before)
        self.assertEqual((self.g.capacitor['red'], self.g.capacitor['black'], self.g.capacitor['decision']), (cap['red'], cap['black'], 'PENDING'))
        self.assertEqual(self.g.state()['status'], 'CONFIRM')
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()
        self.assertEqual(self.g.capacitor, cap)
        s = self.g.state(); self.assertEqual(s['status'], 'READING'); self.assertEqual((s['current']['id'], s['current']['n']), (DISCHARGE_ID, 1))
        self.assertEqual([r['n'] for r in s['results']], [1, 2, 3, 4, 5, 6]); self.assertTrue(all(r['ok'] is None for r in s['results']))
        with self.assertRaises(Rejected): self.g.submit('fuse', '0.3', beep='yes')  # the capacitor check is done again, never skipped or copied
        with self.assertRaises(Rejected): self.g.skip(DISCHARGE_ID)
        self.assertEqual(s['attempt'], 2)

    def test_attempts_are_in_state_current_last(self):
        self.g.submit(DISCHARGE_ID, '0.02'); self.again()  # leaves attempt 1 unfinished
        self.run_attempt(); self.again()
        a = self.g.state()['attempts']
        self.assertEqual([(x['attempt'], x['finished']) for x in a], [(1, False), (2, True), (3, False)])
        self.assertEqual(a[1]['results'][1]['shown'], 'beep'); self.assertEqual(len(a[2]['results']), 6)
        self.assertEqual(set(a[1]['results'][0]), set(self.g.state()['results'][0]))  # same shape as state.results

    def test_attempt_number_is_on_every_record_on_disk(self):
        self.run_attempt(); self.again(); self.g.submit(DISCHARGE_ID, '0.02')
        rows = [json.loads(x) for x in (Path(self.tmp.name) / 'guide-readings.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual([r['execution']['attempt'] for r in rows], [1] * 6 + [2])
        side = [json.loads(x) for x in (Path(self.tmp.name) / 'guide-answers.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual([r['attempt'] for r in side], [1] * 6 + [2])

    def test_agreement_shows_same_as_last_time(self):
        self.run_attempt(); self.assertTrue(all(r['same_as_last'] is None for r in self.g.state()['results']))  # nothing to compare yet
        self.again(); self.run_attempt()
        rows = self.g.state()['results']
        self.assertTrue(all(r['same_as_last'] is True and not r['differs'] for r in rows))
        self.assertEqual(self.g.state()['summary']['attempt_line'], 'Attempt 2: 6 of 6 readings match attempt 1.')
        self.assertEqual(self.g.state()['summary']['differing'], [])

    def test_a_reading_that_changes_size_is_flagged_but_still_a_suspect_when_the_verdict_agrees(self):
        self.run_attempt({'bridge': 'OL'}); self.again(); self.run_attempt({'bridge': '5'})  # fail both times, but OL vs 5 mV... still fail
        r = self.rows()['bridge']
        self.assertTrue(r['differs']); self.assertFalse(r['verdict_differs']); self.assertIs(r['ok'], False)
        su = self.g.state()['summary']['suspects']; self.assertEqual([x['id'] for x in su], ['bridge'])

    def test_disagreeing_verdicts_flag_the_row_and_remove_the_suspect_ring(self):
        self.run_attempt(); self.again(); self.run_attempt({'bridge': 'OL'})  # passed, then failed
        r = self.rows()['bridge']; self.assertTrue(r['differs'] and r['verdict_differs']); self.assertIs(r['same_as_last'], False)
        m = self.g.state()['summary']
        self.assertEqual(m['suspects'], []); self.assertEqual([u['id'] for u in m['unsure']], ['bridge'])
        self.assertEqual([d['n'] for d in m['differing']], [3])
        self.assertIn('Not sure yet', m['headline']); self.assertIn('Not sure yet: check 3', m['pointer'])
        self.assertEqual(m['attempt_line'], 'Attempt 2: 5 of 6 readings match attempt 1.')
        self.assertIsNone(self.rows()['bridge']['suspect'])
        self.assertTrue(next(f for f in m['failed'] if f['id'] == 'bridge')['unsure'])

    def test_a_check_that_fails_every_time_is_a_confident_suspect(self):
        self.run_attempt({'bridge': 'OL'}); self.again(); self.run_attempt({'bridge': 'OL'})
        m = self.g.state()['summary']; self.assertEqual([s['id'] for s in m['suspects']], ['bridge']); self.assertEqual(m['unsure'], [])
        self.assertIs(self.rows()['bridge']['same_as_last'], True)

    def test_restart_needs_a_started_session(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        g = GuideSession(tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        with self.assertRaises(Rejected): g.restart()


WEBM = b'\x1a\x45\xdf\xa3' + b'\x00' * 2000


class CameraServerTests(unittest.TestCase):
    """Camera stills use the normal photo path with a recorded source; recordings are saved locally with a server-built name."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.g = GuideSession(self.tmp.name, FakeProvider(FIXTURE), demo_photo=draw_charger_board())
        self.g.acknowledge_safety()

    def started(self):
        self.g.import_photo(self.g.demo_photo, 'demo.png'); self.g.give_consent(self.g.photo_sha256); self.g.propose()
        for key in list(self.g.proposals): self.g.decide(key, 'CONFIRMED')
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()

    def test_a_camera_still_goes_through_the_same_import_with_its_source_recorded(self):
        png = self.g.demo_photo
        self.g.import_photo(png, 'camera.jpg', 'CAMERA_STILL')
        self.assertEqual(self.g.state()['photo']['source'], 'CAMERA_STILL'); self.assertEqual(self.g.manifest['capture_source'], 'CAMERA_STILL')
        saved = json.loads(next((Path(self.tmp.name) / 'photos').glob('*.json')).read_text(encoding='utf-8')); self.assertEqual(saved['capture_source'], 'CAMERA_STILL')
        self.g.import_photo(other_photo(), 'x.png'); self.assertEqual(self.g.state()['photo']['source'], 'FILE_UPLOAD')
        with self.assertRaises(Rejected): self.g.import_photo(png, 'x.png', 'TELEPATHY')
        with self.assertRaises(Rejected): self.g.import_photo(b'not an image', 'camera.jpg', 'CAMERA_STILL')  # same validation as a picked file

    def test_a_recording_is_named_with_attempt_and_check_and_listed(self):
        from io import BytesIO
        self.started()
        v = self.g.save_recording(BytesIO(WEBM), len(WEBM), 34.4, 'video/webm', 2)
        self.assertEqual((v['file'], v['seconds'], v['attempt'], v['check'], v['n']), ('video-01-attempt1-check2-simulated.webm', 34, 1, 2, 1))  # the demo board is simulated
        self.assertEqual((Path(self.tmp.name) / 'videos' / v['file']).read_bytes(), WEBM)
        self.g.restart(); self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()
        v2 = self.g.save_recording(BytesIO(b'\x00\x00\x00\x18ftypmp42' + b'\x00' * 50), 62, 3, 'video/mp4;codecs=avc1'.split(';')[0], None)
        self.assertEqual(v2['file'], 'video-02-attempt2-result-simulated.mp4')
        self.assertEqual([x['file'] for x in self.g.state()['videos']], [v['file'], v2['file']])
        self.assertEqual(self.g.state()['max_recording_mb'], 200)
        self.assertEqual([p.name for p in (Path(self.tmp.name) / 'videos').iterdir() if p.suffix == '.part'], [])

    def test_the_size_cap_is_enforced_with_a_clear_message(self):
        from io import BytesIO
        self.started()
        with mock.patch('probe_guide.MAX_RECORDING_BYTES', 1000):
            with self.assertRaisesRegex(Rejected, 'bigger than'): self.g.save_recording(BytesIO(WEBM), len(WEBM), 5, 'video/webm', 1)
        self.assertEqual(self.g.state()['videos'], [])
        self.assertFalse(any((Path(self.tmp.name) / 'videos').glob('*'))) if (Path(self.tmp.name) / 'videos').exists() else None

    def test_nothing_from_the_client_reaches_the_path_and_bad_input_is_refused(self):
        from io import BytesIO
        self.started()
        for kw in ({'mime': 'video/../../x'}, {'mime': 'text/html'}, {'check_n': 99}, {'check_n': '../x'}, {'seconds': -1}, {'seconds': 'ten'}):
            args = {'seconds': 5, 'mime': 'video/webm', 'check_n': 1} | kw
            with self.assertRaises(Rejected, msg=str(kw)): self.g.save_recording(BytesIO(WEBM), len(WEBM), args['seconds'], args['mime'], args['check_n'])
        with self.assertRaises(Rejected): self.g.save_recording(BytesIO(b'GIF89a' + b'\x00' * 100), 106, 5, 'video/webm', 1)  # not a video
        with self.assertRaises(Rejected): self.g.save_recording(BytesIO(WEBM[:100]), len(WEBM), 5, 'video/webm', 1)  # cut short
        with self.assertRaises(Rejected): self.g.save_recording(BytesIO(b''), 0, 5, 'video/webm', 1)
        names = [p.name for p in (Path(self.tmp.name) / 'videos').iterdir()] if (Path(self.tmp.name) / 'videos').exists() else []
        self.assertEqual(names, [])  # nothing was left behind, and nothing outside the folder
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).parent.glob('video-*')), [])

    def test_recording_needs_a_started_session(self):
        from io import BytesIO
        with self.assertRaises(Rejected): self.g.save_recording(BytesIO(WEBM), len(WEBM), 5, 'video/webm', 1)

    def test_the_http_route_saves_and_refuses_over_the_cap(self):
        from guide_app import make_server, demo_guide
        guide = demo_guide(self.tmp.name + '/h'); guide.acknowledge_safety(); guide.import_photo(guide.demo_photo, 'd.png')
        guide.give_consent(guide.photo_sha256); guide.propose()
        for key in list(guide.proposals): guide.decide(key, 'CONFIRMED')
        guide.decide(DISCHARGE_ID, 'CONFIRMED'); guide.begin()
        server = make_server(guide, 0); th = threading.Thread(target=server.serve_forever, daemon=True); th.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), th.join()))
        base = f'http://127.0.0.1:{server.server_port}'
        with urllib.request.urlopen(base) as r: token = r.read().decode().split('name="session-token" content="')[1].split('"')[0]
        def post(body, ctype='video/webm;codecs=vp8', check='1'):
            req = urllib.request.Request(base + '/recording', data=body, method='POST', headers={'Content-Type': ctype, 'X-Session-Token': token,
                                         'Origin': base, 'X-Duration': '12.6', 'X-Check': check})
            try:
                with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                d = e.read(); e.close(); return e.code, json.loads(d)
        code, state = post(WEBM); self.assertEqual(code, 200); self.assertEqual(state['videos'][0]['file'], 'video-01-attempt1-check1-simulated.webm'); self.assertEqual(state['videos'][0]['seconds'], 12)
        with mock.patch('probe_guide.MAX_RECORDING_BYTES', 500):
            code, state = post(WEBM); self.assertEqual(code, 409); self.assertIn('bigger than', state['error'])
        code, _ = post(WEBM, ctype='text/plain'); self.assertEqual(code, 409)
        req = urllib.request.Request(base + '/recording', data=WEBM, method='POST', headers={'Content-Type': 'video/webm', 'Origin': base, 'X-Session-Token': 'wrong'})
        with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(req)
        self.assertEqual(cm.exception.code, 403); cm.exception.close()


class ValidatorTests(unittest.TestCase):
    def test_fixture_is_valid(self):
        checks, dropped, cap = validate_response(json.loads(FIXTURE.read_text(encoding='utf-8')))
        self.assertEqual(len(checks), 5); self.assertEqual(dropped, []); self.assertIsNotNone(cap)

    def test_rejects_each_bad_case(self):
        cases = {
            'x out of range': lambda c: c['red'].__setitem__('x', 1.2),
            'y negative': lambda c: c['black'].__setitem__('y', -0.1),
            'nan coordinate': lambda c: c['red'].__setitem__('x', float('nan')),
            'unknown unit': lambda c: c['expected'].__setitem__('unit', 'AMP'),
            'unit wrong for kind': lambda c: c['expected'].__setitem__('unit', 'V'),
            'missing field': lambda c: c.pop('why'),
            'missing expected key': lambda c: c['expected'].pop('ol_is_pass'),
            'extra field': lambda c: c.__setitem__('note', 'x'),
            'confidence above 1': lambda c: c.__setitem__('confidence', 1.5),
            'two sentences': lambda c: c.__setitem__('why', 'Measure this. It shows something useful.'),
            'wrong socket': lambda c: c['meter_setup'].__setitem__('red_socket', '10A'),
            'reversed range': lambda c: c['expected'].update(min=10, max=1),
            'same spot': lambda c: c.__setitem__('black', dict(c['red'])),
        }
        for name, mutate in cases.items():
            with self.subTest(name):
                c = good(); mutate(c)
                with self.assertRaises(Rejected): validate_check(c)

    def test_powered_or_mains_suggestions_are_powered_checks(self):
        for name, mutate in {
            'power_state': lambda c: c.__setitem__('power_state', 'powered'),
            'plug in text': lambda c: c.__setitem__('if_pass', 'Now plug it in and check again.'),
            'mains text': lambda c: c.__setitem__('title', 'Check the mains input'),
            'voltage dial': lambda c: c['meter_setup'].__setitem__('dial', 'dc_volts'),
        }.items():
            with self.subTest(name):
                c = good(); mutate(c)
                with self.assertRaises(PoweredCheck): validate_check(c)

    def test_more_than_five_checks_rejected(self):
        rows = []
        for i in range(6):
            c = good(); c['id'] = f'c{i}'; rows.append(c)
        with self.assertRaises(Rejected): validate_response({'checks': rows, 'bulk_capacitor': None})
        checks, _, _ = validate_response({'checks': rows[:5], 'bulk_capacitor': None})
        self.assertEqual(len(checks), 5)

    def test_powered_suggestion_is_dropped_others_kept(self):
        bad = good(); bad['id'] = 'live'; bad['power_state'] = 'powered'
        checks, dropped, _ = validate_response({'checks': [good(), bad], 'bulk_capacitor': None})
        self.assertEqual([c.id for c in checks], ['fuse'])
        self.assertEqual(dropped[0]['id'], 'live'); self.assertEqual(dropped[0]['reason'], 'POWERED_OR_MAINS')


class TypedRecordTests(unittest.TestCase):
    def plan(self):
        return ProbePlan('PHOTO/x', 'a' * 64, Point(.1, .1, 'e', True), Point(.2, .2, 'e', True), 'RES', 100, 1e8, 'OHM')

    def test_ol_follows_the_check_rule_and_carries_no_number(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'r.jsonl'; p = self.plan()
            r = Reading(1, p.target, 'RES', None, 'OHM', 1.0, status='OVERLOAD', contact='USER_REPORTED')
            self.assertEqual(record_measurement(path, p, [r], None, source='TYPED_BY_USER', overload_within=True)['interpretation'], 'WITHIN_EXPECTED')
            self.assertEqual(record_measurement(path, p, [r], None, source='TYPED_BY_USER')['interpretation'], 'OUTSIDE_EXPECTED')
            with self.assertRaises(Rejected): record_measurement(path, p, [r], 5.0, source='TYPED_BY_USER')
            ok = Reading(2, p.target, 'RES', 3.0, 'OHM', 1.0, contact='USER_REPORTED')
            entry = record_measurement(path, p, [ok], 3.0, source='TYPED_BY_USER')
            self.assertEqual((entry['source'], entry['interpretation'], entry['verification']), ('TYPED_BY_USER', 'OUTSIDE_EXPECTED', 'UNVERIFIED_PHYSICAL'))
            with self.assertRaises(Rejected): record_measurement(path, p, [ok], 3.0, source='GUESS')
            # a typed reading cannot pose as an instrument reading
            with self.assertRaises(Rejected): record_measurement(path, p, [ok], 3.0)


class GuideFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.provider = FakeProvider(FIXTURE)
        self.g = GuideSession(self.tmp.name, self.provider, demo_photo=draw_charger_board())

    def tearDown(self): self.tmp.cleanup()

    def ready(self):
        self.g.acknowledge_safety(); self.g.import_photo(self.g.demo_photo, 'demo.png')

    def test_photo_needs_the_safety_screen_first(self):
        with self.assertRaises(Rejected): self.g.import_photo(self.g.demo_photo)

    def test_consent_is_required_before_any_provider_call(self):
        self.ready()
        with self.assertRaises(Rejected): self.g.propose()
        self.assertEqual(self.provider.calls, 0)
        with self.assertRaises(Rejected): self.g.give_consent('0' * 64)
        self.g.give_consent(self.g.photo_sha256)
        self.g.import_photo(other_photo(), 'other.png')  # consent belongs to the old photo
        with self.assertRaises(Rejected): self.g.propose()
        self.assertEqual(self.provider.calls, 0)
        self.g.give_consent(self.g.photo_sha256); self.g.propose()
        self.assertEqual(self.provider.calls, 1)

    def confirm_all(self):
        self.g.give_consent(self.g.photo_sha256); self.g.propose()
        with self.assertRaises(Rejected): self.g.begin()  # nothing confirmed yet
        for key in list(self.g.proposals): self.g.decide(key, 'CONFIRMED')
        with self.assertRaises(Rejected): self.g.begin()  # capacitor markers not confirmed
        self.g.decide(DISCHARGE_ID, 'CONFIRMED'); self.g.begin()

    def test_fake_provider_end_to_end_from_photo_to_summary(self):
        self.ready(); self.confirm_all()
        s = self.g.state(); self.assertEqual(s['current']['id'], DISCHARGE_ID)
        with self.assertRaises(Rejected): self.g.submit('fuse', '0.2', 'OHM', beep='yes')  # capacitor first
        with self.assertRaises(Rejected): self.g.skip(DISCHARGE_ID)
        self.g.submit(DISCHARGE_ID, '12', 'V')
        self.assertTrue(self.g.discharge_wait); self.assertEqual(self.g.state()['current']['id'], DISCHARGE_ID)
        self.g.submit(DISCHARGE_ID, '-0.4', 'V'); self.assertFalse(self.g.discharge_wait)
        with self.assertRaises(Rejected): self.g.submit('fuse', 'about two', 'OHM')
        self.assertEqual(self.g.submit('fuse', '0.3', 'OHM', beep='yes')['interpretation'], 'WITHIN_EXPECTED')
        self.assertEqual(self.g.submit('bridge', None, None, overload=True)['interpretation'], 'OUTSIDE_EXPECTED')
        self.assertEqual(self.g.submit('bulk-cap', None, None, overload=True)['interpretation'], 'WITHIN_EXPECTED')
        self.assertEqual(self.g.submit('switch', '0.2', 'OHM')['interpretation'], 'OUTSIDE_EXPECTED')
        self.assertEqual(self.g.submit('output', '5', 'KOHM')['interpretation'], 'WITHIN_EXPECTED')
        self.assertEqual(self.g.status, 'SUMMARY')
        m = self.g.state()['summary']
        self.assertEqual([f['part'] for f in m['failed']], ['the bridge rectifier BD1', 'the main switch transistor Q1'])
        self.assertIn('more than basic skills', m['advice'])
        rows = [json.loads(x) for x in (Path(self.tmp.name) / 'guide-readings.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(r['source'] == 'TYPED_BY_USER' and r['readings'][0]['contact'] == 'USER_REPORTED' for r in rows))
        self.assertTrue(all(r['plan']['photo_sha256'] == self.g.photo_sha256 for r in rows))

    def test_all_pass_is_an_honest_stop(self):
        self.ready(); self.confirm_all()
        self.g.submit(DISCHARGE_ID, '0.1', 'V')
        for key, text, unit in (('fuse', '0.2', 'OHM'), ('bridge', '0.55', 'V'), ('bulk-cap', '900', 'KOHM'), ('switch', '2', 'MOHM'), ('output', '20', 'KOHM')):
            self.g.submit(key, text, unit, beep='yes')
        self.assertIn('needs more than a basic repair', self.g.state()['summary']['advice'])

    def test_skipped_checks_are_not_reported_as_passed(self):
        self.ready(); self.confirm_all()
        self.g.submit(DISCHARGE_ID, '.3', 'V')  # leading-dot numbers are accepted
        self.g.submit('fuse', '0.2', 'OHM', beep='yes'); self.g.skip('bridge')
        for key, text, unit in (('bulk-cap', '900', 'KOHM'), ('switch', '2', 'MOHM'), ('output', '20', 'KOHM')):
            self.g.submit(key, text, unit)
        m = self.g.state()['summary']
        self.assertNotIn('All the basic checks passed', m['headline']); self.assertIn('not done', m['headline'])
        self.assertEqual(m['skipped'], ['the bridge rectifier BD1'])

    def test_diode_reading_in_millivolts(self):
        self.ready(); self.confirm_all(); self.g.submit(DISCHARGE_ID, '0', 'V'); self.g.submit('fuse', '0.2', 'OHM', beep='yes')
        self.assertEqual(self.g.submit('bridge', '543', 'MV')['interpretation'], 'WITHIN_EXPECTED')

    def test_no_second_send_while_waiting(self):
        self.ready(); self.g.give_consent(self.g.photo_sha256); self.g.proposing = True
        with self.assertRaises(Rejected): self.g.propose()
        self.assertEqual(self.provider.calls, 0)

    def test_prompt_steers_away_from_words_the_validator_drops(self):
        self.assertIn('wall input', PROMPT)

    def test_markers_are_bound_to_the_photo_and_dropped_on_new_import(self):
        self.ready(); self.confirm_all()
        old = self.g.session.steps['fuse'].plan; old_photo = self.g.photo_path
        self.assertEqual(old.photo_sha256, self.g.photo_sha256)
        self.g.import_photo(other_photo(), 'new.png')
        s = self.g.state()
        self.assertEqual((s['checks'], s['current'], s['consent'], s['status']), ([], None, False, 'PHOTO_READY'))
        self.assertIsNone(self.g.session); self.assertIsNone(s['capacitor']['red'])
        with self.assertRaises(Rejected): overlay_svg(self.g.photo_path, old, self.g.view.width, self.g.view.height)
        self.assertIn('<circle', overlay_svg(old_photo, old, 1200, 800))

    def test_moved_marker_needs_a_new_yes(self):
        self.ready(); self.g.give_consent(self.g.photo_sha256); self.g.propose()
        self.g.decide('fuse', 'CONFIRMED'); self.g.move('fuse', 'red', .5, .5)
        self.assertEqual(self.g.proposals['fuse']['decision'], 'PENDING')
        self.assertEqual(self.g.proposals['fuse']['check'].red.x, .5)
        with self.assertRaises(Rejected): self.g.move('fuse', 'red', 1.5, .5)

    def test_no_ai_path_places_markers_by_hand(self):
        g = GuideSession(self.tmp.name, None); g.acknowledge_safety(); g.import_photo(draw_charger_board(), 'b.png')
        with self.assertRaises(Rejected): g.propose()
        g.add_manual('continuity', {'x': .16, 'y': .31, 'label': 'left end of the fuse'}, {'x': .27, 'y': .31, 'label': 'right end of the fuse'})
        # No big capacitor: check 1 stays, across the wall input (self-reported absence is not a bypass).
        g.set_no_capacitor(True); g.decide('my-continuity-1', 'CONFIRMED')
        with self.assertRaises(Rejected): g.begin()
        g.move(DISCHARGE_ID, 'red', .05, .45); g.move(DISCHARGE_ID, 'black', .05, .6); g.decide(DISCHARGE_ID, 'CONFIRMED'); g.begin()
        self.assertEqual(g.capacitor['red'].label, 'one wall input point')
        g.submit(DISCHARGE_ID, '0.2')
        self.assertEqual(g.submit('my-continuity-1', None, None, overload=True, beep='no')['interpretation'], 'OUTSIDE_EXPECTED')
        self.assertEqual(g.status, 'SUMMARY')


class SavedGuideTests(unittest.TestCase):
    def test_saved_guide_gives_the_checks_without_any_network(self):
        from probe_guide import SavedGuideProvider
        from demo_board import draw_charger_board
        with tempfile.TemporaryDirectory() as tmp, mock.patch('urllib.request.urlopen', side_effect=AssertionError('network used')):
            g = GuideSession(tmp, SavedGuideProvider(FIXTURE), demo_photo=draw_charger_board())
            g.acknowledge_safety(); g.import_photo(g.demo_photo, 'board.png'); g.give_consent(g.photo_sha256)
            checks = g.propose()
            self.assertEqual(len(checks), 5)
            self.assertTrue(all(c.source == 'SAVED_GUIDE' for c in checks))
            self.assertEqual(g.state()['provider']['name'], 'SAVED_GUIDE')


class FakeHTTPResponse:
    def __init__(self, data): self.data = data
    def read(self): return self.data
    def __enter__(self): return self
    def __exit__(self, *a): return False


class OpenAIAdapterTests(unittest.TestCase):
    def test_builds_the_documented_request(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            p = OpenAIProvider(api_key='sk-test-not-real')
        self.assertEqual(p.model, OPENAI_DEFAULT_MODEL)
        url, headers, body = p.build_request(b'\xff\xd8fakejpeg')
        self.assertEqual(url, OPENAI_URL); self.assertEqual(url, 'https://api.openai.com/v1/responses')
        self.assertEqual(headers['Authorization'], 'Bearer sk-test-not-real')
        self.assertEqual(set(body), {'model', 'input', 'text'})
        content = body['input'][0]['content']; self.assertEqual(body['input'][0]['role'], 'user')
        self.assertEqual([c['type'] for c in content], ['input_text', 'input_image'])
        self.assertEqual(content[0]['text'], PROMPT); self.assertTrue(content[1]['image_url'].startswith('data:image/jpeg;base64,'))
        fmt = body['text']['format']
        self.assertEqual((fmt['type'], fmt['name'], fmt['strict']), ('json_schema', 'probe_checks', True))
        self.assertIs(fmt['schema'], RESPONSE_SCHEMA); self.assertEqual(RESPONSE_SCHEMA['properties']['checks']['maxItems'], 5)
        self.assertNotIn('sk-test', repr(p))

    def test_model_comes_from_environment(self):
        with mock.patch.dict(os.environ, {'GUIDED_PROBE_OPENAI_MODEL': 'other-model'}, clear=True):
            self.assertEqual(OpenAIProvider(api_key='k').model, 'other-model')

    def test_parses_example_response_offline_and_drops_powered(self):
        sent = []
        def opener(request, timeout):
            sent.append(request); return FakeHTTPResponse(OPENAI_EXAMPLE.read_bytes())
        p = OpenAIProvider(api_key='sk-test-not-real', opener=opener)
        raw = p.propose_checks(draw_charger_board(), {'device_hint': 'never sent'})
        self.assertEqual(len(sent), 1)
        body = json.loads(sent[0].data)
        self.assertNotIn('never sent', json.dumps(body))
        checks, dropped, cap = validate_response(raw)
        self.assertEqual([c.id for c in checks], ['fuse']); self.assertEqual(dropped[0]['reason'], 'POWERED_OR_MAINS')

    def test_no_key_means_no_call(self):
        calls = []
        p = OpenAIProvider(api_key='', opener=lambda *a, **k: calls.append(a))
        with self.assertRaises(Rejected): p.propose_checks(draw_charger_board(), {})
        self.assertEqual(calls, [])

    def test_refusal_incomplete_and_http_error(self):
        with self.assertRaises(Rejected):
            OpenAIProvider.parse_response({'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'refusal', 'refusal': 'no'}]}]})
        with self.assertRaises(Rejected):
            OpenAIProvider.parse_response({'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}, 'output': []})
        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 401, 'Unauthorized', {}, BytesIO(b'{"error":"bad key sk-test-not-real"}'))
        with self.assertRaises(Rejected) as caught:
            OpenAIProvider(api_key='sk-test-not-real', opener=opener).propose_checks(draw_charger_board(), {})
        self.assertNotIn('sk-test', str(caught.exception))

    def test_sent_image_has_no_metadata(self):
        out = BytesIO(); img = Image.new('RGB', (3000, 2000), (1, 2, 3)); exif = img.getexif(); exif[0x010F] = 'CameraMaker'
        img.save(out, format='JPEG', exif=exif)
        sent = provider_image(out.getvalue())
        with Image.open(BytesIO(sent)) as im:
            self.assertEqual(dict(im.getexif()), {}); self.assertLessEqual(max(im.size), 1600)


class GuideHTTPTests(unittest.TestCase):
    def setUp(self):
        from guide_app import make_server, demo_guide
        self.tmp = tempfile.TemporaryDirectory(); self.guide = demo_guide(self.tmp.name)
        self.server = make_server(self.guide, 0); self.t = threading.Thread(target=self.server.serve_forever, daemon=True); self.t.start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'
        with urllib.request.urlopen(self.base) as r: html = r.read().decode()
        self.token = html.split('name="session-token" content="')[1].split('"')[0]

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.t.join(); self.tmp.cleanup()

    def post(self, body, token=None):
        req = urllib.request.Request(self.base + '/action', data=json.dumps(body).encode(), method='POST',
                                     headers={'Content-Type': 'application/json', 'X-Session-Token': token or self.token, 'Origin': self.base})
        try:
            with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            data = e.read(); e.close()
            return e.code, (json.loads(data) if data[:1] == b'{' else data)

    def test_token_required_and_consent_enforced_on_the_server(self):
        self.assertEqual(self.post({'action': 'safety_ack'}, token='wrong')[0], 403)
        self.assertEqual(self.post({'action': 'safety_ack'})[0], 200)
        self.assertEqual(self.post({'action': 'use_demo_photo'})[0], 200)
        with urllib.request.urlopen(self.base + '/photo.png?' + self.guide.photo_sha256) as r:  # page adds a cache-busting query
            self.assertEqual((r.status, r.headers['Content-Type']), (200, 'image/png'))
        code, state = self.post({'action': 'propose'})
        self.assertEqual(code, 409); self.assertIn('Agree', state['error']); self.assertEqual(self.guide.provider.calls, 0)
        code, state = self.post({'action': 'consent', 'photo_sha256': self.guide.photo_sha256})
        code, state = self.post({'action': 'propose'})
        self.assertEqual(code, 200); self.assertEqual(len(state['checks']), 5); self.assertEqual(state['mode'], 'MANUAL')
        with urllib.request.urlopen(self.base + '/guide.js') as r: self.assertIn('javascript', r.headers['Content-Type'])


if __name__ == '__main__':
    unittest.main()
