"""Entirely fictional metadata; no service clients, private IDs or files."""
import hashlib,json,copy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def write(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,sort_keys=True,ensure_ascii=True)+'\n',encoding='utf8');return H(path.read_bytes())
def fixture(root,method='CREATE',tag='one',number=1,previous=None,master_override=None):
 root=Path(root);(root/'workspace'/'receipts').mkdir(parents=True,exist_ok=True);(root/'stage'/'receipts').mkdir(parents=True,exist_ok=True)
 w=root/'workspace';st=root/'stage';inputs=st if tag.startswith('stage') else w
 item={'program':'BOLETIM','date':'2030-01-02','number':number};source={'id':f'fixture_source_{number}','revision':'fixture_source_rev','sha256':'a'*64}; master={'id':f'fixture_master_{number}','name':f'fixture_item_{number}.mp3','parent':'fixture_parent','sha256':H(f'fixture_master_content_{number}'.encode()),'bytes':100,'mime':'audio/mpeg','revision':'fixture_revision_1','acl_sha256':'d'*64,'acl_count':3}
 if master_override is not None:master=copy.deepcopy(master_override)
 old=None
 if method=='REPLACE_SAME_ID':
  old=copy.deepcopy(previous['master'] if previous else master);master={**old,'sha256':H(f'fixture_replacement_content_{number}'.encode()),'bytes':101,'revision':'fixture_revision_2'}
 elif method=='RECONCILE':old=copy.deepcopy(master)
 sheet_target={'sheet_id':'fixture_sheet','row':number+1};base={'identity':item,'source':source,'master':master,'sheet_target':sheet_target};stamp='2025-01-02T12:10:00Z' if method=='REPLACE_SAME_ID' else '2025-01-02T12:00:00Z';gate_time='2025-01-02T12:12:00Z' if method=='REPLACE_SAME_ID' else '2025-01-02T12:02:00Z';read_time='2025-01-02T12:13:00Z' if method=='REPLACE_SAME_ID' else '2025-01-02T12:03:00Z'
 def proof(name,obj):
  path=inputs/'proofs'/f'{tag}_{name}.json';return {'file':path.name,'sha256':write(path,obj)}
 backup=None
 if method=='REPLACE_SAME_ID':backup=proof('backup',{'schema':'radio_backup_v1','identity':item,'master':old,'verified':True,'preserved':True})
 technical=proof('technical',{'schema':'radio_evidence_v1',**base,'kind':'TECHNICAL','decision':'PASS'})
 editorial=proof('editorial',{'schema':'radio_evidence_v1',**base,'kind':'EDITORIAL','decision':'PASS'})
 gate=proof('gate',{'schema':'radio_gate_v1',**base,'decision':'APPROVED','independent':True,'technical_pass':True,'decode_pass':True,'editorial_pass':True,'approved_at':gate_time,'evidence':[technical,editorial],'old_master':old,'backup':backup,'repair_focal_or_justified':method=='REPLACE_SAME_ID'})
 pre=proof('preflight',{'schema':'radio_preflight_v1',**base,'captured_at':stamp,'complete_scope':True,'serial_guarded':True,'lease_id':'fixture_lease','source_verified':True,'local_identity_verified':True,'history_checked':True,'existing':[] if old is None else [old],'backup':backup})
 sheet={**sheet_target,'before':{'status':'PENDING','file_name':'','source_id':source['id'],'other':'fixture_preserved'},'after':{'status':'APPROVED','file_name':master['name'],'source_id':source['id'],'other':'fixture_preserved'}}
 rb=proof('readback',{'schema':'radio_readback_v1',**base,'observed_at':read_time,'complete_scope':True,'lease_id':'fixture_lease','canonical_matches':[master],'operation':{'create':int(method=='CREATE'),'update':int(method=='REPLACE_SAME_ID')},'sheet':sheet,'old_revision_preserved':method=='REPLACE_SAME_ID','old_master':old})
 o={'schema':'radio_reconcile_receipt_v1',**base,'method':method,'status':'COMPLETED_READBACK','gate':gate,'preflight':pre,'readback':rb,'backup':backup,'delivered_at':read_time}
 path=inputs/'receipts'/f'{tag}.json';digest=write(path,o);policyfile=root/'policy.json';pol=json.loads(policyfile.read_text()) if policyfile.exists() else {'schema':'radio_reconcile_policy_v1','max_age_seconds':900,'pins':[]};pol['pins'].append({'root':'stage' if inputs==st else 'workspace','file':path.name,'sha256':digest,'gate':gate,'preflight':pre,'readback':rb,'backup':backup,'independent_review':True});write(policyfile,pol)
 return o,path,policyfile

def repin(root,path,record):
 digest=write(path,record);p=Path(root)/'policy.json';pol=json.loads(p.read_text());pin=next(x for x in pol['pins'] if x['file']==path.name);pin['sha256']=digest;pin.update({k:record[k] for k in ('gate','preflight','readback','backup')});write(p,pol)
def amend_proof(root,path,record,field,mutate):
 proof=path.parent.parent/'proofs'/record[field]['file'];j=json.loads(proof.read_text());mutate(j);record[field]['sha256']=write(proof,j);repin(root,path,record)
