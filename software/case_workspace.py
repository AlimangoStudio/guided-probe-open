"""Actual case evidence workspace; absent photographs never become test points."""
from pathlib import Path
import json,threading,hashlib
from workstation import Capabilities,Rejected
from control_model import ControlAuthority
from photos import store_original,photo_view,review_svg

class DisconnectedInstrument:
    capabilities=Capabilities('NO_COMMISSIONED_INSTRUMENT',frozenset())
    def abort(self):pass

class CaseWorkspace:
    def __init__(self,path):
        self.root=Path(path).resolve();self.case=json.loads((self.root/'case.json').read_text(encoding='utf-8'))
        self.lock=threading.RLock();self.control=ControlAuthority(DisconnectedInstrument());self.error=None;self.status='CASE_BLOCKED'
        self.records=self.root/'measurements/readings.jsonl';self.review_photo=None;self.review_asset=None
        self.photos=[]
        for p in sorted((self.root/'photos').glob('*.json')):
            data=json.loads(p.read_text(encoding='utf-8'));target=(self.root/'photos'/data['file']).resolve()
            if target.parent!=(self.root/'photos').resolve():raise Rejected('Invalid case photograph path')
            if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest()!=data['original_sha256']:raise Rejected('Case original photo identity changed')
            self.photos.append(data);self.review_photo=target;self.review_asset=data
        if self.photos:self.status='PHOTO_REVIEW'
    def state(self):
        with self.lock:
            why="Identifying the charger's main and USB boards prevents mixing primary-side and secondary-side diagnostic probe locations."
            return {'status':self.status,'error':self.error,'step':'case-evidence','instruction':'Import original charger photographs, then verify component and probe-point identities before measurement.',
              'test_name':self.case['device'],'target':self.case['device'],'mode':'PHOTO','unit':'','expected':None,'value':None,
              'power_state':'UNPOWERED','why_this_test':why,'why_validation':None,
              'details':json.dumps({'observations':self.case['observations'],'main_output_voltage':self.case['main_output_voltage'],'defective_component':None},indent=2),
              'simulated':False,'history':[],'instrument':'NO_COMMISSIONED_INSTRUMENT',
              'photo_sha256':self.review_asset['original_sha256'] if self.review_asset else None,
              'controls':self.control.snapshot(status=self.status),
              'sequence':{'revision':0,'recommended':None,'skipped':[],'results':{},'available':[],'alternatives':[],'events':[]},
              'diagnostic_step_active':False,'photo_review':self.review_asset,'case':{'device':self.case['device'],'photos':self.photos,'verified_probe_points':len(self.case['probe_points'])}}
    def svg(self):
        with self.lock:
            if self.review_photo:return review_svg(self.review_photo)
            return '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="480"><rect width="800" height="480" fill="#142330"/><text x="40" y="220" fill="white" font-size="22">Original charger photographs are required.</text><text x="40" y="260" fill="white" font-size="16">No test points or PCB photographs have been invented.</text></svg>'
    def import_photo(self,data,filename='original'):
        with self.lock:
            self.stop();path,asset=store_original(data,self.root/'photos',filename)
            self.review_photo=path;self.review_asset=asset
            if not any(p['original_sha256']==asset['original_sha256'] for p in self.photos):self.photos.append(asset)
            self.case['original_photos_available_here']=True
            self.case['status']='BLOCKED_PENDING_VERIFIED_TEST_POINTS_AND_QUALIFIED_INSTRUMENT'
            (self.root/'case.json').write_text(json.dumps(self.case,indent=2),encoding='utf-8')
            self.status='PHOTO_REVIEW';return asset
    def start(self):raise Rejected('Actual case has no verified diagnostic workflow or commissioned instrument')
    def control_request(self,*a,**k):self.error='Actual case measurement requires a qualified instrument and verified test points';return False
    def expert_request(self,*a,**k):self.error='No case test can be skipped, passed or progressed before its probe points are verified';return False
    def stop(self):self.control.abort();self.status='CASE_BLOCKED'
    def tick(self):pass
