"""Photo to probe guide, MANUAL mode (experimental).

The person photographs an unplugged board. A vision provider (or the person,
by hand) proposes up to five beginner checks with an ordinary multimeter. Each
check carries a red and a black marker on the photo. The person confirms every
marker, reads the meter and types the result; the session engine records it
with source TYPED_BY_USER and decides WITHIN/OUTSIDE the expected range.
Later, connected instruments can feed the same steps with source INSTRUMENT.

AI output is only a suggestion. Our validator, not the model, decides what may
be shown: unplugged checks only (continuity, resistance, diode test). The one
voltage reading in this version is the fixed stored-charge check (DC volts left on
the big capacitor, or across the wall input when the person sees none), written
here and never taken from a provider. It is always check 1 and locks every other
check until it reads under 5 V in the same attempt. A reading only says what the
meter showed between two marked points; no text here may present it as clearance.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, asdict, replace
from io import BytesIO
from pathlib import Path
import base64, json, math, os, re, threading, urllib.request, urllib.error

from workstation import Rejected, ProbePlan, Point
from learning import validate_why

MAX_CHECKS = 5
TEXT_LIMIT = 400

# Check kinds a beginner can do on an UNPLUGGED board, and what they map to.
KINDS = {
    'continuity': {'mode': 'CONT', 'units': {'OHM': 1.0}},
    'resistance': {'mode': 'RES', 'units': {'OHM': 1.0, 'KOHM': 1e3, 'MOHM': 1e6}},
    'diode': {'mode': 'DIOD', 'units': {'V': 1.0, 'MV': 1e-3}},
}
REPAIR_LEVELS = ('through_hole_soldering', 'small_parts_soldering', 'not_worth_repairing')
UNIT_WORDS = {'OHM': 'Ω', 'KOHM': 'kΩ', 'MOHM': 'MΩ', 'V': 'V', 'MV': 'mV'}

# Fixed beginner wording. The provider never writes these.
METER_GUIDE = {
    'continuity': {'check_meter': 'Test the meter first: touch the two metal tips together. It should beep and show a number close to 0.'},
    'resistance': {'check_meter': 'Test the meter first: touch the two metal tips together. It should show a number close to 0.'},
    'diode': {'check_meter': 'Test the meter first: touch the two metal tips together. It should show a number close to 0.'},
    'dc_volts': {'check_meter': 'Do not test the tips together on this setting; just measure.'},
}

# The starter meter face (manual range, 20 knob positions, OFF at the top, clockwise). ONE place decides where the
# knob goes: meter_position(). id -> (text printed there, group, colour of the group). guide.js draws the angles and
# must use the same ids and printed text. A second face would be a second table plus its own meter_position rule.
POSITIONS = OrderedDict([
    ('off', ('OFF', 'OFF', 'orange')), ('vac600', ('V~ 600', 'V~', 'white')), ('vac200', ('V~ 200', 'V~', 'white')),
    ('hfe', ('hFE', 'hFE', 'white')), ('bat', ('1.5V', 'battery', 'white')),
    ('adc2m', ('A⎓ 2m', 'A⎓', 'orange')), ('adc20m', ('A⎓ 20m', 'A⎓', 'orange')), ('adc200m', ('A⎓ 200m', 'A⎓', 'orange')),
    ('a10', ('10A', 'A⎓', 'orange')), ('diode', ('▶| •)))', 'Ω', 'green')),
    ('ohm200', ('Ω 200', 'Ω', 'green')), ('ohm2k', ('Ω 2k', 'Ω', 'green')), ('ohm20k', ('Ω 20k', 'Ω', 'green')),
    ('ohm200k', ('Ω 200k', 'Ω', 'green')), ('ohm2m', ('Ω 2M', 'Ω', 'green')),
    ('vdc200m', ('V⎓ 200m', 'V⎓', 'white')), ('vdc2', ('V⎓ 2', 'V⎓', 'white')), ('vdc20', ('V⎓ 20', 'V⎓', 'white')),
    ('vdc200', ('V⎓ 200', 'V⎓', 'white')), ('vdc600', ('V⎓ 600', 'V⎓', 'white'))])
# The unit the screen shows at each knob position, so the beginner never picks it (typing "1" with the wrong unit
# gave wrong verdicts). Ranges: V 600/200/20/2 read volts, 200m reads millivolts, ohm 200 reads ohms, 2k/20k/200k read
# kilohms, 2M reads megohms (the printed range is the full-scale value, the screen shows the number in that unit).
# The diode/beep position is deliberately absent: its display unit could NOT be verified here (the DT830 class shows the
# forward drop, but we did not confirm mV against a datasheet), so diode checks use display_unit_rule() and continuity
# checks are decided by the beep question, not by the number.
POSITION_UNIT = {'vdc600': 'V', 'vdc200': 'V', 'vdc20': 'V', 'vdc2': 'V', 'vdc200m': 'MV', 'ohm200': 'OHM',
                 'ohm2k': 'KOHM', 'ohm20k': 'KOHM', 'ohm200k': 'KOHM', 'ohm2m': 'MOHM'}
OHM_POSITIONS = (('ohm200', 200.0), ('ohm2k', 2e3), ('ohm20k', 2e4), ('ohm200k', 2e5), ('ohm2m', 2e6))
OTHER_METER = {
    'dc_volts': 'DC volts, 600 V range or higher',
    'continuity': 'the diode and beep setting (continuity)',
    'diode': 'the diode and beep setting (continuity)',
}


def meter_position(kind, *, expected_min=0.0, ol_is_pass=False):
    """The knob position id for a check. Resistance: smallest range >= 10 x the minimum pass value, capped at 2M,
    and not below 200k when OL is a pass (a "should be high" check)."""
    if kind == 'dc_volts':
        return 'vdc600'
    if kind in ('continuity', 'diode'):
        return 'diode'
    if kind != 'resistance':
        raise ValueError('Unknown check kind')
    need = max(float(expected_min) * 10, 2e5 if ol_is_pass else 0.0)
    for pid, ohms in OHM_POSITIONS:
        if ohms >= need:
            return pid
    return OHM_POSITIONS[-1][0]


def lookalike_groups(pos):
    """Groups of other positions that print the same number (V⎓ 200, V~ 200, Ω 200)."""
    words = POSITIONS[pos][0].split(' ')
    if len(words) < 2:
        return []
    out = []
    for pid, (name, group, _c) in POSITIONS.items():
        w = name.split(' ')
        if pid != pos and len(w) > 1 and w[-1] == words[-1] and group != POSITIONS[pos][1] and group not in out:
            out.append(group)
    return out


def display_unit_rule(text):
    """Diode position, UNVERIFIED rule: a number with a decimal point is volts (.550), a whole number is millivolts (550)."""
    return 'V' if re.search(r'[.,]', text) else 'MV'


def knob_words(pos):
    name, group, colour = POSITIONS[pos]
    extra = ' (the diode and beep mark)' if pos == 'diode' else ''
    return f'Turn the knob to {name}{extra} in the {colour} {group} group.'


def look_alike_warning(pos):
    groups = lookalike_groups(pos)
    return f'Not the {POSITIONS[pos][0].split(" ")[-1]} on the ' + ' or '.join(groups) + ' side.' if groups else ''


def other_meter_words(kind, pos):
    what = 'Ω, ' + POSITIONS[pos][0][2:] + ' range' if kind == 'resistance' else OTHER_METER[kind]
    return f'Different meter? Use the same setting: {what} and the probe points shown on the photo.'


def lcd_example(c, pos):
    """A GOOD reading for this check, drawn on the screen. Returns (text, 'left' | 'right')."""
    if c is None or c.kind == 'dc_volts':
        return '0.00', 'right'
    if c.kind == 'continuity':
        return '0.4', 'right'
    if c.kind == 'diode':
        return '.550', 'right'
    if c.ol_is_pass:
        return '1 .', 'left'
    lo, hi = c.base_range()
    val = (lo + hi) / 2
    ohms = dict(OHM_POSITIONS)[pos]
    scale, dec = {200.0: (1, 1), 2e3: (1e3, 3), 2e4: (1e3, 2), 2e5: (1e3, 1), 2e6: (1e6, 3)}[ohms]
    return ('1 .', 'left') if val >= ohms else (f'{val / scale:.{dec}f}', 'right')


def meter_step_data(kind, expected_min=0.0, ol_is_pass=False, check=None):
    """What the page needs to draw this step: position id, screen example, tile. The page never guesses."""
    pos = meter_position(kind, expected_min=expected_min, ol_is_pass=ol_is_pass)
    text, align = lcd_example(check, pos)
    _n, group, colour = POSITIONS[pos]
    return {'meter_position': pos, 'lcd': {'text': text, 'align': align},
            'tile': {'text': POSITIONS[pos][0], 'group': group, 'colour': colour}}


SOCKETS = {
    'red': 'Push the RED lead into the middle hole marked VΩmA. Never use the 10A hole on the left.',
    'black': 'Push the BLACK lead into the right hole marked COM.',
}
SCREEN_OL = 'On this meter a single 1 at the left of the screen (nothing else) means "over the limit": the meter sees no connection, or more than it can measure. Choose "Screen shows OL" in that case.'

SAFETY_SCREEN = [
    'Unplug the charger from the wall now, and keep it unplugged for this whole session. Never plug in a charger that is open.',
    'Take out any battery if the device has one.',
    'The big cylinder capacitor can hold a dangerous charge for minutes after unplugging. Do not touch its legs or the metal under it with your fingers.',
    'Wait at least 5 minutes. Check 1 always measures the DC volts left on the big capacitor (or across the wall input if you see no big capacitor). The other checks stay locked until it reads under 5 V. A low reading does not prove the board is safe: keep your fingers off the metal.',
    'Hold the probes by their plastic handles only, and keep your fingers behind the finger guards.',
]

DISCHARGE_ID = 'discharge'
MAX_RECORDING_BYTES = 200 * 2**20
RECORDING_TYPES = {'video/webm': '.webm', 'video/mp4': '.mp4'}
LONE_ONE = re.compile(r'\s*-?1\s*[.,]?\s*')  # a bare 1 (or 1. / 1 . / -1): over the limit, or the number one?

DISCHARGE = {
    'title': 'Measure the DC volts left on the big capacitor',
    'part': 'the big capacitor',
    'why': 'The big capacitor can keep a charge after unplugging, so this DC volts reading shows how much voltage is left between the two points you marked.',
    'labels': ('+ leg of the big capacitor', '- leg of the big capacitor'),
    # The person says there is no big cylinder capacitor. That is self-reported, so check 1 stays: same reading, same rule.
    'none_title': 'Measure the DC volts left across the wall input',
    'none_part': 'the wall input',
    'none_why': 'A charger can keep a charge in parts you cannot see, so this DC volts reading shows how much voltage is left across the wall input points you marked.',
    'none_labels': ('one wall input point', 'the other wall input point'),
    'instruction': 'Measure DC volts between the two points you marked.',
    # {v} is the number the person typed. This says what was measured and where, never that the board is clear.
    'pass': 'The meter read {v} V DC between the two points you marked. This does not prove the board is safe. Keep your fingers off the metal.',
    'fail': 'STOP. The meter shows a charge is still there. Do not touch the board. Leave it unplugged for 10 more minutes, then measure again: it drains by itself. Never short anything on the board with a screwdriver or a wire.',
}
STORED_CHARGE_LIMIT_V = 5.0


def tone(step_id, ok):
    """How the page colours a result. Check 1 under 5 V is a caution (amber), never a green pass: it only unlocks
    the next checks. A failed check 1 is STOP (red)."""
    if ok is None:
        return None
    if step_id == DISCHARGE_ID:
        return 'caution' if ok else 'stop'
    return 'ok' if ok else 'bad'
LOCKED_WORDS = 'Check 1 (the DC volts left on the board) must read under 5 V in this attempt first. The other checks stay locked until then.'
SIMULATED_WORDS = 'SIMULATED DEMO: drawn board and fixed answers, not a real measurement.'

# Words a provider may not use: they would read as electrical clearance. Such a suggestion is dropped.
CLEARANCE_TEXT = re.compile(r'\bsafe(?:ly)?\b|\bprove[sn]?\b|\bproof\b|\bempty\b|\bharmless\b|\bno charge\b|\bdischarged\b|'
                            r'\bcleared\b|\bok to touch\b|\byou can go on\b', re.I)

# The red and black points must be two different spots, measured in pixels of the stored photo (the oriented original
# the markers belong to), never in the 0-1 view box: a zoomed or resized view cannot make close points look far apart.
# Rule: at least 1% of the photo diagonal and never under 12 px. Why: two probe tips need two separate metal points; on a
# phone photo of a hand-sized board 1% of the diagonal is well under one through-hole pin spacing, so real pairs pass,
# while a double tap or a slipped drag lands inside it. The 12 px floor covers small photos, where 1% is only a few
# pixels. This is input checking only: it never shows the points are on the right spots.
MIN_PAIR_FRACTION = 0.01
MIN_PAIR_PIXELS = 12


def min_pair_pixels(width, height):
    return max(MIN_PAIR_PIXELS, MIN_PAIR_FRACTION * math.hypot(width, height))


def pair_problem(red, black, size):
    """None when the red/black pair passes input checking, else plain words saying what is wrong.
    size: (width, height) of the stored photo in pixels; None only for a check validated without a photo."""
    if red is None or black is None:
        return 'Place both the red and the black marker first.'
    for m in (red, black):
        for v in (m.x, m.y):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1:
                return 'A marker is outside the photo. Place it again.'
    if size is None:
        return 'Red and black markers are on the same spot' if math.hypot(red.x - black.x, red.y - black.y) < 0.005 else None
    w, h = size
    if isinstance(w, bool) or isinstance(h, bool) or not isinstance(w, int) or not isinstance(h, int) or w <= 0 or h <= 0:
        return 'The photo size is not known. Take or choose the photo again.'
    gap, need = math.hypot((red.x - black.x) * w, (red.y - black.y) * h), min_pair_pixels(w, h)
    if gap < need:
        return (f'The red and black markers are too close together ({gap:.0f} pixels apart on the photo, at least {need:.0f} needed). '
                'Put them on two different metal points.')
    return None


def require_pair(red, black, size):
    problem = pair_problem(red, black, size)
    if problem:
        raise Rejected(problem)

FORBIDDEN_TEXT = re.compile(
    r'\b(plug(?:ged)?\s+(?:it\s+|the\s+\w+\s+)?(?:back\s+)?in(?:to)?|power(?:ed)?\s+(?:it\s+)?(?:on|up)|switch(?:ed)?\s+(?:it\s+)?on|'
    r'turn(?:ed)?\s+(?:it\s+)?on|mains|live\s+(?:wire|circuit|voltage)|energi[sz]ed|while\s+(?:it\s+is\s+)?(?:powered|running|charging)|'
    r'ac\s+volt|volts?\s+ac|measure\s+(?:the\s+)?(?:dc\s+|ac\s+)?volt)', re.I)
ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')


class PoweredCheck(Rejected):
    """A suggestion that needs power or mains. Always dropped."""


@dataclass(frozen=True)
class Marker:
    x: float
    y: float
    label: str


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    part: str
    why: str
    kind: str
    meter_setup: dict
    red: Marker
    black: Marker
    expected_min: float
    expected_max: float
    expected_unit: str
    ol_is_pass: bool
    expected_text: str
    power_state: str
    confidence: float | None
    if_pass: str
    if_fail: str
    repair: str
    part_marker: Marker | None
    source: str = 'AI_SUGGESTION'

    def base_range(self):
        factor = KINDS[self.kind]['units'][self.expected_unit]
        return self.expected_min * factor, self.expected_max * factor

    def public(self):
        data = asdict(self)
        base_min = self.expected_min * KINDS[self.kind]['units'][self.expected_unit]
        data['meter_guide'] = meter_words(self.kind, expected_min=base_min, ol_is_pass=self.ol_is_pass)
        data.update(meter_step_data(self.kind, base_min, self.ol_is_pass, self))
        data['expected_words'] = expected_words(self)
        return data


def unit_words(kind, pos):
    if kind == 'continuity':
        return 'On this setting the beep matters more than the number: you will be asked if it beeped.'
    if pos in POSITION_UNIT:
        return f'Type the number exactly as shown. It is in {UNIT_WORDS[POSITION_UNIT[pos]]} because the knob is on {POSITIONS[pos][0]}.'
    return 'Type the number exactly as shown. A number with a decimal point is volts, a whole number is millivolts.'


def unit_fixed(kind, pos):
    """What the page shows next to the number field. unit None = nothing to pick or show."""
    if kind == 'continuity':
        return {'unit': None, 'label': '', 'because': 'The beep decides.'}
    if pos in POSITION_UNIT:
        u = POSITION_UNIT[pos]
        return {'unit': u, 'label': UNIT_WORDS[u], 'because': f'because the knob is on {POSITIONS[pos][0]}'}
    return {'unit': None, 'label': 'V or mV', 'because': 'a decimal point means volts, a whole number means mV'}


def meter_words(kind, *, expected_min=0.0, ol_is_pass=False):
    pos = meter_position(kind, expected_min=expected_min, ol_is_pass=ol_is_pass)
    return {'dial': knob_words(pos), 'warning': look_alike_warning(pos), 'other_meter': other_meter_words(kind, pos),
            'check_meter': METER_GUIDE[kind]['check_meter'], 'red_socket': SOCKETS['red'], 'black_socket': SOCKETS['black'],
            'screen': SCREEN_OL, 'unit_hint': unit_words(kind, pos)}


# Smallest step the screen can show at each position, in volts or ohms (full scale / 2000 counts).
DISPLAY_STEP = {'vdc600': 1.0, 'vdc200': 0.1, 'vdc20': 0.01, 'vdc2': 0.001, 'vdc200m': 1e-4, 'ohm200': 0.1, 'ohm2k': 1.0,
                'ohm20k': 10.0, 'ohm200k': 100.0, 'ohm2m': 1000.0, 'diode': 0.001}


def readings_differ(a, b, step):
    """Two readings of the same check: over-limit vs number differ; numbers differ if more than 25% AND more than 5 display steps apart."""
    if a['overload'] or b['overload']:
        return a['overload'] != b['overload']
    x, y = a['value'], b['value']
    if x is None or y is None:
        return False
    diff = abs(x - y)
    return diff > 0.25 * max(abs(x), abs(y)) and diff > 5 * step


def suspect_words(suspects, unsure=()):
    """The one line above the result: what is ringed on the photo."""
    if not suspects:
        return f"Not sure yet: check {unsure[0]['n']} gave different answers. Measure it once more." if unsure else ''
    nums = [s['n'] for s in suspects]
    if len(suspects) == 1:
        s = suspects[0]
        return (f"Check {s['n']} failed. The part to look at is ringed on the photo." if s['marker']
                else f"Check {s['n']} failed. The fault is between the two ringed points on the photo.")
    joined = ', '.join(str(n) for n in nums[:-1]) + f' and {nums[-1]}'
    return f'Checks {joined} failed. The parts to look at are ringed on the photo, marked ' + ', '.join(s['letter'] for s in suspects) + '.'


def _num(v):
    return f'{v:g}'


def expected_words(c):
    u = UNIT_WORDS[c.expected_unit]
    if c.ol_is_pass:
        return f'At least {_num(c.expected_min)} {u}, or OL. Under that means a short.'
    return f'Between {_num(c.expected_min)} and {_num(c.expected_max)} {u}.'


def _text(raw, key, limit=TEXT_LIMIT, *, allow_empty=False):
    value = raw.get(key)
    if not isinstance(value, str) or (not value.strip() and not allow_empty) or len(value) > limit or '\n' in value or '\r' in value:
        raise Rejected(f'Field {key} must be a short single-line text')
    return value.strip()


def _marker(raw, key):
    m = raw.get(key)
    if not isinstance(m, dict) or set(m) != {'x', 'y', 'label'}:
        raise Rejected(f'Marker {key} must have exactly x, y and label')
    for axis in ('x', 'y'):
        v = m[axis]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1:
            raise Rejected(f'Marker {key} coordinate out of range')
    return Marker(float(m['x']), float(m['y']), _text(m, 'label', 80))


CHECK_FIELDS = {'id', 'title', 'part', 'why', 'meter_setup', 'red', 'black', 'expected', 'expected_text',
                'power_state', 'confidence', 'if_pass', 'if_fail', 'repair', 'part_marker'}


def validate_check(raw, *, source='AI_SUGGESTION', size=None):
    """Return a Check, or raise Rejected (PoweredCheck for anything needing power)."""
    if not isinstance(raw, dict):
        raise Rejected('Check must be an object')
    missing = CHECK_FIELDS - set(raw)
    if missing:
        raise Rejected('Missing fields: ' + ', '.join(sorted(missing)))
    if set(raw) - CHECK_FIELDS:
        raise Rejected('Unexpected fields: ' + ', '.join(sorted(set(raw) - CHECK_FIELDS)))
    if raw['power_state'] != 'unplugged':
        raise PoweredCheck('Only unplugged checks are allowed in this version')
    texts = {k: _text(raw, k) for k in ('title', 'part', 'if_pass', 'if_fail')}
    texts['expected_text'] = _text(raw, 'expected_text', allow_empty=True)
    for m in ('red', 'black'):
        if isinstance(raw[m], dict) and isinstance(raw[m].get('label'), str):
            texts[m] = raw[m]['label']
    if isinstance(raw['part_marker'], dict) and isinstance(raw['part_marker'].get('label'), str):
        texts['part_marker'] = raw['part_marker']['label']
    if any(FORBIDDEN_TEXT.search(t) for t in texts.values()) or FORBIDDEN_TEXT.search(str(raw.get('why', ''))):
        raise PoweredCheck('Suggestion mentions power, mains or a powered measurement')
    if any(CLEARANCE_TEXT.search(t) for t in texts.values()) or CLEARANCE_TEXT.search(str(raw.get('why', ''))):
        raise Rejected('Suggestion uses clearance words that no reading can back up')
    if not isinstance(raw['id'], str) or not ID_RE.match(raw['id']) or raw['id'] == DISCHARGE_ID:
        raise Rejected('Invalid check id')
    validate_why(raw['why'])
    setup = raw['meter_setup']
    if not isinstance(setup, dict) or set(setup) != {'dial', 'red_socket', 'black_socket'}:
        raise Rejected('meter_setup must have dial, red_socket and black_socket')
    if setup['dial'] not in KINDS:
        raise PoweredCheck('Only continuity, resistance or diode test are allowed')
    if setup['red_socket'] != 'VΩ' or setup['black_socket'] != 'COM':
        raise Rejected('Leads must go in VΩ (red) and COM (black)')
    kind = setup['dial']
    red, black = _marker(raw, 'red'), _marker(raw, 'black')
    require_pair(red, black, size)
    exp = raw['expected']
    if not isinstance(exp, dict) or set(exp) != {'min', 'max', 'unit', 'ol_is_pass'}:
        raise Rejected('expected must have min, max, unit and ol_is_pass')
    if exp['unit'] not in KINDS[kind]['units']:
        raise Rejected('Unknown or wrong unit for this check')
    lo, hi = exp['min'], exp['max']
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (lo, hi)) or lo < 0 or lo > hi:
        raise Rejected('Expected range must be finite, not negative and in order')
    if not isinstance(exp['ol_is_pass'], bool):
        raise Rejected('ol_is_pass must be true or false')
    conf = raw['confidence']
    if conf is not None and (isinstance(conf, bool) or not isinstance(conf, (int, float)) or not math.isfinite(conf) or not 0 <= conf <= 1):
        raise Rejected('Confidence must be between 0 and 1')
    if raw['repair'] not in REPAIR_LEVELS:
        raise Rejected('Unknown repair level')
    part_marker = None if raw['part_marker'] is None else _marker(raw, 'part_marker')  # where the part sits, drawn if this check fails
    return Check(raw['id'], texts['title'], texts['part'], raw['why'].strip(), kind, dict(setup), red, black,
                 float(lo), float(hi), exp['unit'], exp['ol_is_pass'], texts['expected_text'], 'unplugged',
                 None if conf is None else float(conf), texts['if_pass'], texts['if_fail'], raw['repair'], part_marker, source)


def validate_response(raw, *, source='AI_SUGGESTION', size=None):
    """Validate a whole provider answer. Returns (checks, dropped, capacitor_markers).
    size: (width, height) of the stored photo; marker pairs are checked in its pixels. A capacitor pair that fails
    is not offered at all (the person places check 1 by hand)."""
    if not isinstance(raw, dict) or set(raw) != {'checks', 'bulk_capacitor'}:
        raise Rejected('Answer must have exactly checks and bulk_capacitor')
    rows = raw['checks']
    if not isinstance(rows, list):
        raise Rejected('checks must be a list')
    if len(rows) > MAX_CHECKS:
        raise Rejected(f'More than {MAX_CHECKS} checks')
    checks, dropped, seen = [], [], set()
    for row in rows:
        ident = row.get('id') if isinstance(row, dict) else None
        try:
            c = validate_check(row, source=source, size=size)
            if c.id in seen:
                raise Rejected('Duplicate check id')
            seen.add(c.id); checks.append(c)
        except PoweredCheck as exc:
            dropped.append({'id': ident, 'reason': 'POWERED_OR_MAINS', 'detail': str(exc)})
        except Rejected as exc:
            dropped.append({'id': ident, 'reason': 'INVALID', 'detail': str(exc)})
    cap = raw['bulk_capacitor']
    capacitor = None
    if cap is not None:
        if not isinstance(cap, dict) or set(cap) != {'red', 'black'}:
            raise Rejected('bulk_capacitor must have red and black')
        capacitor = {'red': _marker(cap, 'red'), 'black': _marker(cap, 'black')}
        problem = pair_problem(capacitor['red'], capacitor['black'], size)
        if problem:
            dropped.append({'id': DISCHARGE_ID, 'reason': 'INVALID', 'detail': problem}); capacitor = None
    return checks, dropped, capacitor


# ---- Providers -------------------------------------------------------------

def _marker_schema():
    return {'type': 'object', 'additionalProperties': False, 'required': ['x', 'y', 'label'],
            'properties': {'x': {'type': 'number', 'minimum': 0, 'maximum': 1},
                           'y': {'type': 'number', 'minimum': 0, 'maximum': 1},
                           'label': {'type': 'string'}}}


RESPONSE_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['checks', 'bulk_capacitor'],
    'properties': {
        'checks': {'type': 'array', 'maxItems': MAX_CHECKS, 'items': {
            'type': 'object', 'additionalProperties': False, 'required': sorted(CHECK_FIELDS),
            'properties': {
                'id': {'type': 'string'}, 'title': {'type': 'string'}, 'part': {'type': 'string'},
                'why': {'type': 'string'},
                'meter_setup': {'type': 'object', 'additionalProperties': False, 'required': ['dial', 'red_socket', 'black_socket'],
                                'properties': {'dial': {'type': 'string', 'enum': sorted(KINDS)},
                                               'red_socket': {'type': 'string', 'enum': ['VΩ']},
                                               'black_socket': {'type': 'string', 'enum': ['COM']}}},
                'red': _marker_schema(), 'black': _marker_schema(),
                'expected': {'type': 'object', 'additionalProperties': False, 'required': ['min', 'max', 'unit', 'ol_is_pass'],
                             'properties': {'min': {'type': 'number'}, 'max': {'type': 'number'},
                                            'unit': {'type': 'string', 'enum': ['OHM', 'KOHM', 'MOHM', 'V', 'MV']},
                                            'ol_is_pass': {'type': 'boolean'}}},
                'expected_text': {'type': 'string'},
                'power_state': {'type': 'string', 'enum': ['unplugged']},
                'confidence': {'type': 'number', 'minimum': 0, 'maximum': 1},
                'if_pass': {'type': 'string'}, 'if_fail': {'type': 'string'},
                'repair': {'type': 'string', 'enum': list(REPAIR_LEVELS)},
                'part_marker': {'anyOf': [{'type': 'null'}, _marker_schema()]}}}},
        'bulk_capacitor': {'anyOf': [{'type': 'null'}, {
            'type': 'object', 'additionalProperties': False, 'required': ['red', 'black'],
            'properties': {'red': _marker_schema(), 'black': _marker_schema()}}]}}}

PROMPT = (
    'You help a complete beginner check a broken electronics board with an ordinary hand-held multimeter. '
    'The photo shows the board. The device is UNPLUGGED, any battery is removed, and it stays unplugged. '
    'Propose at most 5 checks, fewer if the photo does not show enough. Allowed checks: continuity, resistance '
    'or diode test only, all on the unplugged board. Never suggest plugging in, powering, switching on, mains, '
    'AC or DC voltage measurements, or touching anything while powered. Prefer checks that point to a common bad part: '
    'fuse open, rectifier diode shorted or open, big capacitor shorted, main switch transistor shorted, output shorted. '
    'For each check give: a short lowercase id with dashes; a title; the part in plain words (for example "the fuse"); '
    'why as exactly ONE plain sentence of 10 to 25 words that ends with a period and names what the measurement shows; '
    'meter_setup with dial continuity, resistance or diode, red_socket "VΩ" and black_socket "COM"; red and black probe '
    'positions as x and y between 0 and 1 of the photo as shown (0,0 top left), each on a visible metal pad, leg or '
    'test point, with a short label of that spot; expected min and max in the unit (OHM, KOHM, MOHM for resistance '
    'and continuity, V or MV for diode), and ol_is_pass true when "OL" on the meter is the good answer (for '
    '"not shorted" checks); expected_text in plain words; power_state "unplugged"; confidence 0 to 1 that the markers '
    'sit on the right spots; if_pass and if_fail in plain words for a beginner, saying what to do next; repair: '
    'through_hole_soldering, small_parts_soldering or not_worth_repairing for replacing that part; '
    'part_marker: the centre of the body of the part named in part, as x and y between 0 and 1 with a short label, '
    'or null if you cannot see that part in the photo. '
    'If you see a big cylinder capacitor, give its two legs in bulk_capacitor (red on the + leg, black on the - leg); '
    'otherwise null. Do not invent parts you cannot see. In all text say "wall input" instead of words like mains '
    'or AC, and never tell the person to plug anything in or switch anything on.')

# OpenAI Responses API, as documented (checked 2026-12-14):
#   https://developers.openai.com/api/docs/guides/structured-outputs  (POST /v1/responses, text.format json_schema strict)
#   https://developers.openai.com/api/docs/guides/images-vision         (input_text + input_image data URL, detail)
#   https://developers.openai.com/api/docs/models                       (default model id below is the one these guides use)
#   https://developers.openai.com/api/reference/resources/responses/methods/create
OPENAI_URL = 'https://api.openai.com/v1/responses'
OPENAI_DEFAULT_MODEL = 'gpt-6.3-astra'


def provider_image(png_or_jpeg, *, longest=1600):
    """The oriented view, downscaled and re-encoded as JPEG without metadata (no EXIF/GPS is sent)."""
    from PIL import Image
    with Image.open(BytesIO(png_or_jpeg)) as im:
        im = im.convert('RGB')
        im.thumbnail((longest, longest))
        out = BytesIO(); im.save(out, format='JPEG', quality=85)
    return out.getvalue()


class FakeProvider:
    """Returns a fixed answer from a fixture file. For tests and the demo."""
    name = 'FAKE_FIXTURE'

    def __init__(self, fixture):
        self.fixture = Path(fixture); self.calls = 0

    def propose_checks(self, image_bytes, context):
        self.calls += 1
        if not image_bytes:
            raise Rejected('No image')
        return json.loads(self.fixture.read_text(encoding='utf-8'))


class SavedGuideProvider(FakeProvider):
    """A guide a person prepared earlier for one board photo. No network; the validator still applies."""
    name = 'SAVED_GUIDE'


class OpenAIProvider:
    """Sends ONLY the image and the fixed PROMPT. The key is read from OPENAI_API_KEY and never logged."""
    name = 'OPENAI'

    def __init__(self, *, api_key=None, model=None, opener=None, timeout=120):
        self._key = api_key if api_key is not None else os.environ.get('OPENAI_API_KEY', '')
        self.model = model or os.environ.get('GUIDED_PROBE_OPENAI_MODEL') or OPENAI_DEFAULT_MODEL
        self._open = opener or urllib.request.urlopen
        self.timeout = timeout; self.calls = 0

    def __repr__(self):
        return f'OpenAIProvider(model={self.model!r}, key={"set" if self._key else "missing"})'

    @property
    def available(self):
        return bool(self._key)

    def build_request(self, image_jpeg):
        body = {
            'model': self.model,
            'input': [{'role': 'user', 'content': [
                {'type': 'input_text', 'text': PROMPT},
                {'type': 'input_image', 'image_url': 'data:image/jpeg;base64,' + base64.b64encode(image_jpeg).decode('ascii'), 'detail': 'auto'}]}],
            'text': {'format': {'type': 'json_schema', 'name': 'probe_checks', 'strict': True, 'schema': RESPONSE_SCHEMA}},
        }
        headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self._key}
        return OPENAI_URL, headers, body

    @staticmethod
    def parse_response(obj):
        if not isinstance(obj, dict):
            raise Rejected('Unexpected AI answer')
        if obj.get('status') == 'incomplete':
            raise Rejected('AI answer was cut off: ' + str((obj.get('incomplete_details') or {}).get('reason', 'unknown')))
        for item in obj.get('output') or []:
            if not isinstance(item, dict) or item.get('type') != 'message':
                continue
            for part in item.get('content') or []:
                if part.get('type') == 'refusal':
                    raise Rejected('The AI declined to answer for this photo')
                if part.get('type') == 'output_text':
                    try:
                        return json.loads(part['text'])
                    except (ValueError, KeyError, TypeError) as exc:
                        raise Rejected('AI answer was not valid JSON') from exc
        raise Rejected('AI answer had no text')

    def propose_checks(self, image_bytes, context):
        if not self._key:
            raise Rejected('OPENAI_API_KEY is not set; place the markers by hand instead')
        url, headers, body = self.build_request(provider_image(image_bytes))
        request = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), headers=headers, method='POST')
        self.calls += 1
        try:
            with self._open(request, timeout=self.timeout) as response:
                obj = json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            exc.close()
            raise Rejected(f'AI provider refused the request (HTTP {exc.code})') from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise Rejected('AI provider could not be reached') from None
        return self.parse_response(obj)


# ---- Manual (no AI) templates -------------------------------------------------

MANUAL_TEMPLATES = {
    'continuity': dict(title='Check that a connection is not broken', why='Measuring continuity across this part shows whether current has an unbroken path through it.',
                       dial='continuity', expected={'min': 0, 'max': 5, 'unit': 'OHM', 'ol_is_pass': False},
                       expected_text='The meter beeps and shows a small number.', if_pass='The connection is fine. Go on to the next check.',
                       if_fail='The path is broken. If this is a fuse, it has blown, and something else may have shorted and blown it.',
                       repair='through_hole_soldering'),
    'not_shorted': dict(title='Check that two points are not shorted', why='Measuring resistance between these two points shows whether a part has failed as a short circuit.',
                        dial='resistance', expected={'min': 100, 'max': 100000000, 'unit': 'OHM', 'ol_is_pass': True},
                        expected_text='A large number or OL.', if_pass='No short here. Go on to the next check.',
                        if_fail='There is a short between these points. The part between them has likely failed.',
                        repair='small_parts_soldering'),
    'diode': dict(title='Diode test', why='A diode test on this part shows whether it still passes current in one direction only.',
                  dial='diode', expected={'min': 0.3, 'max': 0.9, 'unit': 'V', 'ol_is_pass': False},
                  expected_text='About 0.5 to 0.7 on the screen.', if_pass='The diode looks fine in this direction.',
                  if_fail='Near 0 means the diode is shorted; OL means it is open. Either way it is likely bad.',
                  repair='through_hole_soldering'),
}

REPAIR_WORDS = {
    'through_hole_soldering': 'Replacing it means desoldering a part whose legs go through the board. A beginner can learn this with a soldering iron, desoldering wick and practice on scrap boards. Use a part with exactly the same rating.',
    'small_parts_soldering': 'This is usually a tiny surface part. Replacing it needs fine soldering skills and often a hot-air tool. This needs more than a basic repair.',
    'not_worth_repairing': 'For a low-cost device this repair usually costs more than a new one. Take it to an e-waste collection point.',
}
CLOSING = 'Do not plug the charger in with the case open to test it. After any repair of a mains charger, have it checked by someone qualified before you use it.'


# ---- Guided session -----------------------------------------------------------

class GuideSession:
    """Safety -> photo -> consent -> proposals -> confirm markers -> typed readings -> summary."""

    def __init__(self, out_dir, provider=None, *, demo_photo=None, context=None, simulated=False):
        self.out = Path(out_dir); self.out.mkdir(parents=True, exist_ok=True)
        self.provider = provider; self.demo_photo = demo_photo; self.context = dict(context or {})
        # Fixed for the life of this object: nothing (restart, new photo, retype) can turn a demo into a real session or
        # drop the label. Fixture answers are always simulated; a saved guide for a real board photo is not.
        self._simulated = bool(simulated) or getattr(provider, 'name', None) == 'FAKE_FIXTURE'
        self.lock = threading.RLock()
        self.safety_ok = False
        self._reset_photo(); self.photo_path = None; self.view = None; self.manifest = None
        self.status = 'SAFETY'; self.error = None

    # -- photo binding
    def _reset_photo(self):
        self.consent_for = None; self.proposals = OrderedDict(); self.dropped = []; self.session = None
        self.capacitor = {'red': None, 'black': None, 'decision': 'PENDING', 'source': None, 'bound': None}
        self.no_capacitor = False; self.verdicts = {}; self.discharge_wait = False; self.proposing = False
        self.order = []; self.last = None; self.pending = None; self.answers = {}; self.attempt_no = 1; self.attempts = []; self.videos = []
        self.next_attempt = False  # True between "do the checks again" and the next Start: the attempt history is kept

    def acknowledge_safety(self):
        with self.lock:
            self.safety_ok = True
            if self.status == 'SAFETY':
                self.status = 'PHOTO'

    def import_photo(self, data, filename='original', source='FILE_UPLOAD'):
        from photos import store_original, decode_original
        with self.lock:
            if not self.safety_ok:
                raise Rejected('Read the safety screen first')
            path, manifest = store_original(data, self.out / 'photos', filename, source)
            self._reset_photo()  # markers belong to the previous photo's hash: drop them all
            self.photo_path = path; self.manifest = manifest; self.view = decode_original(path.read_bytes())
            self.status = 'PHOTO_READY'
            return manifest

    @property
    def photo_sha256(self):
        return self.manifest['original_sha256'] if self.manifest else None

    @property
    def simulated(self):
        return self._simulated

    def _size(self):
        return (self.view.width, self.view.height) if self.view is not None else None

    def _binding(self, red, black):
        """What a Yes is bound to: this photo and these exact marker coordinates."""
        return (self.photo_sha256, red.x, red.y, black.x, black.y)

    def give_consent(self, photo_sha256):
        with self.lock:
            if not self.manifest or photo_sha256 != self.photo_sha256:
                raise Rejected('Consent must name the current photo')
            self.consent_for = photo_sha256

    def propose(self):
        with self.lock:
            if self.provider is None:
                raise Rejected('No AI provider is set up; place the markers by hand')
            if not self.manifest:
                raise Rejected('Take or choose a photo first')
            if self.consent_for != self.photo_sha256:
                raise Rejected('Agree to send the photo to the AI provider first')
            if self.session is not None:
                raise Rejected('Checks already started')
            if self.proposing:
                raise Rejected('Already waiting for suggestions')
            digest, image, size = self.photo_sha256, self.view.png, self._size()
            self.proposing = True; self.error = None
        try:
            raw = self.provider.propose_checks(image, dict(self.context))  # outside the lock: may be slow
            checks, dropped, capacitor = validate_response(raw, source=getattr(self.provider, 'name', 'AI_SUGGESTION'), size=size)
        except Rejected as exc:
            with self.lock:
                self.proposing = False
                if digest == self.photo_sha256: self.error = str(exc)
            raise
        with self.lock:
            self.proposing = False
            if digest != self.photo_sha256:
                raise Rejected('The photo changed while the AI was answering; suggestions discarded')
            for c in checks:
                self.proposals[c.id] = {'check': c, 'decision': 'PENDING'}
            self.dropped = dropped
            cap = self.capacitor
            if capacitor and not self.no_capacitor and (cap['red'], cap['black']) != (capacitor['red'], capacitor['black']):
                cap.update(red=capacitor['red'], black=capacitor['black'], source=getattr(self.provider, 'name', 'AI_SUGGESTION'),
                           decision='PENDING', bound=None)  # other markers: the earlier Yes no longer applies
            self.status = 'CONFIRM'
            return checks

    def add_manual(self, template, red, black):
        with self.lock:
            self._require_editing()
            if template not in MANUAL_TEMPLATES:
                raise Rejected('Unknown check type')
            if sum(1 for p in self.proposals.values() if p['decision'] != 'SKIPPED') >= MAX_CHECKS:
                raise Rejected(f'At most {MAX_CHECKS} checks')
            t = MANUAL_TEMPLATES[template]
            n = 1
            while f'my-{template}-{n}'.replace('_', '-') in self.proposals: n += 1
            ident = f'my-{template}-{n}'.replace('_', '-')
            raw = {'id': ident, 'title': t['title'], 'part': (red.get('label') or 'the part') if isinstance(red, dict) else 'the part',
                   'why': t['why'], 'meter_setup': {'dial': t['dial'], 'red_socket': 'VΩ', 'black_socket': 'COM'},
                   'red': red, 'black': black, 'expected': dict(t['expected']), 'expected_text': t['expected_text'],
                   'power_state': 'unplugged', 'confidence': None, 'if_pass': t['if_pass'], 'if_fail': t['if_fail'], 'repair': t['repair'],
                   'part_marker': None}
            c = validate_check(raw, source='PLACED_BY_USER', size=self._size())
            self.proposals[c.id] = {'check': c, 'decision': 'PENDING'}
            self.status = 'CONFIRM'
            return c

    def _require_editing(self):
        if not self.manifest:
            raise Rejected('Take or choose a photo first')
        if self.session is not None:
            raise Rejected('Checks already started; take a new photo to change them')

    def move(self, check_id, which, x, y):
        with self.lock:
            self._require_editing()
            if which not in ('red', 'black'):
                raise Rejected('Choose the red or black marker')
            if check_id == DISCHARGE_ID:
                old = self.capacitor[which]
                labels = DISCHARGE['none_labels' if self.no_capacitor else 'labels']
                label = old.label if old else labels[0 if which == 'red' else 1]
                self.capacitor[which] = _marker({'m': {'x': x, 'y': y, 'label': label}}, 'm')
                self.capacitor['decision'] = 'PENDING'; self.capacitor['bound'] = None
                self.capacitor['source'] = self.capacitor['source'] or 'PLACED_BY_USER'
                return
            p = self.proposals.get(check_id)
            if p is None:
                raise Rejected('Unknown check')
            old = getattr(p['check'], which)
            m = _marker({'m': {'x': x, 'y': y, 'label': old.label}}, 'm')
            p['check'] = replace(p['check'], **{which: m}); p['decision'] = 'PENDING'; p['bound'] = None

    def decide(self, check_id, decision):
        with self.lock:
            self._require_editing()
            if decision not in ('CONFIRMED', 'SKIPPED'):
                raise Rejected('Answer yes or skip')
            if check_id == DISCHARGE_ID:
                if decision == 'SKIPPED':
                    raise Rejected('Check 1 cannot be skipped. If you see no big capacitor, tick that box and mark the two wall input points instead.')
                cap = self.capacitor
                require_pair(cap['red'], cap['black'], self._size())
                cap['decision'] = decision; cap['bound'] = self._binding(cap['red'], cap['black'])
                return
            if check_id not in self.proposals:
                raise Rejected('Unknown check')
            p = self.proposals[check_id]
            if decision == 'CONFIRMED':
                require_pair(p['check'].red, p['check'].black, self._size())
            p['decision'] = decision; p['bound'] = self._binding(p['check'].red, p['check'].black) if decision == 'CONFIRMED' else None

    def set_no_capacitor(self, value):
        """The person says there is (or is not) a big cylinder capacitor. That is self-reported, so it never removes
        check 1: it only moves its two points to the wall input. The old points and any Yes are dropped."""
        with self.lock:
            self._require_editing()
            value = value is True
            if value != self.no_capacitor:
                self.no_capacitor = value
                self.capacitor.update(red=None, black=None, decision='PENDING', source=None, bound=None)

    # -- reading
    def _point(self, m, source, confidence):
        how = 'placed by the user' if source == 'PLACED_BY_USER' else f'suggested by {source} (confidence {confidence}) and confirmed by the user'
        return Point(m.x, m.y, f'{m.label}; {how} on photo {self.photo_sha256[:12]}', True)

    def begin(self):
        from session_engine import Session, Step, HandHeldMeter
        with self.lock:
            self._require_editing()
            pending = [k for k, p in self.proposals.items() if p['decision'] == 'PENDING']
            if pending:
                raise Rejected('Answer Yes, Move or Skip for every check first')
            confirmed = [p['check'] for p in self.proposals.values() if p['decision'] == 'CONFIRMED']
            if not confirmed:
                raise Rejected('Confirm at least one check')
            if not self.next_attempt:
                self.attempt_no = 1; self.attempts = []
            self._start_attempt()
            self.next_attempt = False

    def _check_gates(self):
        """The one gate before any attempt starts (begin, do the checks again, start over). Runs on whatever state this
        object holds, so a changed or restored state gets no pass. A failing Yes goes back to PENDING."""
        if self.manifest is None or self.view is None or self.photo_path is None:
            raise Rejected('Take or choose a photo first')
        if self.context.get('device_input', 'unplugged') != 'unplugged':
            raise Rejected('The device input is not marked as unplugged. The checks stay locked: unplug it and start again.')
        size, cap = self._size(), self.capacitor
        rows = [('check 1', cap)] + [(k, p) for k, p in self.proposals.items() if p['decision'] == 'CONFIRMED']
        for name, item in rows:
            red, black = (cap['red'], cap['black']) if item is cap else (item['check'].red, item['check'].black)
            problem = None if item is not cap or cap['decision'] == 'CONFIRMED' else 'Place and confirm the two points for check 1 first.'
            problem = problem or pair_problem(red, black, size)
            if problem is None and item.get('bound') != self._binding(red, black):
                problem = 'The photo or the markers changed after you said Yes. Look at the markers again and confirm them.'
            if problem:
                item['decision'] = 'PENDING'; item['bound'] = None
                raise Rejected(f'{problem} ({name})' if item is not cap else problem)
        if not any(p['decision'] == 'CONFIRMED' for p in self.proposals.values()):
            raise Rejected('Confirm at least one check')

    def _charge_words(self):
        none = self.no_capacitor
        return {'title': DISCHARGE['none_title' if none else 'title'], 'part': DISCHARGE['none_part' if none else 'part'],
                'why': DISCHARGE['none_why' if none else 'why']}

    def _charge_passed(self):
        """True only when check 1 of THIS attempt has a typed reading under the limit. Missing, OL, over the limit or
        retyped all count as not passed (fail closed)."""
        if self.session is None:
            return False
        res = self.session.sequence.results.get(DISCHARGE_ID)
        return bool(res) and res['interpretation'] == 'WITHIN_EXPECTED' and (self.verdicts.get(DISCHARGE_ID) or {}).get('ok') is True

    def _sim(self, words):
        return f'SIMULATED: {words}' if self.simulated else words

    def _start_attempt(self):
        """Build a fresh session over the confirmed checks (same photo, guide and markers). The stored-charge check is
        always check 1 and every other check requires it, in every attempt."""
        from session_engine import Session, Step, HandHeldMeter
        with self.lock:
            self._check_gates()
            confirmed = [p['check'] for p in self.proposals.values() if p['decision'] == 'CONFIRMED']
            sha, w, h = self.photo_sha256, self.view.width, self.view.height
            sim = self.simulated; power = 'SIMULATED' if sim else 'UNPOWERED'
            cap = self.capacitor; words = self._charge_words()
            plan = ProbePlan('PHOTO/' + DISCHARGE_ID, sha, self._point(cap['red'], cap['source'], None),
                             self._point(cap['black'], cap['source'], None), 'VOLT:DC', -STORED_CHARGE_LIMIT_V, STORED_CHARGE_LIMIT_V, 'V', sim)
            steps = [Step(DISCHARGE_ID, plan, words['why'], words['title'], power, instruction=DISCHARGE['instruction'])]
            for c in confirmed:
                lo, hi = c.base_range(); mode = KINDS[c.kind]['mode']
                unit = 'V' if mode == 'DIOD' else 'OHM'
                plan = ProbePlan('PHOTO/' + c.id, sha, self._point(c.red, c.source, c.confidence),
                                 self._point(c.black, c.source, c.confidence), mode, lo, hi, unit, sim)
                steps.append(Step(c.id, plan, c.why, c.title, power, instruction=c.expected_text or expected_words(c),
                                  details=f'Source: {c.source}.', requires=(DISCHARGE_ID,), overload_within=c.ol_is_pass))
            session = Session(steps, self.photo_path, w, h, HandHeldMeter(), self.out / 'guide-readings.jsonl')
            session.attempt = self.attempt_no
            session.begin_typed()
            self.session = session; self.status = 'READING'; self.verdicts = {}
            self.order = [st.id for st in steps]; self.last = None; self.pending = None; self.answers = {}; self.discharge_wait = False  # step numbers: position in this list + 1, fixed for the session

    def save_recording(self, reader, length, seconds, mime, check_n=None):
        """Save a screen recording of the live camera view into the session output folder. The file name is built here
        from the attempt and check number (nothing from the client reaches the path), the size is capped, and the
        content must look like a webm or mp4 video. It never leaves this computer."""
        with self.lock:
            if self.session is None or self.status not in ('READING', 'SUMMARY'):
                raise Rejected('Start the checks before recording')
            if mime not in RECORDING_TYPES:
                raise Rejected('Only a webm or mp4 video can be saved')
            if not isinstance(length, int) or length <= 0:
                raise Rejected('The recording is empty')
            if length > MAX_RECORDING_BYTES:
                raise Rejected(f'That recording is bigger than {MAX_RECORDING_BYTES // 2**20} MB. Record a shorter clip.')
            if check_n is not None and (not isinstance(check_n, int) or not 1 <= check_n <= len(self.order)):
                raise Rejected('Unknown check number')
            if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not 0 <= seconds < 24 * 3600:
                raise Rejected('Unknown recording length')
            k = len(self.videos) + 1
            name = (f"video-{k:02d}-attempt{self.attempt_no}-{'check' + str(check_n) if check_n else 'result'}"
                    f"{'-simulated' if self.simulated else ''}{RECORDING_TYPES[mime]}")
            folder = (self.out / 'videos'); folder.mkdir(parents=True, exist_ok=True)
            part = folder / (name + '.part'); got = 0
            try:
                with open(part, 'wb') as fh:
                    while got < length:
                        chunk = reader.read(min(1 << 20, length - got))
                        if not chunk:
                            raise Rejected('The recording was cut short')
                        if got == 0 and not (chunk[:4] == b'\x1a\x45\xdf\xa3' or chunk[4:8] == b'ftyp'):
                            raise Rejected('That is not a webm or mp4 video')
                        fh.write(chunk); got += len(chunk)
                part.replace(folder / name)
            finally:
                part.unlink(missing_ok=True)
            self.videos.append({'n': k, 'file': name, 'attempt': self.attempt_no, 'check': check_n, 'seconds': int(seconds), 'simulated': self.simulated})
            return self.videos[-1]

    def restart(self):
        """Do the checks again: keep the photo, guide and markers and go back to the markers for the next attempt.
        Owner decision 2026-12-16: check 1's two points are looked at and confirmed again every time, even when nothing
        changed, so its Yes goes back to PENDING and nothing can be read until a new Yes and Start. The other checks keep
        their Yes (unless the photo or their markers changed). The same gate as begin() runs first; if it fails, the
        person is back at the markers and nothing of this attempt is carried over."""
        with self.lock:
            if self.session is None or self.status not in ('READING', 'SUMMARY'):
                raise Rejected('There is nothing to do again yet')
            try:
                self._check_gates()
            except Rejected:
                self.session = None; self.status = 'CONFIRM'; self.pending = None; self.last = None; self.verdicts = {}
                self.answers = {}; self.order = []; self.discharge_wait = False
                raise
            self.attempts.append({'attempt': self.attempt_no, 'results': self.results(), 'finished': self.status == 'SUMMARY'})
            self.attempt_no += 1
            self.capacitor.update(decision='PENDING', bound=None)
            self.session = None; self.status = 'CONFIRM'; self.pending = None; self.last = None; self.verdicts = {}
            self.answers = {}; self.order = []; self.discharge_wait = False; self.next_attempt = True

    def attempts_view(self):
        if self.session is None:
            return [dict(a) for a in self.attempts]  # between attempts: the finished ones only
        return [dict(a) for a in self.attempts] + [{'attempt': self.attempt_no, 'results': self.results(), 'finished': self.status == 'SUMMARY'}]

    # A typed reading is settled in steps. Nothing reaches the session (so nothing advances) until every question is
    # answered: a lone "1" (over the limit, or the number 1?) and, for a continuity check, "did it beep?".
    def submit(self, step_id, text=None, unit=None, overload=False, *, one=None, beep=None):
        with self.lock:
            if self.session is None or self.status != 'READING':
                raise Rejected('No check is waiting for a reading')
            if step_id != self.session.current:
                raise Rejected('Type the result for the current check')
            if step_id != DISCHARGE_ID and not self._charge_passed():
                raise Rejected(LOCKED_WORDS)
            if step_id == DISCHARGE_ID and unit not in (None, 'V'):
                raise Rejected('For check 1 type the number as volts, the way the 600 V range shows it. Do not change the unit.')
            if not overload and (not isinstance(text, str) or not (re.fullmatch(r'\s*-?(?:\d+(?:[.,]\d*)?|[.,]\d+)\s*', text) or LONE_ONE.fullmatch(text))):
                raise Rejected('Type the number shown on the meter, for example 0.62')
            kind = self._kind(step_id)
            if unit is not None and unit not in self._unit_factors(kind):
                raise Rejected('Choose the unit shown on the meter')
            self.pending = {'step_id': step_id, 'text': (text or '').strip(), 'unit': unit, 'overload': bool(overload), 'one': one, 'beep': beep}
            return self._settle()

    def answer(self, step_id, question, choice):
        with self.lock:
            p = self.pending
            if p is None or p['step_id'] != step_id or self._question() is None or self._question()['kind'] != question:
                raise Rejected('No such question is waiting')
            if question == 'lone_one' and choice in ('ol', 'one'):
                p['one'] = choice
            elif question == 'beep' and choice in ('yes', 'no'):
                p['beep'] = choice
            else:
                raise Rejected('Choose one of the pictures')
            return self._settle()

    def cancel_question(self):
        with self.lock:
            self.pending = None

    def _kind(self, step_id):
        return 'dc_volts' if step_id == DISCHARGE_ID else self.proposals[step_id]['check'].kind

    @staticmethod
    def _unit_factors(kind):
        return {'OHM': 1.0, 'KOHM': 1e3, 'MOHM': 1e6} if kind in ('continuity', 'resistance') else {'V': 1.0, 'MV': 1e-3}

    def _position(self, step_id):
        if step_id == DISCHARGE_ID:
            return meter_position('dc_volts')
        c = self.proposals[step_id]['check']
        return meter_position(c.kind, expected_min=c.base_range()[0], ol_is_pass=c.ol_is_pass)

    def _question(self):
        p = self.pending
        if p is None:
            return None
        if not p['overload'] and p['one'] is None and LONE_ONE.fullmatch(p['text']):
            return {'kind': 'lone_one', 'step_id': p['step_id'], 'typed': p['text']}
        if self._kind(p['step_id']) == 'continuity' and p['beep'] is None:
            return {'kind': 'beep', 'step_id': p['step_id'], 'typed': 'OL' if (p['overload'] or p['one'] == 'ol') else p['text']}
        return None

    def _settle(self):
        if self._question() is not None:
            return None
        p = self.pending; step_id = p['step_id']; kind = self._kind(step_id)
        overload = p['overload'] or p['one'] == 'ol'
        text = '1' if p['one'] == 'one' else p['text']
        if p['unit'] is not None:
            unit, unit_source = p['unit'], 'USER_OVERRIDE'
        elif kind == 'continuity':
            unit, unit_source = 'OHM', 'NONE'  # the number is informational here; the beep decides
        elif self._position(step_id) in POSITION_UNIT:
            unit, unit_source = POSITION_UNIT[self._position(step_id)], 'POSITION'
        else:
            unit, unit_source = display_unit_rule(text), 'RULE'
        value = None if overload else float(text.replace(',', '.')) * self._unit_factors(kind)[unit]
        entry = self.session.submit_typed_reading(step_id, value, overload=overload)
        ok = (p['beep'] == 'yes') if kind == 'continuity' else entry['interpretation'] == 'WITHIN_EXPECTED'
        self.pending = None
        self.answers[step_id] = {'typed': 'OL' if overload else text, 'display_unit': None if (overload or kind == 'continuity') else unit,
                                 'unit_source': unit_source, 'lone_one': p['one'], 'beep': None if kind != 'continuity' else p['beep'] == 'yes'}
        with open(self.out / 'guide-answers.jsonl', 'a', encoding='utf-8') as fh:
            fh.write(json.dumps({'attempt': self.attempt_no, 'step': step_id, 'kind': kind, 'position': self._position(step_id),
                                 'simulated': self.simulated} | self.answers[step_id]) + '\n')
        if step_id == DISCHARGE_ID:
            ok = ok and not overload and value is not None and abs(value) < STORED_CHARGE_LIMIT_V  # belt and braces: fail closed
            self.verdicts[step_id] = {'ok': ok, 'words': self._sim(DISCHARGE['pass'].format(v=text) if ok else DISCHARGE['fail'])}
            if not ok:
                self.discharge_wait = True
                self.session.retype(DISCHARGE_ID)  # nothing else unlocks until it reads under 5 V
            else:
                self.discharge_wait = False
        else:
            c = self.proposals[step_id]['check']
            self.verdicts[step_id] = {'ok': ok, 'words': self._sim(c.if_pass if ok else c.if_fail)}
        self.last = {'n': self.step_number(step_id), 'id': step_id, 'ok': ok, 'words': self.verdicts[step_id]['words'], 'tone': tone(step_id, ok)}
        if self.session.status == 'COMPLETE':
            self.status = 'SUMMARY'
        return entry

    def retype(self, step_id):
        with self.lock:
            if self.session is None:
                raise Rejected('No checks started')
            if step_id != DISCHARGE_ID and not self._charge_passed():
                raise Rejected(LOCKED_WORDS)
            self.session.retype(step_id); self.verdicts.pop(step_id, None); self.answers.pop(step_id, None); self.pending = None; self.last = None; self.status = 'READING'

    def skip(self, step_id):
        with self.lock:
            if self.session is None or step_id == DISCHARGE_ID:
                raise Rejected('Check 1 cannot be skipped')
            if not self._charge_passed():
                raise Rejected(LOCKED_WORDS)
            self.pending = None
            self.session.skip_typed(step_id); self.verdicts[step_id] = {'ok': None, 'words': self._sim('Skipped.')}
            self.last = {'n': self.step_number(step_id), 'id': step_id, 'ok': None, 'words': self.verdicts[step_id]['words'], 'tone': None}
            if self.session.status == 'COMPLETE':
                self.status = 'SUMMARY'

    def summary(self):
        with self.lock:
            if self.session is None:
                return None
            failed, passed, skipped = [], [], []
            for key, p in self.proposals.items():
                if p['decision'] != 'CONFIRMED': continue
                c = p['check']; res = self.session.sequence.results.get(key)
                if key in self.session.sequence.skipped or res is None:
                    skipped.append(c.part); continue
                if self.verdicts[key]['ok']:
                    passed.append(c.part)
                else:
                    failed.append({'title': c.title, 'part': c.part, 'meaning': c.if_fail, 'repair': REPAIR_WORDS[c.repair], 'repair_level': c.repair,
                                   'id': key, 'n': self.step_number(key)})
            failed.sort(key=lambda f: f['n'])
            rows = {r['id']: r for r in self.results(letters=False)}
            suspects, unsure = [], []
            for f in failed:
                f['unsure'] = rows[f['id']]['verdict_differs']  # the attempts disagree on this check: do not point at its part
                if f['unsure']:
                    f['letter'] = None; unsure.append({'n': f['n'], 'id': f['id'], 'part': f['part']}); continue
                c = self.proposals[f['id']]['check']; f['letter'] = chr(ord('A') + len(suspects))
                suspects.append({'letter': f['letter'], 'n': f['n'], 'id': f['id'], 'part': c.part,
                                 'marker': c.part_marker and asdict(c.part_marker),
                                 'fallback_points': [] if c.part_marker else [asdict(c.red), asdict(c.black)]})
            differing = [{'n': r['n'], 'id': r['id']} for r in rows.values() if r['differs']]
            matched = [r for r in rows.values() if r['same_as_last'] is not None]
            attempt_line = (f"Attempt {self.attempt_no}: {sum(1 for r in matched if r['same_as_last'])} of {len(matched)} readings match attempt {self.attempt_no - 1}."
                            if self.attempt_no > 1 and matched else '')
            failed_sure = [f for f in failed if not f['unsure']]
            if failed_sure:
                parts = ', '.join(f['part'] for f in failed_sure)
                headline = f'Likely bad: {parts}.'
                if len(failed_sure) > 1:
                    advice = 'More than one check failed. Often one part shorted and took others with it (a blown fuse usually means another part failed first). Replace every failed part, not just the fuse, or the new fuse blows too.'
                else:
                    advice = 'Replace that part with one of exactly the same rating, then run the checks again before anything else.'
                if any(f['repair_level'] != 'through_hole_soldering' for f in failed_sure):
                    advice += ' Honest note: part of this repair needs more than basic skills or is not worth doing.'
            elif failed:
                headline = 'Not sure yet: the readings changed between attempts.'
                advice = 'Measure the amber checks once more. A reading that changes means the probe was not touching properly or slipped.'
            elif skipped:
                headline = f'No check failed, but {len(skipped)} of them were not done.'
                advice = ('A skipped check tells us nothing, so the fault may be exactly there. Do the skipped checks if you can. '
                          'If you cannot reach those points, this needs more than a basic repair.')
            else:
                headline = 'All the basic checks passed.'
                advice = ('The fault is somewhere these simple checks cannot reach, for example the control chip or a part that only fails '
                          'when powered. This needs more than a basic repair: ask a repair shop or someone with test equipment.')
            if self.simulated:
                headline = 'SIMULATED DEMO, not a real board. ' + headline
            return {'simulated': self.simulated, 'headline': headline, 'suspects': suspects, 'unsure': unsure, 'differing': differing, 'attempt_line': attempt_line, 'pointer': suspect_words(suspects, unsure), 'failed': failed, 'passed': passed, 'skipped': skipped, 'advice': advice, 'closing': CLOSING,
                    'records': 'guide-readings.jsonl', 'reading_source': 'TYPED_BY_USER'}

    # -- view
    def current_step(self):
        if self.session is None or self.status != 'READING':
            return None
        key = self.session.current
        if key == DISCHARGE_ID:
            words = meter_words('dc_volts'); more = meter_step_data('dc_volts')
            cw = self._charge_words()
            return {'id': key, 'kind': 'dc_volts', 'title': cw['title'], 'part': cw['part'], 'why': cw['why'],
                    'red': asdict(self.capacitor['red']), 'black': asdict(self.capacitor['black']), 'meter_guide': words,
                    'expected_words': 'Less than 5 V (a minus sign in front is fine). If it shows more, touch nothing, wait 10 minutes and measure again: it drains by itself. Under 5 V only unlocks the next checks; it does not prove the board is safe.',
                    'units': ['V'], 'can_skip': False, 'unit_fixed': unit_fixed('dc_volts', self._position(key))} | more | self.numbering(key)
        c = self.proposals[key]['check']
        return c.public() | {'units': list(KINDS[c.kind]['units']) if c.kind != 'continuity' else ['OHM'], 'can_skip': True, 'unit_fixed': unit_fixed(c.kind, self._position(key))} | self.numbering(key)

    # -- numbered checks: ONE place. The capacitor check is 1 when there is one, then the confirmed checks in order.
    def step_number(self, step_id):
        return self.order.index(step_id) + 1

    def numbering(self, step_id):
        return {'n': self.step_number(step_id), 'total': len(self.order)}

    def _step_points(self, key):
        if key == DISCHARGE_ID:
            return self._charge_words()['title'], self.capacitor['red'], self.capacitor['black']
        c = self.proposals[key]['check']
        return c.title, c.red, c.black

    def results(self, letters=True):
        """The ordered record, one row per check from the start: this is what a later analysis reads."""
        if self.session is None:
            return []
        latest = {h['step']: h for h in self.session.history}
        cur = self.session.current if self.status == 'READING' else None
        rows = []
        for i, key in enumerate(self.order):
            v = self.verdicts.get(key); h = latest.get(key)
            row = {'n': i + 1, 'id': key, 'title': self._step_points(key)[0], 'value': None, 'unit': None, 'overload': False,
                   'ok': None, 'source': None, 'words': None, 'suspect': None, 'shown': None, 'typed': None, 'display_unit': None, 'beep': None, 'lone_one': None, 'unit_source': None,
                   'differs': False, 'verdict_differs': False, 'same_as_last': None, 'status': 'current' if key == cur else 'waiting',
                   'simulated': self.simulated, 'tone': None}
            if v is not None and v['ok'] is None:
                row['status'] = 'skipped'; row['words'] = v['words']
            elif v is not None and h is not None:
                a = self.answers.get(key, {})
                cont = self._kind(key) == 'continuity'
                row.update(value=None if cont else h['value'], unit=None if cont else h['unit'], overload=bool(h.get('overload')), ok=v['ok'],
                           source=h.get('source'), words=v['words'], typed=a.get('typed'), display_unit=a.get('display_unit'), beep=a.get('beep'),
                           lone_one=a.get('lone_one'), unit_source=a.get('unit_source'))
                row['shown'] = (('OL, ' if row['overload'] else '') + ('beep' if row['beep'] else 'no beep')) if cont else (
                    'OL' if row['overload'] else f"{a.get('typed')} {UNIT_WORDS[a['display_unit']]}" if a.get('display_unit') else None)
                row['tone'] = tone(key, v['ok'])
                if key != cur:
                    row['status'] = 'done'
            rows.append(row)
        self._compare_attempts(rows)
        if self.status == 'SUMMARY' and letters:
            lettered = {s['id']: s['letter'] for s in self.summary()['suspects']}
            for row in rows:
                row['suspect'] = lettered.get(row['id'])
        return rows

    def _compare_attempts(self, rows):
        """Flag each finished row against the same check in earlier attempts: verdict, reading, and 'same as last time'."""
        for row in rows:
            if row['ok'] is None:
                continue
            earlier = [r for a in self.attempts for r in a['results'] if r['id'] == row['id'] and r['ok'] is not None]
            if not earlier:
                continue
            cont = self._kind(row['id']) == 'continuity'
            step = DISPLAY_STEP.get(self._position(row['id']), 0.0)
            vd = any(r['ok'] != row['ok'] for r in earlier)
            rd = vd or any(not cont and readings_differ(r, row, step) for r in earlier)
            row['verdict_differs'] = vd; row['differs'] = rd
            last = earlier[-1]
            row['same_as_last'] = last['ok'] == row['ok'] and (cont or not readings_differ(last, row, step))

    def overview(self):
        """Every check's two points for the whole-board view. Points of the same colour that sit on the same spot
        (within 1.5% of the photo) are one marker carrying all their numbers, e.g. '1+4 RED'."""
        rows = self.results()
        if not rows:
            return []
        state = {r['n']: ('current' if r['status'] == 'current' and r['ok'] is None else
                          'bad' if r['ok'] is False else 'ok' if r['ok'] else 'skipped' if r['status'] == 'skipped' else 'waiting') for r in rows}
        out = []
        for kind, idx in (('red', 1), ('black', 2)):
            groups = []
            for r in rows:
                m = self._step_points(r['id'])[idx]
                for g in groups:
                    if math.hypot(g['x'] - m.x, g['y'] - m.y) <= 0.015:
                        g['numbers'].append(r['n']); g['titles'].append(r['title']); break
                else:
                    groups.append({'kind': kind, 'x': m.x, 'y': m.y, 'numbers': [r['n']], 'titles': [r['title']]})
            for g in groups:
                st = [state[n] for n in g['numbers']]
                g['label'] = '+'.join(str(n) for n in g['numbers']) + (' RED' if kind == 'red' else ' BLACK')
                g['state'] = ('current' if 'current' in st else 'bad' if 'bad' in st else 'waiting' if 'waiting' in st
                              else 'skipped' if set(st) == {'skipped'} else 'ok')
                out.append(g)
        return out

    def state(self):
        with self.lock:
            checks = []
            for key, p in self.proposals.items():
                checks.append(p['check'].public() | {'decision': p['decision'], 'verdict': self.verdicts.get(key)})
            cap = self.capacitor
            history = list(self.session.history) if self.session else []
            return {'status': self.status, 'error': self.error, 'safety': SAFETY_SCREEN, 'safety_ok': self.safety_ok,
                    'simulated': self.simulated, 'simulated_note': SIMULATED_WORDS if self.simulated else None,
                    'mode': 'MANUAL', 'mode_note': 'Manual mode: you read the meter and type the result. Later the same steps can be read automatically from connected instruments.',
                    'photo': self.manifest and {'sha256': self.photo_sha256, 'width': self.view.width, 'height': self.view.height,
                                                'source': self.manifest.get('capture_source', 'FILE_UPLOAD')},
                    'provider': None if self.provider is None else {'name': self.provider.name, 'available': getattr(self.provider, 'available', True)},
                    'consent': self.consent_for is not None and self.consent_for == self.photo_sha256, 'proposing': self.proposing,
                    'demo_photo': self.demo_photo is not None,
                    'checks': checks, 'dropped': self.dropped, 'max_checks': MAX_CHECKS,
                    'capacitor': {'red': cap['red'] and asdict(cap['red']), 'black': cap['black'] and asdict(cap['black']),
                                  'decision': cap['decision'], 'source': cap['source'], 'none_on_board': self.no_capacitor,
                                  'title': self._charge_words()['title'], 'labels': list(DISCHARGE['none_labels' if self.no_capacitor else 'labels']),
                                  'verdict': self.verdicts.get(DISCHARGE_ID)},
                    'discharge_wait': self.discharge_wait, 'current': self.current_step(), 'history': history,
                    'videos': list(self.videos), 'max_recording_mb': MAX_RECORDING_BYTES // 2**20, 'attempt': self.attempt_no, 'attempts': self.attempts_view(), 'results': self.results(), 'overview': self.overview(), 'last': self.last, 'question': self._question(),
                    'summary': self.summary() if self.status == 'SUMMARY' else None,
                    'manual_templates': {k: {'title': v['title'], 'dial': v['dial']} for k, v in MANUAL_TEMPLATES.items()}}
