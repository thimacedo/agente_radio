"""Strict offline reconciliation of explicitly pinned metadata envelopes only."""
import argparse,datetime as dt,hashlib,json,os,re,sys,tempfile
from pathlib import Path
SCHEMA='radio_reconcile_state_v1';RECEIPT='radio_reconcile_receipt_v1';POLICY='radio_reconcile_policy_v1';MAX_BYTES=4*1024*1024;MAX_STATE_BYTES=32*1024*1024
class Held(ValueError):pass
def need(ok,code):
 if not ok:raise Held(code)
def sha(value):return isinstance(value,str) and bool(re.fullmatch('[a-f0-9]{64}',value))
def ident(value):return isinstance(value,str) and bool(re.fullmatch('[A-Za-z0-9_-]{4,128}',value))
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def canon(o):return json.dumps(o,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('utf8')
def eq(a,b):
    # Python bool/int/float equality is not JSON type equality.
    return canon(a)==canon(b)
def parse(b):
 def unique(pairs):
  o={}
  for k,v in pairs:
   need(k not in o,'duplicate_json_key');o[k]=v
  return o
 def bad(_):raise Held('nonfinite_json')
 try:j=json.loads(b.decode('utf-8-sig'),object_pairs_hook=unique,parse_constant=bad)
 except (UnicodeError,json.JSONDecodeError) as e:raise Held('malformed_or_partial_json') from e
 need(isinstance(j,dict),'json_object_required');return j
def read(p,limit=MAX_BYTES):
 need(p.is_file() and not p.is_symlink(),'missing_or_unsafe_metadata');s=p.stat();need(0<s.st_size<=limit,'invalid_metadata_size');b=p.read_bytes();t=p.stat();need(len(b)==s.st_size and (s.st_size,s.st_mtime_ns,s.st_ino)==(t.st_size,t.st_mtime_ns,t.st_ino),'metadata_changed_during_read');return b
def time(s):
 need(isinstance(s,str),'invalid_timestamp')
 try:x=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
 except ValueError as e:raise Held('invalid_timestamp') from e
 need(x.tzinfo is not None,'timezone_required');return x.astimezone(dt.timezone.utc)
def item_key(i):
 need(isinstance(i,dict) and i.get('program') in ('BOLETIM','NJUD','GIRO') and type(i.get('number')) is int and i['number']>0,'invalid_item')
 try:d=dt.date.fromisoformat(i.get('date',''))
 except (ValueError,TypeError) as e:raise Held('invalid_item_date') from e
 need(i['date']==d.isoformat() and set(i)=={'program','date','number'},'invalid_item');return f"{i['program']}:{i['date']}:{i['number']}"
def source_ok(s):return isinstance(s,dict) and set(s)=={'id','revision','sha256'} and ident(s.get('id')) and isinstance(s.get('revision'),str) and bool(s['revision']) and sha(s.get('sha256'))
def master_ok(m):
 return isinstance(m,dict) and set(m)=={'id','name','parent','sha256','bytes','mime','revision','acl_sha256','acl_count'} and ident(m.get('id')) and ident(m.get('parent')) and isinstance(m.get('name'),str) and m['name'].lower().endswith('.mp3') and '/' not in m['name'] and '\\' not in m['name'] and sha(m.get('sha256')) and type(m.get('bytes')) is int and m['bytes']>0 and m.get('mime')=='audio/mpeg' and isinstance(m.get('revision'),str) and bool(m['revision']) and sha(m.get('acl_sha256')) and type(m.get('acl_count')) is int and m['acl_count']>=1
def name_ok(s):return isinstance(s,str) and bool(re.fullmatch(r'[A-Za-z0-9_.-]+\.json',s)) and s not in ('.json','..json')
def safe(root,dir,name):
 need(name_ok(name),'unsafe_proof_filename');base=root/dir;need(base.is_dir() and not base.is_symlink() and base.resolve().parent==root,'missing_or_unsafe_input_dir');p=base/name;need(not p.is_symlink() and p.resolve().parent==base.resolve(),'unsafe_metadata_path');return p
def link_ok(ref):return isinstance(ref,dict) and set(ref)=={'file','sha256'} and name_ok(ref.get('file')) and sha(ref.get('sha256'))
def parse_policy(raw):
 p=parse(raw);need(p.get('schema')==POLICY and type(p.get('max_age_seconds')) is int and 1<=p['max_age_seconds']<=3600 and isinstance(p.get('pins'),list),'invalid_policy');pins={}
 for x in p['pins']:
  need(isinstance(x,dict) and x.get('root') in ('workspace','stage') and name_ok(x.get('file')) and sha(x.get('sha256')) and x.get('independent_review') is True and all(link_ok(x.get(k)) for k in ('gate','preflight','readback')) and (x.get('backup') is None or link_ok(x['backup'])),'invalid_policy_pin');k=(x['root'],x['file']);need(k not in pins,'duplicate_policy_pin');pins[k]=x
 return p,pins
def exact(base,proof):return all(eq(proof.get(k),v) for k,v in base.items())
def sheet_target_ok(st,identity):
 if not isinstance(st,dict) or not ident(st.get('sheet_id')) or type(st.get('row')) is not int or st['row']<2:return False
 if set(st)=={'sheet_id','row'}:return True
 return set(st)=={'sheet_id','row','layout','worksheet_gid','worksheet_title'} and st['layout']=='NJUD_DE_V1' and identity['program']=='NJUD' and type(st.get('worksheet_gid')) is int and st['worksheet_gid']>=0 and isinstance(st.get('worksheet_title'),str) and bool(st['worksheet_title'].strip()) and not any(ord(x)<32 for x in st['worksheet_title'])
def validate_sheet(sh,st,s,m,identity):
 need(isinstance(sh,dict) and sh.get('sheet_id')==st['sheet_id'] and type(sh.get('row')) is int and sh['row']==st['row'] and sh.get('layout')==st.get('layout'),'invalid_sheet_row_or_layout')
 b,a=sh.get('before'),sh.get('after')
 if st.get('layout')=='NJUD_DE_V1':
  # Authorized adapter has already inspected raw cells/links; normalised C is
  # the resolved source ID. Preserve raw-cell digest evidence, not just values.
  expected_sheet=set(st)|{'before','after','protected_row_projection_sha256','protected_raw_before_sha256','protected_raw_after_sha256','outside_row_before_sha256','outside_row_after_sha256','source_binding','identity_binding'}
  need(set(sh)==expected_sheet and type(sh.get('worksheet_gid')) is int and eq(sh['worksheet_gid'],st['worksheet_gid']) and eq(sh['worksheet_title'],st['worksheet_title']),'njud_worksheet_scope_mismatch')
  need(isinstance(b,dict) and isinstance(a,dict) and set(b)==set(a) and {'A','B','C','D','E'}<=set(b) and all(re.fullmatch('[A-Z]{1,3}',k) for k in b),'invalid_njud_sheet_columns')
  need(eq(b['A'],identity['date']) and eq(a['A'],identity['date']) and eq(b['B'],identity['number']) and eq(a['B'],identity['number']),'njud_date_or_edition_binding_mismatch')
  scope={k:st[k] for k in ('sheet_id','worksheet_gid','worksheet_title','row')};ib=sh.get('identity_binding');need(isinstance(ib,dict) and set(ib)==set(scope)|{'identity','date_column','edition_column','raw_date_before_sha256','raw_date_after_sha256','raw_edition_before_sha256','raw_edition_after_sha256','verified'} and exact(scope,ib) and eq(ib.get('identity'),identity) and ib.get('date_column')=='A' and ib.get('edition_column')=='B' and ib.get('verified') is True and all(sha(ib.get(x)) and eq(ib.get(x),ib.get(y)) for x,y in (('raw_date_before_sha256','raw_date_after_sha256'),('raw_edition_before_sha256','raw_edition_after_sha256'))),'njud_raw_date_edition_proof_missing')
  need(all(b[k] is None or type(b[k]) is str and b[k]=='' for k in ('D','E')) and a['D']=='ROTEIRO OK' and a['E']=='AUDIO OK','njud_de_transition_mismatch')
  protected_b={k:v for k,v in b.items() if k not in ('D','E')};protected_a={k:v for k,v in a.items() if k not in ('D','E')};need(eq(protected_b,protected_a) and sh.get('protected_row_projection_sha256')==hash_bytes(canon(protected_b)),'njud_protected_row_mismatch')
  need(all(sha(sh.get(x)) and sh.get(x)==sh.get(y) for x,y in (('protected_raw_before_sha256','protected_raw_after_sha256'),('outside_row_before_sha256','outside_row_after_sha256'))),'njud_raw_or_other_cells_proof_missing')
  bind=sh.get('source_binding');need(b['C']==a['C']==s['id'] and isinstance(bind,dict) and set(bind)==set(scope)|{'column','source','raw_cell_before_sha256','raw_cell_after_sha256','verified'} and exact(scope,bind) and bind.get('column')=='C' and eq(bind.get('source'),s) and bind.get('verified') is True and sha(bind.get('raw_cell_before_sha256')) and bind.get('raw_cell_before_sha256')==bind.get('raw_cell_after_sha256'),'njud_source_link_binding_missing')
  return
 # Existing default schema, no alternate status mapping.
 need(isinstance(b,dict) and isinstance(a,dict) and set(b)==set(a) and {'status','file_name','source_id'}<=set(b) and b.get('source_id')==a.get('source_id')==s['id'] and a.get('status')=='APPROVED' and a.get('file_name')==m['name'],'sheet_readback_mismatch');need(all(eq(b[k],a[k]) for k in b if k not in ('status','file_name')),'protected_sheet_cell_changed')
def verify_receipt(o,root,pin,policy,fingerprints):
 need(o.get('schema')==RECEIPT,'unsupported_receipt_schema');need(o.get('status')=='COMPLETED_READBACK' and o.get('method') in ('CREATE','RECONCILE','REPLACE_SAME_ID'),'unapproved_or_unsupported_receipt')
 i,s,m=o.get('identity'),o.get('source'),o.get('master');key=item_key(i);need(source_ok(s) and master_ok(m),'invalid_source_or_master')
 need(all(eq(o.get(k),pin.get(k)) for k in ('gate','preflight','readback','backup')),'receipt_policy_proof_mismatch');st=o.get('sheet_target');need(sheet_target_ok(st,i),'invalid_sheet_target');base={'identity':i,'source':s,'master':m,'sheet_target':st};deps={}
 def proof(ref):
  need(link_ok(ref),'invalid_proof_reference');p=safe(root,'proofs',ref['file']);b=read(p);h=hash_bytes(b);need(h==ref['sha256'],'proof_hash_mismatch');deps[ref['file']]=h;fingerprints[p]=h;return parse(b)
 g=proof(o['gate']);pre=proof(o['preflight']);rb=proof(o['readback']);method=o['method']
 need(g.get('schema')=='radio_gate_v1' and exact(base,g) and g.get('decision')=='APPROVED' and all(g.get(k) is True for k in ('independent','technical_pass','decode_pass','editorial_pass')),'gate_not_approved_or_identity_mismatch')
 refs=g.get('evidence');need(isinstance(refs,list) and len(refs)>=2,'missing_independent_evidence');kinds=set()
 for ref in refs:
  e=proof(ref);need(e.get('schema')=='radio_evidence_v1' and exact(base,e) and e.get('decision')=='PASS' and e.get('kind') in ('TECHNICAL','EDITORIAL'),'invalid_independent_evidence');kinds.add(e['kind'])
 need(kinds=={'TECHNICAL','EDITORIAL'},'missing_evidence_kind')
 need(pre.get('schema')=='radio_preflight_v1' and exact(base,pre) and all(pre.get(k) is True for k in ('complete_scope','serial_guarded','source_verified','local_identity_verified','history_checked')) and ident(pre.get('lease_id')),'preflight_not_proven')
 need(rb.get('schema')=='radio_readback_v1' and exact(base,rb) and rb.get('complete_scope') is True and rb.get('lease_id')==pre['lease_id'] and eq(rb.get('canonical_matches'),[m]),'readback_identity_or_uniqueness_failed')
 captured,approved,observed,delivered=map(time,(pre.get('captured_at'),g.get('approved_at'),rb.get('observed_at'),o.get('delivered_at')));need(captured<=observed and approved<=observed==delivered<=dt.datetime.now(dt.timezone.utc) and (observed-captured).total_seconds()<=policy['max_age_seconds'],'stale_or_future_event_proof')
 validate_sheet(rb.get('sheet'),st,s,m,i)
 op=rb.get('operation');need(isinstance(op,dict) and set(op)=={'create','update'} and all(type(v) is int for v in op.values()),'invalid_operation_count')
 old=g.get('old_master');need(eq(rb.get('old_master'),old) and eq(g.get('backup'),pre.get('backup')) and eq(pre.get('backup'),o.get('backup')),'old_master_or_backup_link_mismatch')
 if method=='CREATE':need(eq(op,{'create':1,'update':0}) and old is None and eq(pre.get('existing'),[]) and o.get('backup') is None and rb.get('old_revision_preserved') is False,'create_preexisting_or_wrong_operation')
 elif method=='RECONCILE':need(eq(op,{'create':0,'update':0}) and eq(old,m) and eq(pre.get('existing'),[m]) and o.get('backup') is None and rb.get('old_revision_preserved') is False,'reconcile_not_same_existing_master')
 else:
  need(eq(op,{'create':0,'update':1}) and master_ok(old) and eq(pre.get('existing'),[old]) and all(eq(old[k],m[k]) for k in ('id','name','parent','mime','acl_sha256','acl_count')) and old['sha256']!=m['sha256'] and old['revision']!=m['revision'] and rb.get('old_revision_preserved') is True and g.get('repair_focal_or_justified') is True,'same_id_replacement_invalid')
  bk=proof(o.get('backup'));need(bk.get('schema')=='radio_backup_v1' and eq(bk.get('identity'),i) and eq(bk.get('master'),old) and bk.get('verified') is True and bk.get('preserved') is True,'backup_not_verified')
 return {'key':key,'identity':i,'source':s,'master':m,'sheet_target':st,'old':old,'method':method,'delivered':delivered.isoformat(),'deps':deps}
def projection(row):return {k:row[k] for k in ('identity','source','master','sheet_target')}
def collapse(rows):
 groups={}
 for r in rows:groups.setdefault(r['key'],[]).append(r)
 result={};held=[]
 for k,rs in groups.items():
  try:
   need(all(eq(r['source'],rs[0]['source']) and eq(r['identity'],rs[0]['identity']) and eq(r['sheet_target'],rs[0]['sheet_target']) for r in rs),'conflicting_item_source');rs=sorted(rs,key=lambda x:(x['delivered'],x['method']));cur=None;seen=set()
   for r in rs:
    m=r['master'];sig=canon(m)
    if sig in seen:continue
    if cur is not None:need(r['method']=='REPLACE_SAME_ID' and eq(r['old'],cur['master']) and r['delivered']>cur['delivered'],'conflicting_master_or_unproven_revision_chain')
    seen.add(sig);cur=r
   result[k]=projection(cur)
  except Held as e:held.append({'item':k,'code':str(e)})
 return result,held
def cross_conflicts(rows,current,prior):
 # A master ID, exact audio hash or exact sheet row cannot validate two logical
 # deliveries. A previous proven baseline remains on disk if conflict arises;
 # never promote the incoming conflict or silently erase older evidence.
 indexes={};out={};sheet_rows={}
 def index(k,m,st):
  for ix in (('master_id',m['id']),('master_sha256',m['sha256'])):indexes.setdefault(ix,set()).add(k)
  row=sheet_rows.setdefault((st['sheet_id'],st['row']),{});row.setdefault(st.get('worksheet_gid'),set()).add(k)
 for dataset in (prior,current):
  for k,r in dataset.items():index(k,r['master'],r['sheet_target'])
 # Index every independently validated historical version before collapse, plus
 # the verified prior master in each reconciliation/replacement receipt.
 for r in rows:
  index(r['key'],r['master'],r['sheet_target'])
  if r['old'] is not None:index(r['key'],r['old'],r['sheet_target'])
 for ix,keys in indexes.items():
  if len(keys)>1:
   for k in keys:out.setdefault(k,set()).add(ix[0])
 for tabs in sheet_rows.values():
  allkeys=set().union(*tabs.values())
  if None in tabs and len(allkeys)>1:
   for k in allkeys:out.setdefault(k,set()).add('sheet_row')
  else:
   for keys in tabs.values():
    if len(keys)>1:
     for k in keys:out.setdefault(k,set()).add('sheet_row')
 return [{'item':k,'code':'cross_item_identity_collision','fields':sorted(v)} for k,v in sorted(out.items())]
def load_state(path,root_digest):
 if not path.exists():return None,{'schema':SCHEMA,'roots_digest':root_digest,'items':{},'cache':{},'policy_sha256':None}
 raw=read(path,MAX_STATE_BYTES);en=parse(raw);body=en.get('body');need(isinstance(body,dict) and en.get('digest')==hash_bytes(canon(body)) and body.get('schema')==SCHEMA and body.get('roots_digest')==root_digest and isinstance(body.get('items'),dict) and isinstance(body.get('cache'),dict),'invalid_or_foreign_state');return raw,body
def state_body(body):return canon({'body':body,'digest':hash_bytes(canon(body))})+b'\n'
def list_files(roots):
 out=[]
 for label,root in roots.items():
  d=root/'receipts';need(d.is_dir() and not d.is_symlink() and d.resolve().parent==root,'missing_or_unsafe_receipts_directory')
  for p in sorted(d.iterdir()):
   if p.suffix.lower()=='.json':out.append((label,p.name))
 return out
def atomic_save(path,old,body,check):
 lock=path.with_name(path.name+'.lock');fd=None;tmp=None
 try:
  fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd);fd=-1
  need((read(path,MAX_STATE_BYTES) if path.exists() else None)==old,'state_changed_during_scan');check()
  if old is not None:
   bfd,bname=tempfile.mkstemp(prefix=path.name+'.pre_',suffix='.bak',dir=path.parent)
   with os.fdopen(bfd,'wb') as f:f.write(old);f.flush();os.fsync(f.fileno())
  tfd,tname=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent);tmp=Path(tname)
  with os.fdopen(tfd,'wb') as f:data=state_body(body);need(len(data)<=MAX_STATE_BYTES,'state_size_limit');f.write(data);f.flush();os.fsync(f.fileno())
  need((read(path,MAX_STATE_BYTES) if path.exists() else None)==old,'state_changed_before_replace');check();os.replace(tmp,path);tmp=None
 finally:
  if tmp is not None:tmp.unlink(missing_ok=True)
  if fd is not None:lock.unlink(missing_ok=True)
def run(a):
 z={'status':'RETIDO','verified':0,'held':0,'delta':{'added':0,'changed':0,'removed':0,'added_ids':[],'changed_ids':[],'removed_ids':[]},'errors':[],'read_only':True,'metrics':{'metadata_reads':0,'hash_checks':0,'cache_hits':0}}
 try:
  roots={k:getattr(a,k).resolve() for k in ('workspace','stage')};need(all(p.is_dir() for p in roots.values()) and roots['workspace']!=roots['stage'] and roots['workspace'] not in roots['stage'].parents and roots['stage'] not in roots['workspace'].parents,'distinct_input_roots_required');state=a.state.resolve();policy_path=a.policy.resolve();need(state!=policy_path and state.suffix=='.json' and state.parent.is_dir() and not a.state.is_symlink() and not any(state==p/'receipts' or state==p/'proofs' or p/'receipts' in state.parents or p/'proofs' in state.parents for p in roots.values()),'dedicated_state_path_required')
  pbytes=read(policy_path);ph=hash_bytes(pbytes);policy,pins=parse_policy(pbytes);rd=hash_bytes(canon({k:str(v) for k,v in roots.items()}));oldraw,old=load_state(state,rd);fingerprints={policy_path:ph};cache={};rows=[];inventory=list_files(roots);hold_ids=set()
  for label,name in sorted(set(pins)-set(inventory)):
   prior=old['cache'].get(label+':'+name,{});hold_ids.add(prior.get('row',{}).get('key',label+':'+name));z['errors'].append({'record':label+':'+name,'code':'pinned_receipt_missing'})
  for label,name in inventory:
   try:
    p=safe(roots[label],'receipts',name);b=read(p);h=hash_bytes(b);fingerprints[p]=h;z['metrics']['hash_checks']+=1;pin=pins.get((label,name));need(pin is not None and pin.get('sha256')==h,'unpinned_or_changed_receipt');key=label+':'+name;prior=old['cache'].get(key) if old.get('policy_sha256')==ph else None
    # The private checksum is not an authenticated authority. Always derive the
    # projection from current externally pinned proof bytes; cache is advisory.
    rr=verify_receipt(parse(b),roots[label],pin,policy,fingerprints);z['metrics']['metadata_reads']+=1;z['metrics']['hash_checks']+=len(rr['deps'])
    fresh={'receipt_sha256':h,'row':rr}
    if prior is not None:
     need(eq(prior,fresh),'cached_projection_disagrees_with_pinned_evidence');z['metrics']['cache_hits']+=1
    cache[key]=fresh;rows.append(rr)
   except Held as e:hold_ids.add(old['cache'].get(label+':'+name,{}).get('row',{}).get('key',label+':'+name));z['errors'].append({'record':label+':'+name,'code':str(e)})
   except (OSError,TypeError,KeyError,AttributeError,IndexError,ValueError):hold_ids.add(old['cache'].get(label+':'+name,{}).get('row',{}).get('key',label+':'+name));z['errors'].append({'record':label+':'+name,'code':'invalid_or_missing_metadata'})
  current,conflicts=collapse(rows);prev=old['items'];conflicts+=cross_conflicts(rows,current,prev);hold_ids.update(x['item'] for x in conflicts);z['errors']+=conflicts;current={k:v for k,v in current.items() if k not in hold_ids};z['verified']=len(current);add=sorted(set(current)-set(prev));rem=sorted(set(prev)-set(current));changed=sorted(k for k in set(prev)&set(current) if not eq(prev[k],current[k]));z['delta']={'added':len(add),'changed':len(changed),'removed':len(rem),'added_ids':add,'changed_ids':changed,'removed_ids':rem}
  if rem:hold_ids.update(rem);z['errors'].append({'code':'previous_verified_item_missing_or_unverifiable'})
  # A changed item needs a validated replacement linking the prior master even if the old receipt disappears.
  for k in changed:
   if not any(r['key']==k and r['method']=='REPLACE_SAME_ID' and eq(r['old'],prev[k]['master']) and eq(projection(r),current[k]) and eq(r['source'],prev[k]['source']) and eq(r['sheet_target'],prev[k]['sheet_target']) for r in rows):hold_ids.add(k);z['errors'].append({'item':k,'code':'baseline_change_without_same_id_proof'})
  z['held']=len(hold_ids)
  if a.save_state:
   need(not z['held'] and not z['errors'],'save_blocked_by_held_or_errors');need(add==sorted(a.expect_added) and changed==sorted(a.expect_changed) and not rem,'unexpected_delta')
   body={'schema':SCHEMA,'roots_digest':rd,'items':current,'cache':cache,'policy_sha256':ph}
   if oldraw is None or not eq(body,old):
    def check():
     need(inventory==list_files(roots),'receipt_inventory_changed');need(all(hash_bytes(read(p))==h for p,h in fingerprints.items()),'metadata_changed_before_save')
    atomic_save(state,oldraw,body,check);z['read_only']=False
  z['status']='OK' if not z['errors'] and not z['held'] else 'RETIDO';return z,0 if z['status']=='OK' else 2
 except Held as e:z['errors'].append({'code':str(e)});return z,2
 except (OSError,TypeError,KeyError,AttributeError,IndexError,ValueError):z['errors'].append({'code':'invalid_state_policy_or_io'});return z,2
def main(argv=None):
 ap=argparse.ArgumentParser(description=__doc__)
 for k in ('workspace','stage','state','policy'):ap.add_argument('--'+k,type=Path,required=True)
 ap.add_argument('--save-state',action='store_true');ap.add_argument('--expect-added',action='append',default=[]);ap.add_argument('--expect-changed',action='append',default=[]);a=ap.parse_args(argv);z,rc=run(a);print(json.dumps(z,separators=(',',':'),ensure_ascii=True));return rc
if __name__=='__main__':sys.exit(main())
