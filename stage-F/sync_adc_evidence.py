"""Promote ADC routing metadata only after current native checks actually pass."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parent


def main():
    folder=ROOT/'electronics/meter_adc_four_layer';path=folder/'meter_adc_four_layer.kicad_pcb'
    rows=json.loads((ROOT/'native-checks/meter_adc_four_layer/summary.json').read_text())
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    for r in rows:
        if r['exit_code'] or r['violations'] or r['unconnected_items'] or r['parity_violations']:
            raise RuntimeError('ADC is not native-check clean')
        if r['check']=='drc' and r['input_sha256']!=sha:raise RuntimeError('ADC DRC is stale')
    review=json.loads((folder/'placement-review.json').read_text())
    review.update(input_sha256=sha,status='ROUTED_DEVELOPMENT_NATIVE_ERC_DRC_CLEAN',
                  ground_connections_complete=True,precision_analog_review_complete=False,
                  fabrication_released=False,energized_operation_authorized=False)
    (folder/'placement-review.json').write_text(json.dumps(review,indent=2))
    print('ADC routing metadata synchronized with passing native evidence.')


if __name__=='__main__':main()
