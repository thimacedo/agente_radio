"""Create synthetic JSON demonstrations; never accesses actual provider metadata."""
import argparse
import copy
import datetime as dt
import json
from pathlib import Path
from guard_publicacao_radio import pre
from test_guard_publicacao_radio import fixture, audio, page, IDS, H
from test_guard_preexistencia_radio import data

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output',type=Path)
    ap.add_argument('--historical',action='store_true',help='Use intentionally stale fixture timestamp')
    args=ap.parse_args()
    args.output.mkdir(parents=False,exist_ok=False)
    p,request=fixture(18)
    p2,target,snapshot=data()
    assert p==p2 and target==request['master']
    if not args.historical:
        snapshot['captured_at']=dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    f=audio(request['master']['name'],H)
    rb={'uploaded_id':IDS[7],'pre_proof_sha256':pre(p,request)['proof_sha256'],'file':f,'destination_pages':[page(IDS[5],[copy.deepcopy(f)])]}
    for name,obj in [('policy',p),('target',target),('snapshot',snapshot),('request',request),('readback',rb)]:
        (args.output/(name+'.json')).write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')
    print('Synthetic metadata only; no remote operations.')
if __name__=='__main__':main()
