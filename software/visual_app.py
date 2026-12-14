"""Local visual workstation. Run: python software/visual_app.py --demo

Only the demo is commissioned. No cloud calls, camera photo regeneration or output control.
Physical instruments may be injected into Session by a qualified integration.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import argparse,json,threading,time,secrets,hashlib,struct,zlib,itertools
from workstation import ProbePlan,Point,SimulatedMeter
from session_engine import Session,Step

ROOT=Path(__file__).resolve().parent

def fixture_png(path):
    # An explicitly synthetic geometric test card, never represented as a PCB photo.
    w,h=800,480
    raw=bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            marker=((x-160)**2+(y-180)**2<25**2 or (x-640)**2+(y-300)**2<25**2)
            grid=x%40==0 or y%40==0
            raw.extend((240,180,40) if marker else (45,65,80) if grid else (20,35,48))
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(bytes(raw)))+chunk(b'IEND',b''))
    return w,h

def demo_session(out):
    out.mkdir(parents=True,exist_ok=True);photo=out/'SYNTHETIC_TEST_CARD.png';w,h=fixture_png(photo)
    digest=hashlib.sha256(photo.read_bytes()).hexdigest()
    def plan(target,low,high):return ProbePlan(target,digest,Point(.2,.375,'Synthetic test-card definition',True),Point(.8,.625,'Synthetic test-card definition',True),'VOLT:DC',low,high,'V',True)
    steps=[Step('rail',plan('SYNTHETIC/rail',20.5,21.5),
                'Measuring the simulated output rail checks whether its voltage meets the fixture supply specification.',
                'Output rail voltage','SIMULATED',within='repeat',instruction='Synthetic fixture: observe stable rail reading.',
                details='This geometric card is a software fixture; it is not a charger board or physical measurement.'),
           Step('repeat',plan('SYNTHETIC/verification',20.5,21.5),
                'Repeating the simulated rail test checks output stability across separate voltage readings.',
                'Output stability verification','SIMULATED',instruction='Synthetic verification: automatically configured next step.')]
    return Session(steps,photo,w,h,SimulatedMeter(itertools.cycle([21.001,21.002,21.001,21.003,21.002])),out/'measurements.jsonl')

def make_server(session,port=8765):
    lock=session.lock;token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def send(self,code,data,ctype='application/json'):
            if isinstance(data,str):data=data.encode()
            self.send_response(code);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'")
            self.send_header('Permissions-Policy','camera=(self), microphone=()')
            self.end_headers();self.wfile.write(data)
        def valid_host(self):return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def do_GET(self):
            if not self.valid_host():return self.send(403,b'Host rejected','text/plain')
            with lock:
                if self.path=='/':return self.send(200,(ROOT/'visual/index.html').read_text(encoding='utf-8').replace('__TOKEN__',token).replace('</body>','<script src="/evidence.js"></script></body>'),'text/html; charset=utf-8')
                if self.path=='/evidence.js':return self.send(200,(ROOT/'visual/evidence.js').read_bytes(),'application/javascript')
                if self.path=='/app.js':return self.send(200,(ROOT/'visual/app.js').read_bytes(),'application/javascript')
                if self.path=='/state':return self.send(200,json.dumps(session.state(),allow_nan=False))
                if self.path=='/overlay.svg':return self.send(200,session.svg(),'image/svg+xml')
            self.send(404,b'Not found','text/plain')
        def do_POST(self):
            expected=(f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}')
            if not self.valid_host() or self.headers.get('X-Session-Token')!=token or self.headers.get('Origin') not in expected:
                return self.send(403,b'Request rejected','text/plain')
            command=None
            if self.path=='/photo':
                try:
                    from photos import MAX_BYTES
                    from urllib.parse import unquote
                    count=int(self.headers.get('Content-Length','0'))
                    if not 0<count<=MAX_BYTES:raise ValueError('Photo exceeds import size limit')
                    session.stop() # Stop before waiting for a slow or interrupted upload.
                    self.connection.settimeout(10);data=self.rfile.read(count)
                    if len(data)!=count:raise ValueError('Truncated original photo')
                    session.import_photo(data,unquote(self.headers.get('X-Photo-Name','original')))
                    return self.send(200,json.dumps(session.state(),allow_nan=False))
                except (ValueError,OSError) as exc:return self.send(400,str(exc),'text/plain')
            if self.path in ('/control','/expert'):
                try:
                    count=int(self.headers.get('Content-Length','0'))
                    if not 0<count<=2048 or self.headers.get('Content-Type')!='application/json':raise ValueError('Bounded JSON command required')
                    self.connection.settimeout(2)
                    body=self.rfile.read(count)
                    if len(body)!=count:raise ValueError('Truncated command')
                    command=json.loads(body,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
                except (ValueError,OSError) as exc:return self.send(400,str(exc),'text/plain')
            elif self.headers.get('Content-Length','0')!='0':return self.send(400,b'No request body accepted','text/plain')
            with lock:
                if self.path=='/control':
                    accepted=session.control_request(command,origin='WINDOWS')
                    return self.send(200 if accepted else 409,json.dumps(session.state(),allow_nan=False))
                if self.path=='/expert':
                    accepted=session.expert_request(command,origin='WINDOWS')
                    return self.send(200 if accepted else 409,json.dumps(session.state(),allow_nan=False))
                if self.path=='/start':
                    try:session.start()
                    except ValueError as exc:return self.send(409,str(exc),'text/plain')
                elif self.path=='/stop':session.stop()
                else:return self.send(404,b'Not found','text/plain')
                self.send(200,json.dumps(session.state(),allow_nan=False))
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.session=session
    server.daemon_threads=True
    shutdown=threading.Event()
    def worker():
        while not shutdown.wait(.1):
            with lock:session.tick()
    threading.Thread(target=worker,daemon=True).start()
    server.stop_worker=shutdown.set
    return server

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--demo',action='store_true');p.add_argument('--port',type=int,default=8765);p.add_argument('--output',type=Path,default=ROOT.parent/'stage-E/visual-demo')
    p.add_argument('--panel-config',type=Path,help='Explicit commissioned HMI link configuration; never scans/opens unknown ports')
    p.add_argument('--case',type=Path,help='Actual case folder; missing originals or test points block measurement')
    a=p.parse_args()
    if not a.demo and not a.case:p.error('Use --demo or --case; physical instrument commissioning is incomplete')
    if a.demo and a.case:p.error('Actual case and simulation cannot be merged')
    if a.case:
        from case_workspace import CaseWorkspace
        session=CaseWorkspace(a.case)
    else:session=demo_session(a.output)
    srv=make_server(session,a.port)
    panel=None;panel_thread=None
    if a.panel_config:
        from panel_link import SerialPanelWorker
        from instrument_services import serial_inventory
        cfg=json.loads(a.panel_config.read_text(encoding='utf-8'))
        matches=[r for r in serial_inventory() if (r['port'],r['serial'],r['vid'],r['pid'])==(cfg.get('port'),cfg.get('usb_serial'),cfg.get('vid'),cfg.get('pid'))]
        try:
            if len(matches)!=1 or not cfg.get('usb_serial'):raise PermissionError('Exact commissioned USB identity not found')
            panel=SerialPanelWorker(srv.session,cfg['port'],commissioned_link=cfg.get('commissioned_link') is True)
            if 'direct_fields' in cfg:
                fields=cfg['direct_fields']
                if not isinstance(fields,list) or len(fields)!=4 or any(f not in panel.protocol.navigator.FIELDS for f in fields):raise ValueError('Four supported direct-knob assignments required')
                panel.protocol.navigator.direct_fields=tuple(fields)
            panel_thread=threading.Thread(target=panel.run,daemon=True);panel_thread.start()
        except Exception as exc:
            srv.stop_worker();srv.server_close();p.error('Panel link blocked: '+str(exc))
    print(f'Visual workstation: http://127.0.0.1:{srv.server_port} ('+('CASE REVIEW / NO MEASUREMENT' if a.case else 'SIMULATION')+')',flush=True)
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        if panel:panel.stop();panel_thread.join(timeout=1)
        srv.stop_worker();srv.server_close()
