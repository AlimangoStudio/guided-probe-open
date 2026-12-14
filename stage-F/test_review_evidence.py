from pathlib import Path
import hashlib
import tempfile
import unittest
from verify_review import check_native


class ReviewEvidenceTests(unittest.TestCase):
    def fixture(self, folder):
        board = Path(folder)/'fixture'
        board.mkdir()
        rows = []
        for check, suffix in (('erc', 'kicad_sch'), ('drc', 'kicad_pcb')):
            source = board/('fixture.'+suffix)
            source.write_bytes(b'synthetic input, not a hardware design')
            rows.append(dict(check=check, input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                exit_code=0, violations={}, unconnected_items=0, parity_violations=0,
                fabrication_released=False))
        return board, rows

    def test_stale_board_evidence_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            board, rows = self.fixture(folder)
            (board/'fixture.kicad_pcb').write_bytes(b'changed copper')
            with self.assertRaisesRegex(ValueError, 'Stale native evidence'):
                check_native(board, rows)

    def test_unconnected_and_missing_checks_cannot_be_reported_clean(self):
        with tempfile.TemporaryDirectory() as folder:
            board, rows = self.fixture(folder)
            rows[1]['unconnected_items'] = 34
            self.assertFalse(check_native(board, rows)[1]['native_check_clean'])
            with self.assertRaisesRegex(ValueError, 'Both native'):
                check_native(board, rows[:1])


if __name__ == '__main__':
    unittest.main()
