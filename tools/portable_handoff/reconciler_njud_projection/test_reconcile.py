import pathlib,tempfile,subprocess,sys,json,unittest,copy,os
from fixtures import fixture,repin,amend_proof,write
SCRIPT=pathlib.Path(__file__).resolve().parent/'reconcile.py'
class Tests(unittest.TestCase):
 def setUp(self):self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.r=pathlib.Path(self.t.name);self.state=self.r/'state.json'
 def run_cli(self,*flags,expected=0):
  cmd=[sys.executable,'-B',str(SCRIPT),'--workspace',str(self.r/'workspace'),'--stage',str(self.r/'stage'),'--state',str(self.state),'--policy',str(self.r/'policy.json'),*flags];p=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(p.returncode,expected,(p.stdout,p.stderr));return json.loads(p.stdout)
 def test_create_dry_and_atomic_save(self):
  fixture(self.r);z=self.run_cli();self.assertEqual(z['verified'],1);self.assertEqual(z['delta']['added'],1);self.assertTrue(z['read_only']);self.assertFalse(self.state.exists());z=self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');self.assertFalse(z['read_only']);self.assertTrue(self.state.exists());z=self.run_cli();self.assertEqual(z['delta']['added'],0);self.assertEqual(z['metrics']['metadata_reads'],1);self.assertEqual(z['metrics']['cache_hits'],1)
 def test_duplicate_identity(self):
  fixture(self.r);fixture(self.r,tag='stage_copy');z=self.run_cli();self.assertEqual(z['verified'],1);self.assertEqual(z['delta']['added'],1)
 def test_reconcile(self):fixture(self.r,'RECONCILE');self.assertEqual(self.run_cli()['verified'],1)
 def test_same_id_change(self):
  old,_,_=fixture(self.r);self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');new,p,_=fixture(self.r,'REPLACE_SAME_ID','stage_repair',previous=old);self.assertEqual(self.run_cli()['delta']['changed'],1);self.run_cli('--save-state','--expect-changed','BOLETIM:2030-01-02:1');self.assertEqual(self.run_cli()['delta']['changed'],0)
 def test_unpinned_unknown_hold(self):
  fixture(self.r);write(self.r/'workspace/receipts/unknown.json',{'schema':'legacy','status':'APPROVED'});z=self.run_cli(expected=2);self.assertEqual(z['held'],1);self.assertEqual(z['status'],'RETIDO')
 def test_tamper_same_length_timestamp(self):
  o,p,_=fixture(self.r);self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');baseline=self.state.read_bytes();q=p.parent.parent/'proofs'/o['gate']['file'];s=q.stat();q.write_bytes(q.read_bytes().replace(b'APPROVED',b'REJECTED'));os.utime(q,ns=(s.st_atime_ns,s.st_mtime_ns));z=self.run_cli('--save-state',expected=2);self.assertEqual(self.state.read_bytes(),baseline);self.assertEqual(z['held'],1)
 def test_partial_malformed_receipt(self):
  o,p,_=fixture(self.r);p.write_text('{');z=self.run_cli(expected=2);self.assertEqual(z['held'],1)
 def test_missing_hash(self):
  o,p,_=fixture(self.r);o['master'].pop('sha256');repin(self.r,p,o);self.assertEqual(self.run_cli(expected=2)['held'],1)
 def test_stale_preflight(self):
  o,p,_=fixture(self.r);amend_proof(self.r,p,o,'preflight',lambda x:x.update(captured_at='2025-01-01T12:00:00Z'));self.assertEqual(self.run_cli(expected=2)['held'],1)
 def test_bad_gate_and_readback(self):
  for field,mut in [('gate',lambda x:x.update(independent=False)),('readback',lambda x:x['canonical_matches'].append(x['master']))]:
   with tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r);amend_proof(self.r,p,o,field,mut);self.assertEqual(self.run_cli(expected=2)['held'],1)
 def test_same_id_missing_backup(self):
  o,p,_=fixture(self.r,'REPLACE_SAME_ID');o['backup']=None;repin(self.r,p,o);self.assertEqual(self.run_cli(expected=2)['held'],1)
 def test_changed_source_same_identity_hold(self):
  o,p,_=fixture(self.r);o2,p2,_=fixture(self.r,tag='stage_copy');o2['source']['revision']='wrong';repin(self.r,p2,o2);self.assertEqual(self.run_cli(expected=2)['status'],'RETIDO')
 def test_exact_delta_and_removal_fail(self):
  o,p,_=fixture(self.r);self.run_cli('--save-state','--expect-added','wrong',expected=2);self.assertFalse(self.state.exists());self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');before=self.state.read_bytes();p.unlink();self.run_cli('--save-state',expected=2);self.assertEqual(self.state.read_bytes(),before)
 def test_snapshot_state_malformed(self):
  fixture(self.r);self.state.write_text('{');self.run_cli('--save-state',expected=2);self.assertEqual(self.state.read_text(),'{')
 def test_pinned_unsupported_legacy(self):
  o,p,_=fixture(self.r);o['schema']='legacy';repin(self.r,p,o);z=self.run_cli(expected=2);self.assertEqual(z['errors'][0]['code'],'unsupported_receipt_schema')
 def test_replacement_acl_parent_revision_and_protected_row(self):
  for field,mut in [('readback',lambda x:x['sheet']['after'].update(other='changed')),('readback',lambda x:x['sheet'].update(row=999)),('preflight',lambda x:x['existing'][0].update(acl_sha256='e'*64)),('gate',lambda x:x['old_master'].update(revision='wrong_revision')),('readback',lambda x:x.update(old_revision_preserved=False)),('gate',lambda x:x.update(source={**x['source'],'sha256':'e'*64}))]:
   with tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,'REPLACE_SAME_ID');amend_proof(self.r,p,o,field,mut);self.assertEqual(self.run_cli(expected=2)['held'],1)
 def test_missing_pinned_receipt(self):
  o,p,_=fixture(self.r);p.unlink();z=self.run_cli(expected=2);self.assertEqual(z['errors'][0]['code'],'pinned_receipt_missing')
 def test_unsafe_proof_ref(self):
  o,p,_=fixture(self.r);o['gate']['file']='../gate.json';repin(self.r,p,o);self.assertEqual(self.run_cli(expected=2)['status'],'RETIDO')
 def test_atomic_backup_and_live_lock(self):
  o,p,_=fixture(self.r);self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');before=self.state.read_bytes();fixture(self.r,tag='two',number=2);lock=self.state.with_name('state.json.lock');lock.write_text('foreign');self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:2',expected=2);self.assertEqual(self.state.read_bytes(),before);self.assertTrue(lock.exists());lock.unlink();self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:2');self.assertTrue(any(x.read_bytes()==before for x in self.r.glob('state.json.pre_*.bak')))
 def test_duplicate_json_key(self):
  o,p,_=fixture(self.r);text=p.read_text().rstrip();p.write_text(text[:-1]+',"schema":"radio_reconcile_receipt_v1"}');policy=self.r/'policy.json';pol=json.loads(policy.read_text());from fixtures import H;pol['pins'][0]['sha256']=H(p.read_bytes());write(policy,pol);self.assertEqual(self.run_cli(expected=2)['errors'][0]['code'],'duplicate_json_key')
 def test_cross_item_duplicate_master_id_or_hash(self):
  for kind in ('id','sha'):
   with tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';old,_,_=fixture(self.r);m=copy.deepcopy(old['master'])
    if kind=='id':m['sha256']='f'*64
    else:m['id']='fixture_distinct_id';m['name']='fixture_other.mp3'
    fixture(self.r,tag='stage_duplicate',number=2,master_override=m);z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],2)
 def test_cross_item_conflict_after_saved_baseline_no_partial_persist(self):
  old,_,_=fixture(self.r);self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');before=self.state.read_bytes();m=copy.deepcopy(old['master']);m['id']='fixture_distinct_id';m['name']='fixture_other.mp3';fixture(self.r,tag='stage_duplicate',number=2,master_override=m);z=self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:2',expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],2);self.assertEqual(self.state.read_bytes(),before)
 def test_forged_self_consistent_cache_not_authority(self):
  fixture(self.r);self.run_cli('--save-state','--expect-added','BOLETIM:2030-01-02:1');from fixtures import H
  z=json.loads(self.state.read_text());b=z['body'];b['items']['BOLETIM:2030-01-02:1']['master']['id']='fixture_forged';next(iter(b['cache'].values()))['row']['master']['id']='fixture_forged';z['digest']=H(json.dumps(b,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode());self.state.write_text(json.dumps(z));before=self.state.read_bytes();out=self.run_cli('--save-state',expected=2);self.assertEqual(out['status'],'RETIDO');self.assertEqual(out['verified'],0);self.assertEqual(self.state.read_bytes(),before)
 def test_strict_typed_json_equivalence(self):
  for field,method,mut in [('gate','CREATE',lambda x:x['identity'].update(number=True)),('readback','CREATE',lambda x:x['canonical_matches'][0].update(bytes=100.0)),('preflight','RECONCILE',lambda x:x['existing'][0].update(acl_count=3.0)),('readback','CREATE',lambda x:(x['sheet']['before'].update(other=1),x['sheet']['after'].update(other=True)))]:
   with self.subTest(field=field,method=method),tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,method);amend_proof(self.r,p,o,field,mut);self.assertEqual(self.run_cli(expected=2)['status'],'RETIDO')
 def test_cross_item_consumed_historical_sha(self):
  old,_,_=fixture(self.r);fixture(self.r,'REPLACE_SAME_ID','stage_repair',previous=old);m=copy.deepcopy(old['master']);m.update(id='fixture_distinct_id',name='fixture_other.mp3');fixture(self.r,tag='stage_duplicate',number=2,master_override=m);z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],2)
 def test_njud_de_same_id_exact_layout(self):
  old,_,_=fixture(self.r,'RECONCILE',layout='NJUD_DE_V1',program='NJUD');self.run_cli('--save-state','--expect-added','NJUD:2030-01-02:1');fixture(self.r,'REPLACE_SAME_ID','stage_repair',previous=old,layout='NJUD_DE_V1',program='NJUD');z=self.run_cli('--save-state','--expect-changed','NJUD:2030-01-02:1');self.assertEqual(z['verified'],1);self.assertEqual(z['delta']['changed'],1);self.assertEqual(self.run_cli()['delta']['changed'],0)
 def test_njud_de_create_dry_without_filename_column(self):
  fixture(self.r,'CREATE',layout='NJUD_DE_V1',program='NJUD');z=self.run_cli();self.assertEqual(z['verified'],1);self.assertEqual(z['delta']['added_ids'],['NJUD:2030-01-02:1']);self.assertFalse(self.state.exists())
 def test_njud_de_cannot_apply_to_boletim(self):
  fixture(self.r,'CREATE',layout='NJUD_DE_V1',program='BOLETIM');z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['errors'][0]['code'],'invalid_sheet_target')
 def test_njud_de_exact_transition_protection_source_and_digests(self):
  cases=[lambda x:x['sheet']['before'].update(D='ROTEIRO OK'),lambda x:x['sheet']['after'].update(E='APPROVED'),lambda x:x['sheet']['after'].update(B='changed'),lambda x:x['sheet']['after'].update(F=True),lambda x:x['sheet']['after'].update(C='fixture_changed_source'),lambda x:x['sheet'].update(protected_row_projection_sha256='f'*64),lambda x:x['sheet'].update(protected_raw_after_sha256='f'*64),lambda x:x['sheet'].pop('outside_row_before_sha256'),lambda x:x['sheet'].update(outside_row_after_sha256='f'*64),lambda x:x['sheet']['source_binding']['source'].update(revision='fixture_other_revision'),lambda x:x['sheet']['source_binding'].update(verified=False),lambda x:x['sheet']['source_binding'].update(raw_cell_after_sha256='f'*64),lambda x:x['sheet'].update(layout='other'),lambda x:x['sheet']['after'].update(file_name='fixture.mp3')]
  for idx,mut in enumerate(cases):
   with self.subTest(case=idx),tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,'REPLACE_SAME_ID',layout='NJUD_DE_V1',program='NJUD');amend_proof(self.r,p,o,'readback',mut);z=self.run_cli('--save-state','--expect-added','NJUD:2030-01-02:1',expected=2);self.assertEqual(z['verified'],0);self.assertFalse(self.state.exists())
 def test_njud_de_missing_trusted_event_fields_hold(self):
  for field,key in [('preflight','lease_id'),('preflight','captured_at'),('gate','approved_at'),('readback','observed_at')]:
   with self.subTest(field=field,key=key),tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,'REPLACE_SAME_ID',layout='NJUD_DE_V1',program='NJUD');amend_proof(self.r,p,o,field,lambda x:x.pop(key));z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],1)
 def test_legacy_njud_delivered_status_never_auto_migrates(self):
  o,p,_=fixture(self.r,'REPLACE_SAME_ID',layout='NJUD_DE_V1',program='NJUD');o['schema']='radio_njud_same_id_reconciliation_receipt_v1';o['status']='ENTREGUE_VERIFICADO_RECONCILIADO';o.pop('delivered_at');repin(self.r,p,o);z=self.run_cli('--save-state','--expect-added','NJUD:2030-01-02:1',expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['errors'][0]['code'],'unsupported_receipt_schema');self.assertFalse(self.state.exists())
 def test_njud_de_cross_program_master_collision(self):
  o,_,_=fixture(self.r,'CREATE',layout='NJUD_DE_V1',program='NJUD');m=copy.deepcopy(o['master']);m.update(id='fixture_distinct_remote',name='fixture_other.mp3');fixture(self.r,'CREATE','stage_duplicate',number=2,master_override=m);z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],2)
 def test_njud_wrong_date_or_edition_even_repin(self):
  from fixtures import H
  for col,value in [('A','2030-02-03'),('B',9999)]:
   with self.subTest(column=col),tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,'REPLACE_SAME_ID',layout='NJUD_DE_V1',program='NJUD')
    def mutate(x):
     sh=x['sheet'];sh['before'][col]=sh['after'][col]=value;sh['protected_row_projection_sha256']=H(json.dumps({k:v for k,v in sh['before'].items() if k not in ('D','E')},sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode())
    amend_proof(self.r,p,o,'readback',mutate);self.assertEqual(self.run_cli(expected=2)['verified'],0)
 def test_njud_wrong_worksheet_even_repin(self):
  o,p,_=fixture(self.r,'REPLACE_SAME_ID',layout='NJUD_DE_V1',program='NJUD');amend_proof(self.r,p,o,'readback',lambda x:x['sheet'].update(worksheet_title='WRONG_TAB',worksheet_gid=9876));self.assertEqual(self.run_cli(expected=2)['verified'],0)
 def test_njud_strict_worksheet_target_and_aliases(self):
  for args in ({'worksheet_gid':True},{'worksheet_gid':-1},{'worksheet_title':''}):
   with self.subTest(args=args),tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';fixture(self.r,layout='NJUD_DE_V1',program='NJUD',**args);self.assertEqual(self.run_cli(expected=2)['verified'],0)
  for mutation in (lambda sh:sh.update(sheet_gid=42),lambda sh:sh.update(worksheet_gid=True),lambda sh:sh['source_binding'].update(worksheet_title='WRONG_TAB'),lambda sh:sh['identity_binding'].update(worksheet_gid=999),lambda sh:sh['identity_binding'].pop('raw_date_before_sha256'),lambda sh:sh['identity_binding'].update(raw_edition_after_sha256='f'*64)):
   with tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,layout='NJUD_DE_V1',program='NJUD');amend_proof(self.r,p,o,'readback',lambda x:mutation(x['sheet']));self.assertEqual(self.run_cli(expected=2)['verified'],0)
 def test_njud_date_edition_strict_types(self):
  from fixtures import H
  for col,value in [('A','02/01/2030'),('B',True),('B',1.0),('B','1')]:
   with self.subTest(col=col,value=value),tempfile.TemporaryDirectory() as d:
    self.r=pathlib.Path(d);self.state=self.r/'state.json';o,p,_=fixture(self.r,layout='NJUD_DE_V1',program='NJUD')
    def mutate(x):
     sh=x['sheet'];sh['before'][col]=sh['after'][col]=value;sh['protected_row_projection_sha256']=H(json.dumps({k:v for k,v in sh['before'].items() if k not in ('D','E')},sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode())
    amend_proof(self.r,p,o,'readback',mutate);self.assertEqual(self.run_cli(expected=2)['verified'],0)
 def test_njud_distinct_explicit_tabs_and_legacy_overlap(self):
  fixture(self.r,layout='NJUD_DE_V1',program='NJUD',sheet_row=5,worksheet_gid=42);fixture(self.r,tag='stage_other',number=2,layout='NJUD_DE_V1',program='NJUD',sheet_row=5,worksheet_gid=43,worksheet_title='OTHER_FIXTURE_TAB');z=self.run_cli();self.assertEqual(z['verified'],2)
  fixture(self.r,tag='legacy_default',number=3,sheet_row=5);z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],3)
 def test_njud_same_gid_row_conflict_even_other_title(self):
  fixture(self.r,layout='NJUD_DE_V1',program='NJUD',sheet_row=5,worksheet_gid=42);fixture(self.r,tag='stage_other',number=2,layout='NJUD_DE_V1',program='NJUD',sheet_row=5,worksheet_gid=42,worksheet_title='OTHER_FIXTURE_TAB');z=self.run_cli(expected=2);self.assertEqual(z['verified'],0);self.assertEqual(z['held'],2)
if __name__=='__main__':unittest.main()
