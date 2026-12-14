from pathlib import Path
import json

def calculate():
    r=2200.;cap=150e-12;clock=400000
    return {'status':'VERIFIED_ARITHMETIC_UNVERIFIED_HARDWARE_ASSUMPTIONS',
      'I2C':{'pullup_ohm':r,'assumed_bus_capacitance_pF':cap*1e12,'rise_time_ns':.8473*r*cap*1e9,
             'capacitance_for_300ns_pF':300e-9/(.8473*r)*1e12,'sink_at_0p4V_mA':(3.3-.4)/r*1000,
             'note':'Total parallel pullups, measured capacitance, module voltage and actual edge waveform require verification.'},
      'OLED':{'clock_Hz':clock,'full_buffer_bytes':1024,'ideal_full_transfer_ms':1024*9/clock*1000,
              'chunk_bytes':16,'ideal_chunk_payload_ms':17*9/clock*1000,
              'note':'Firmware flushes one small chunk per loop; encoder sampling and visible/acknowledged latency are UNVERIFIED on hardware.'},
      'encoder_RC':{'pullup_ohm':10000,'filter_F':10e-9,'time_constant_us':10000*10e-9*1e6,'button_debounce_ms':25,
                    'note':'Quadrature bounce, polling throughput and rapid-turn behavior require measured testing.'},
      'safety':{'HMI_is_safety_controller':False,'HMI_offline_ms':1000,'existing_energy_lease_target_ms':500,
                'note':'HMI display timeout does not replace or relax the independent energy shutdown lease.'}}

if __name__=='__main__':Path(__file__).with_suffix('.json').write_text(json.dumps(calculate(),indent=2))
