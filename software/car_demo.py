"""Run the in-process car fixture. Never opens a port or vehicle connection."""
from pathlib import Path
import argparse,json
from car_offline import FakeCarModule,FakeECU,CarOfflineTransport
from car_session import CarAdapter,CarSession,CarStep


def demo(folder):
    now=[10.0];folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    journal=folder/'observations.jsonl'
    if journal.exists():raise FileExistsError('Choose a new folder to preserve earlier evidence')
    module=FakeCarModule({'SIM_ENGINE':FakeECU({
        b'\x01\x00':bytes.fromhex('410008180000'),b'\x01\x0c':bytes.fromhex('410C1AF8')})},clock=lambda:now[0])
    link=CarOfflineTransport(module);boot=link.call('STAT')
    module.observe_bus(500000,3,classical=True);module.switch(True);link.call('LEASE');link.call('TIER',tier=1)
    steps=[CarStep('support','Discover supported parameters',
        'Reading the synthetic support bitmap limits later requests to parameters advertised by this fixture.',
        1,0,within='rpm',outside='rpm'),
        CarStep('rpm','Observe engine speed',
        'Reading the synthetic engine speed compares reported rotation with the fixture operating state.',
        1,12,requires=('support',))]
    session=CarSession(steps,CarAdapter(link),journal)
    session.proceed();now[0]+=.11;session.proceed();link.close()
    report={'status':'SIMULATED_OFFLINE_ONLY','initial_tier':boot['tier'],'final_tier':module.status()['tier'],
        'observations':session.history,'request_count':module.tx_requests,'received_frame_count':module.rx_frames,
        'diagnosis':None,'vehicle_connected':False,'physical_qualified':False,
        'firmware_enforcement_implemented':False,'vehicle_connection_authorized':False,
        'fabrication_released':False,'energized_operation_authorized':False}
    (folder/'demo.json').write_text(json.dumps(report,indent=2));return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path)
    print(json.dumps(demo(parser.parse_args().output),indent=2))
