from pathlib import Path
import urllib.request,json,sys,time
BASE='http://127.0.0.1:8765'

def post(path,body=None):
    with urllib.request.urlopen(BASE) as r:html=r.read().decode()
    token=html.split('name="session-token" content="')[1].split('"')[0]
    headers={'Origin':BASE,'X-Session-Token':token}
    if body is not None:headers['Content-Type']='application/json'
    request=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else b'',headers=headers)
    with urllib.request.urlopen(request) as r:return json.load(r)

def main():
    with urllib.request.urlopen(BASE+'/state') as r:s=json.load(r)
    mode='MANUAL' if '--manual' in sys.argv else 'AI'
    s=post('/control',{'request_id':'preview-mode-'+str(s['controls']['revision']),'expected_revision':s['controls']['revision'],'action':'MODE','mode':mode})
    if mode=='MANUAL':
        s=post('/control',{'request_id':'preview-range-'+str(s['controls']['revision']),'expected_revision':s['controls']['revision'],'action':'SELECT','instrument':'meter','function':'VOLT:DC','range':30.})
    else:s=post('/start')
    for _ in range(30):
        time.sleep(.1)
        with urllib.request.urlopen(BASE+'/state') as r:s=json.load(r)
        if (mode=='AI' and s['status']=='COMPLETE') or (mode=='MANUAL' and s['history']):break
    out=Path(__file__).resolve().parent/'previews';out.mkdir(exist_ok=True)
    (out/(mode.lower()+'-state.json')).write_text(json.dumps(s,indent=2))
    print(s['status'],s['controls']['operating_mode'],s['why_this_test'])

if __name__=='__main__':main()
