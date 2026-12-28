import datetime as dt, hashlib, pathlib, tempfile, unittest, copy, json
from resume import assess, refresh, parse, Block
from unittest.mock import patch
NOW=dt.datetime(2030,1,1,12,tzinfo=dt.timezone.utc)
def z(d):return d.isoformat()
def fixture(root):
 root=pathlib.Path(root);(root/'stage').mkdir()
 f=root/'stage'/'proof.json';f.write_text('synthetic evidence',encoding='utf8')
 sha=hashlib.sha256(f.read_bytes()).hexdigest();scope='SAME_ID_REVIEW'
 c={'schema_version':1,'mode':'synthetic','workspace':str(root),'stage':'stage','host':'fixture-host','queue_id':'fixture-item','scope':scope,'allowed_scopes':[scope],'safe_volumes':[root.anchor],'min_ram_bytes':100,'min_commit_bytes':100,'min_free_bytes':100,'max_age_seconds':900,'lock_path':'stage/runner.lock','required_proofs':['source','gate','backup','plan','candidate'],'refresh_output':'stage/checkpoint.json'}
 k={'schema_version':1,'host':c['host'],'stage':c['stage'],'queue_id':c['queue_id'],'scope':scope,'created_at_utc':z(NOW-dt.timedelta(seconds=30)),'expires_at_utc':z(NOW+dt.timedelta(seconds=300)),'source':{'id':'fixture-source','revision':'fixture-revision','sha256':sha,'provenance':'authenticated_source_readback','captured_at_utc':z(NOW-dt.timedelta(seconds=20))},'drive':{'scope':scope,'provenance':'authorized_connector_readback','permission':'review_only','inventory_complete':True,'captured_at_utc':z(NOW-dt.timedelta(seconds=20)),'target_id':'fixture-target','target_revision':'fixture-target-revision','target_sha256':'placeholder'},'proofs':[{'role':r,'path':'stage/proof.json','sha256':sha,'bytes':f.stat().st_size} for r in c['required_proofs']]}
 # Distinct content and explicit source/target/plan/gate/candidate bindings.
 def proof(role,path):
  return {'role':role,'path':str(path.relative_to(root)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}
 backup=root/'stage'/'backup.bin';backup.write_bytes(b'synthetic incumbent')
 candidate=root/'stage'/'candidate.bin';candidate.write_bytes(b'synthetic replacement')
 k['drive']['target_sha256']=proof('backup',backup)['sha256']
 bind={x:k[x] for x in ('schema_version','host','stage','queue_id','scope')}
 bind.update(source_id=k['source']['id'],source_revision=k['source']['revision'],source_sha256=k['source']['sha256'],target_id=k['drive']['target_id'],target_revision=k['drive']['target_revision'],target_sha256=k['drive']['target_sha256'])
 plan=root/'stage'/'plan.json';plan.write_text(json.dumps(bind),encoding='utf8')
 gate=root/'stage'/'gate.json';gate.write_text(json.dumps({**bind,'decision':'PASS','plan_sha256':proof('plan',plan)['sha256'],'candidate_sha256':proof('candidate',candidate)['sha256']}),encoding='utf8')
 k['proofs']=[proof('source',f),proof('gate',gate),proof('backup',backup),proof('plan',plan),proof('candidate',candidate)]
 o={'schema_version':1,'host':c['host'],'stage':c['stage'],'queue_id':c['queue_id'],'captured_at_utc':z(NOW),'adapter':'synthetic','pid':None,'pid_identity':None,'lease_id':None,'lock_present':False,'ram_bytes':200,'commit_bytes':200,'free_bytes':200,'process_status':'absent'}
 return c,k,o
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.t.name);self.c,self.k,self.o=fixture(self.root)
 def tearDown(self):self.t.cleanup()
 def assess(self):return assess(self.c,self.k,self.o,now=NOW)
 def blocked(self):self.assertEqual(self.assess()['status'],'BLOCKED')
 def test_ready(self):self.assertEqual(self.assess()['status'],'READY_FOR_REVIEW');self.assertFalse(self.assess()['authorizes_dispatch'])
 def test_active(self):
  self.o.update(pid=123,pid_identity='fixture-start',lease_id='fixture-lease',lock_present=True,process_status='alive')
  self.assertEqual(self.assess()['status'],'ACTIVE_NO_START')
 def test_stale_pid(self):
  self.o.update(pid=123,pid_identity='fixture-start',lease_id='fixture-lease',lock_present=True,process_status='absent');self.blocked()
 def test_pid_reuse(self):
  self.o.update(pid=123,pid_identity='fixture-start',lease_id='fixture-lease',lock_present=True,process_status='identity_mismatch');self.blocked()
 def test_host(self):self.o['host']='other-host';self.blocked()
 def test_expired(self):self.k['expires_at_utc']=z(NOW-dt.timedelta(seconds=1));self.blocked()
 def test_stale_source(self):self.k['source']['captured_at_utc']=z(NOW-dt.timedelta(seconds=901));self.blocked()
 def test_permission_unknown(self):self.k['drive']['permission']='unknown';self.blocked()
 def test_auth_scope_missing(self):self.c['allowed_scopes']=[];self.blocked()
 def test_low_ram(self):self.o['ram_bytes']=99;self.blocked()
 def test_malformed(self):self.o['lock_present']='false';self.blocked()
 def test_missing_proof(self):self.k['proofs'].pop();self.blocked()
 def test_source_metadata_hash_binding(self):self.k['source']['sha256']='f'*64;self.blocked()
 def test_hash_mismatch(self):self.k['proofs'][0]['sha256']='a'*64;self.blocked()
 def test_path_escape(self):self.k['proofs'][0]['path']='../outside';self.blocked()
 def test_unsafe_target(self):self.c['safe_volumes']=[];self.blocked()
 def test_stage_escape(self):self.c['stage']='../outside';self.blocked()
 def test_refresh_atomic_and_duplicate(self):
  p=self.root/'stage'/'checkpoint.json';r=refresh(self.c,self.k,self.o,p,now=NOW);self.assertEqual(r['status'],'READY_FOR_REVIEW');old=p.read_bytes()
  self.assertEqual(refresh(self.c,self.k,self.o,p,now=NOW)['status'],'BLOCKED');self.assertEqual(p.read_bytes(),old)
 def test_interrupted_lock(self):
  p=self.root/'stage'/'checkpoint.json';p.with_name(p.name+'.lock').write_text('interrupted fixture');self.assertEqual(refresh(self.c,self.k,self.o,p,now=NOW)['status'],'BLOCKED');self.assertFalse(p.exists())
 def test_same_id_required_backup_even_if_config_omits(self):
  self.c['required_proofs'].remove('backup');self.k['proofs']=[x for x in self.k['proofs'] if x['role']!='backup'];self.blocked()
 def test_duplicate_json(self):
  with self.assertRaises(Block):parse('{"schema_version":1,"schema_version":2}')
 def test_refresh_interrupted_replace(self):
  p=self.root/'stage'/'checkpoint.json';self.assertEqual(refresh(self.c,self.k,self.o,p,now=NOW)['status'],'READY_FOR_REVIEW');old=p.read_bytes();expected=hashlib.sha256(old).hexdigest()
  with patch('resume.os.replace',side_effect=OSError('simulated interrupted commit')):
   self.assertEqual(refresh(self.c,self.k,self.o,p,expected,now=NOW)['status'],'BLOCKED')
  self.assertEqual(p.read_bytes(),old);self.assertFalse(p.with_name(p.name+'.lock').exists())
 def test_refresh_wrong_prior_sha(self):
  p=self.root/'stage'/'checkpoint.json';self.assertEqual(refresh(self.c,self.k,self.o,p,now=NOW)['status'],'READY_FOR_REVIEW');old=p.read_bytes()
  self.assertEqual(refresh(self.c,self.k,self.o,p,'a'*64,now=NOW)['status'],'BLOCKED');self.assertEqual(p.read_bytes(),old)
 def test_no_copy_to_proof(self):
  self.c['refresh_output']='stage/proof.json';p=self.root/'stage'/'proof.json';old=p.read_bytes()
  self.assertEqual(refresh(self.c,self.k,self.o,p,hashlib.sha256(old).hexdigest(),now=NOW)['status'],'BLOCKED');self.assertEqual(p.read_bytes(),old)
 def test_local_unverified_is_blocked(self):
  self.c['mode']='local';self.o['adapter']='local';self.blocked()
 def test_shared_blob_distinct_roles_blocked(self):
  for p in self.k['proofs']:p.update(path=self.k['proofs'][0]['path'],sha256=self.k['proofs'][0]['sha256'],bytes=self.k['proofs'][0]['bytes'])
  self.blocked()
 def test_refresh_adjacent_lock_alias_runtime(self):
  self.c['lock_path']=self.c['refresh_output']+'.lock';p=self.root/'stage'/'checkpoint.json';self.assertEqual(refresh(self.c,self.k,self.o,p,now=NOW)['status'],'BLOCKED');self.assertFalse(p.with_name(p.name+'.lock').exists())
 def test_target_revision_drift(self):
  self.k['drive']['target_revision']='different-revision';self.blocked()
 def test_backup_hash_wrong_target(self):
  self.k['drive']['target_sha256']='d'*64;self.blocked()
 def test_gate_candidate_wrong_even_recomputed_proof(self):
  p=next(x for x in self.k['proofs'] if x['role']=='gate');f=self.root/p['path'];d=json.loads(f.read_text());d['candidate_sha256']='b'*64;f.write_text(json.dumps(d),encoding='utf8');p.update(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),bytes=f.stat().st_size);self.blocked()
 def test_refresh_adjacent_lock_alias_input(self):
  p=self.root/'stage'/'checkpoint.json';lock=p.with_name(p.name+'.lock');lock.write_text('fixture input')
  self.assertEqual(refresh(self.c,self.k,self.o,p,now=NOW,reserved=(lock,))['status'],'BLOCKED');self.assertEqual(lock.read_text(),'fixture input')
 def test_descriptor_boolean_schema_rejected(self):
  for role in ('plan','gate'):
   with self.subTest(role=role):
    p=next(x for x in self.k['proofs'] if x['role']==role);f=self.root/p['path'];old=f.read_bytes();oldmeta=dict(p);d=json.loads(old);d['schema_version']=True;f.write_text(json.dumps(d),encoding='utf8');p.update(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),bytes=f.stat().st_size)
    # Keep gate plan digest synchronized for plan test so only schema fails.
    g=next(x for x in self.k['proofs'] if x['role']=='gate');gf=self.root/g['path'];g_old=gf.read_bytes();gmeta=dict(g)
    if role=='plan':
     gd=json.loads(g_old);gd['plan_sha256']=p['sha256'];gf.write_text(json.dumps(gd),encoding='utf8');g.update(sha256=hashlib.sha256(gf.read_bytes()).hexdigest(),bytes=gf.stat().st_size)
    self.blocked()
    f.write_bytes(old);p.update(oldmeta)
    if role=='plan':gf.write_bytes(g_old);g.update(gmeta)
if __name__=='__main__':unittest.main()






