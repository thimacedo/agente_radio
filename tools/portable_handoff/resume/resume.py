"""Read-only resume review. No launch, connector, VoiceStudio, kill or unload."""
import argparse, ctypes, datetime as dt, hashlib, json, os, pathlib, re, shutil, socket, sys, tempfile
V=1
class Block(ValueError):pass
def require(x,reason):
 if not x:raise Block(reason)
def exact(v,keys,label):
 require(type(v) is dict and set(v)==set(keys),label+' schema mismatch')
 require(type(v.get('schema_version')) is int and v['schema_version']==V,label+' version mismatch')
def integer(x):return type(x) is int and x>=0
def nonempty(x):return type(x) is str and bool(x.strip())
def unique_pairs(pairs):
 d={}
 for k,v in pairs:
  require(k not in d,'duplicate JSON key');d[k]=v
 return d
def parse(text):return json.loads(text,object_pairs_hook=unique_pairs)
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def issha(x):return type(x) is str and bool(re.fullmatch('[a-f0-9]{64}',x))
def stamp(x):
 require(type(x) is str,'timestamp malformed')
 try:t=dt.datetime.fromisoformat(x.replace('Z','+00:00'))
 except ValueError:raise Block('timestamp malformed')
 require(t.tzinfo is not None and t.utcoffset()==dt.timedelta(0),'UTC timestamp required')
 return t
def fresh(x,now,age):
 t=stamp(x);require(0<=(now-t).total_seconds()<=age,'stale/future metadata')
 return t
def volume(p):return p.anchor.rstrip('\\/').casefold() or '/'
def safe(p,allowed):
 v=volume(p);require((v=='/' or re.fullmatch('[a-z]:',v)) and v not in ('e:','e') and v in {str(a).rstrip('\\/').casefold() or '/' for a in allowed},'unsafe/unapproved volume')
def no_links(p):
 for q in (*reversed(p.parents),p):
  try:st=q.lstat()
  except FileNotFoundError:continue
  require(not q.is_symlink() and not (getattr(st,'st_file_attributes',0) & 0x400),'symlink/reparse path forbidden')
def within(root,relative,allowed,exist=True):
 require(nonempty(relative),'empty path'); p=pathlib.Path(relative)
 require(not p.is_absolute() and not p.drive and all(s not in ('..','') and ':' not in s for s in p.parts),'path escape')
 q=root/p; safe(q,allowed);no_links(q)
 q=q.resolve(strict=exist);safe(q,allowed);require(q==root or q.is_relative_to(root),'path outside workspace')
 return q
def result(status,error=None,**extra):
 return {'schema_version':V,'status':status,'read_only':True,'authorizes_dispatch':False,'errors':[error] if error else [],**extra}
def win_probe(pid):
 if os.name!='nt':raise Block('local process identity adapter unavailable')
 class FT(ctypes.Structure):_fields_=[('lo',ctypes.c_ulong),('hi',ctypes.c_ulong)]
 k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong];k.OpenProcess.restype=ctypes.c_void_p
 h=k.OpenProcess(0x1000,False,pid)
 if not h:
  if ctypes.get_last_error()==87:return 'absent',None
  raise Block('process identity unavailable')
 try:
  code=ctypes.c_ulong()
  require(k.GetExitCodeProcess(ctypes.c_void_p(h),ctypes.byref(code)),'process status unavailable')
  if code.value!=259:return 'absent',None
  a,b,c,d=FT(),FT(),FT(),FT();require(k.GetProcessTimes(ctypes.c_void_p(h),ctypes.byref(a),ctypes.byref(b),ctypes.byref(c),ctypes.byref(d)),'process identity unavailable')
  return 'alive',str((a.hi<<32)|a.lo)
 finally:k.CloseHandle(ctypes.c_void_p(h))
def local_observe(c,root,lock,o):
 require(o['host'].casefold()==socket.gethostname().casefold(),'actual local host differs')
 require(os.name=='nt','local memory/process adapter unavailable')
 class MS(ctypes.Structure):
  _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),('phys',ctypes.c_ulonglong),('availphys',ctypes.c_ulonglong),('page',ctypes.c_ulonglong),('availpage',ctypes.c_ulonglong),('virt',ctypes.c_ulonglong),('availvirt',ctypes.c_ulonglong),('avail_ext',ctypes.c_ulonglong)]
 m=MS();m.length=ctypes.sizeof(m);require(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)),'memory unavailable')
 require(m.availphys>=c['min_ram_bytes'] and m.availpage>=c['min_commit_bytes'] and shutil.disk_usage(root).free>=c['min_free_bytes'],'actual memory/storage margin insufficient')
 require(lock.exists()==o['lock_present'],'lock observation differs')
 if lock.exists():
  require(lock.is_file() and lock.stat().st_size<=4096,'lock unreadable')
  lease=parse(lock.read_text(encoding='utf-8-sig'))
  require(type(lease) is dict and set(lease)=={'pid','pid_identity','lease_id','queue_id','stage','host'},'lock format not verifiable')
  require(all(lease[k]==o[k] for k in ('pid','pid_identity','lease_id','queue_id','stage','host')),'lock lease identity differs')
  s,i=win_probe(o['pid']);require(s=='alive' and i==o['pid_identity'],'stale/reused runtime PID')
  return
 if o['pid'] is not None:
  s,i=win_probe(o['pid']);require(s=='absent','process active or reused without lock')
 # There is no authorized native model/runner scan source in this generic
 # package. Never claim live idle solely from absence of a lock.
 raise Block('native runtime idle cannot be independently verified by local adapter')
def assess(c,k,o,now=None):
 try:
  now=now or dt.datetime.now(dt.timezone.utc)
  exact(c,['schema_version','mode','workspace','stage','host','queue_id','scope','allowed_scopes','safe_volumes','min_ram_bytes','min_commit_bytes','min_free_bytes','max_age_seconds','lock_path','required_proofs','refresh_output'],'config')
  exact(k,['schema_version','host','stage','queue_id','scope','created_at_utc','expires_at_utc','source','drive','proofs'],'checkpoint')
  exact(o,['schema_version','host','stage','queue_id','captured_at_utc','adapter','pid','pid_identity','lease_id','lock_present','ram_bytes','commit_bytes','free_bytes','process_status'],'observation')
  require(c['mode'] in ('synthetic','local') and o['adapter']==c['mode'],'adapter mode mismatch')
  require(all(nonempty(c[x]) for x in ('workspace','stage','host','queue_id','scope','lock_path','refresh_output')),'missing config identity')
  require(type(c['allowed_scopes']) is list and c['scope'] in c['allowed_scopes'] and c['scope'] in ('CREATE_REVIEW','SAME_ID_REVIEW','SYNTHESIS_REVIEW'),'scope unapproved/unknown')
  require(type(c['safe_volumes']) is list and c['safe_volumes'] and all(nonempty(v) for v in c['safe_volumes']),'safe volumes absent')
  require(all(integer(c[x]) and c[x]>0 for x in ('min_ram_bytes','min_commit_bytes','min_free_bytes','max_age_seconds')) and c['max_age_seconds']<=900,'invalid thresholds')
  root=pathlib.Path(c['workspace']);require(root.is_absolute(),'workspace absolute required');safe(root,c['safe_volumes']);no_links(root);root=root.resolve(strict=True);safe(root,c['safe_volumes']);require(root.is_dir(),'workspace not directory')
  stage=within(root,c['stage'],c['safe_volumes']);require(stage.is_dir(),'stage not directory')
  lock=within(root,c['lock_path'],c['safe_volumes'],False);require(lock.is_relative_to(stage),'lock outside stage')
  refresh_path=within(root,c['refresh_output'],c['safe_volumes'],False);require(refresh_path.is_relative_to(stage) and refresh_path!=lock and refresh_path.with_name(refresh_path.name+'.lock')!=lock,'invalid refresh/runtime lock alias')
  require(all(k[x]==c[x] for x in ('stage','host','queue_id','scope')) and all(o[x]==c[x] for x in ('stage','host','queue_id')),'host/stage/queue identity mismatch')
  created=fresh(k['created_at_utc'],now,c['max_age_seconds']);expires=stamp(k['expires_at_utc']);require(created<expires and now<expires and (expires-created).total_seconds()<=c['max_age_seconds'],'checkpoint expired/invalid TTL')
  fresh(o['captured_at_utc'],now,c['max_age_seconds'])
  s=k['source'];require(type(s) is dict and set(s)=={'id','revision','sha256','provenance','captured_at_utc'} and all(nonempty(s[x]) for x in ('id','revision')) and issha(s['sha256']) and s['provenance']=='authenticated_source_readback','source metadata missing/unknown');fresh(s['captured_at_utc'],now,c['max_age_seconds'])
  d=k['drive'];require(type(d) is dict and set(d)=={'scope','provenance','permission','inventory_complete','captured_at_utc','target_id','target_revision','target_sha256'} and d['scope']==c['scope'] and d['provenance']=='authorized_connector_readback' and d['permission'] in ('review_only','write_observed') and d['inventory_complete'] is True,'Drive metadata/permission/inventory missing or unknown');fresh(d['captured_at_utc'],now,c['max_age_seconds'])
  if c['scope']=='SAME_ID_REVIEW':require(nonempty(d['target_id']) and nonempty(d['target_revision']) and issha(d['target_sha256']),'same-ID target identity/revision/hash missing')
  else:require(all(d[x] is None for x in ('target_id','target_revision','target_sha256')),'unexpected incumbent target for non-same-ID scope')
  roles=c['required_proofs'];require(type(roles) is list and len(roles)==len(set(roles)) and all(nonempty(v) for v in roles) and {'source','plan'}<=set(roles),'invalid required proofs')
  if c['scope'] in ('CREATE_REVIEW','SAME_ID_REVIEW'):require({'gate','candidate'}<=set(roles),'gate/candidate proof required')
  if c['scope']=='SAME_ID_REVIEW':require('backup' in roles,'backup proof required')
  require(type(k['proofs']) is list,'proofs missing')
  seen=set();physical=set();paths=set();refs={}
  for p in k['proofs']:
   require(type(p) is dict and set(p)=={'role','path','sha256','bytes'} and p['role'] in roles and p['role'] not in seen and issha(p['sha256']) and integer(p['bytes']) and 0<p['bytes']<=100_000_000,'proof metadata invalid')
   f=within(root,p['path'],c['safe_volumes']);require(f.is_file() and f.stat().st_size==p['bytes'] and digest(f)==p['sha256'],'proof file bytes/hash mismatch')
   st=f.stat();ident=(st.st_dev,st.st_ino);require(f not in paths and ident not in physical,'proof roles alias same path/physical file'); paths.add(f);physical.add(ident);refs[p['role']]=(p,f)
   if p['role']=='source':require(p['sha256']==s['sha256'],'source metadata hash differs from exact source proof')
   seen.add(p['role'])
  require(seen==set(roles),'required proof missing')
  bind={x:k[x] for x in ('schema_version','host','stage','queue_id','scope')};bind.update(source_id=s['id'],source_revision=s['revision'],source_sha256=s['sha256'],target_id=d['target_id'],target_revision=d['target_revision'],target_sha256=d['target_sha256'])
  require(refs['plan'][1].stat().st_size<=1_000_000,'plan descriptor too large');plan=parse(refs['plan'][1].read_text(encoding='utf-8-sig'));exact(plan,bind,'plan descriptor');require(plan==bind,'plan descriptor/source/target identity mismatch')
  if 'gate' in refs:
   require(refs['gate'][1].stat().st_size<=1_000_000 and 'candidate' in refs,'gate descriptor/candidate missing');expected_gate={**bind,'decision':'PASS','plan_sha256':refs['plan'][0]['sha256'],'candidate_sha256':refs['candidate'][0]['sha256']};gate=parse(refs['gate'][1].read_text(encoding='utf-8-sig'));exact(gate,expected_gate,'gate descriptor');require(gate==expected_gate,'gate descriptor/source/target/candidate mismatch')
  if c['scope']=='SAME_ID_REVIEW':require(refs['backup'][0]['sha256']==d['target_sha256'],'backup differs from incumbent hash')
  require(refresh_path not in paths and refresh_path.with_name(refresh_path.name+'.lock') not in paths,'checkpoint output/adjacent lock overlaps proof')
  require(type(o['lock_present']) is bool and all(integer(o[x]) for x in ('ram_bytes','commit_bytes','free_bytes')),'runtime metadata malformed')
  require(all(o[x]>=c[y] for x,y in [('ram_bytes','min_ram_bytes'),('commit_bytes','min_commit_bytes'),('free_bytes','min_free_bytes')]),'memory/storage margin insufficient')
  pid=o['pid'];require(pid is None or integer(pid) and pid>0,'PID invalid')
  if o['lock_present']:
   require(pid is not None and nonempty(o['pid_identity']) and nonempty(o['lease_id']) and o['process_status']=='alive','stale/reused/unverified active lease')
  else:
   require(pid is None and o['pid_identity'] is None and o['lease_id'] is None and o['process_status']=='absent','runtime ambiguous without lock')
  if c['mode']=='local':local_observe(c,root,lock,o)
  return result('ACTIVE_NO_START' if o['lock_present'] else 'READY_FOR_REVIEW',mode=c['mode'],evidence_authentication='caller supplied; not authenticated by this tool')
 except (Block,ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError) as e:
  return result('BLOCKED',str(e) if type(e) is Block else type(e).__name__)
def refresh(c,k,o,output,expected=None,now=None,reserved=()):
 r=assess(c,k,o,now)
 if r['status']=='BLOCKED':return r
 lockfd=None; temp=None; lock=None
 try:
  root=pathlib.Path(c['workspace']).resolve(strict=True);dest=within(root,c['refresh_output'],c['safe_volumes'],False)
  op=pathlib.Path(output);require(op.is_absolute(),'explicit output absolute required');safe(op,c['safe_volumes']);no_links(op);require(op.resolve()==dest,'explicit output differs from pinned path')
  require(all(within(root,x['path'],c['safe_volumes'])!=dest for x in k['proofs']),'checkpoint output overlaps proof')
  require(dest.parent.is_dir(),'output parent absent');lock=dest.with_name(dest.name+'.lock');no_links(lock)
  runtime_lock=within(root,c['lock_path'],c['safe_volumes'],False);protected=[runtime_lock]+[within(root,x['path'],c['safe_volumes']) for x in k['proofs']]+[pathlib.Path(x).resolve(strict=True) for x in reserved]
  for v in (dest,lock):
   require(all(v!=q and not (v.exists() and q.exists() and os.path.samefile(v,q)) for q in protected),'output/adjacent lock aliases runtime/proof/input')
  lockfd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
  if dest.exists():
   require(issha(expected) and digest(dest)==expected,'existing checkpoint requires matching previous hash')
   prior=parse(dest.read_text(encoding='utf-8-sig'));exact(prior,k,'existing checkpoint');require(all(prior[x]==k[x] for x in ('schema_version','host','stage','queue_id','scope')),'existing checkpoint identity/schema mismatch')
  else:require(expected is None,'previous checkpoint absent')
  # No TTL extension, no authority elevation. Exact validated checkpoint.
  fd,temp=tempfile.mkstemp(prefix=dest.name+'.',suffix='.tmp',dir=dest.parent)
  with os.fdopen(fd,'w',encoding='utf8') as f:json.dump(k,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
  os.replace(temp,dest);temp=None
  return {**r,'read_only':False,'checkpoint_written':True,'checkpoint_sha256':digest(dest)}
 except (Block,ValueError,TypeError,OSError) as e:return result('BLOCKED',str(e) if type(e) is Block else type(e).__name__)
 finally:
  if temp is not None:
   try:os.unlink(temp)
   except OSError:pass
  if lockfd is not None:
   os.close(lockfd)
   try:os.unlink(lock)
   except OSError:pass
def main():
 ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['check','refresh']);ap.add_argument('--config',required=True,type=pathlib.Path);ap.add_argument('--checkpoint',required=True,type=pathlib.Path);ap.add_argument('--observation',required=True,type=pathlib.Path);ap.add_argument('--output',type=pathlib.Path);ap.add_argument('--expected-previous-sha256');a=ap.parse_args()
 try:
  def load(p):
   require(p.is_absolute() and volume(p) not in ('e:','e') and not p.anchor.startswith('\\\\'),'input path unsafe or non-absolute')
   no_links(p);q=p.resolve(strict=True);require(volume(q) not in ('e:','e') and not q.anchor.startswith('\\\\'),'resolved input path unsafe')
   require(q.is_file() and q.stat().st_size<=1_000_000,'input too large/not file')
   return parse(q.read_text(encoding='utf-8-sig'))
  c=load(a.config);root=pathlib.Path(c['workspace']);require(root.is_absolute(),'workspace absolute required');safe(root,c['safe_volumes']);no_links(root);root=root.resolve(strict=True);safe(root,c['safe_volumes'])
  for inp in (a.config,a.checkpoint,a.observation):
   require(inp.is_absolute(),'input absolute required');safe(inp,c['safe_volumes']);no_links(inp);q=inp.resolve(strict=True);safe(q,c['safe_volumes']);require(q.is_relative_to(root),'input outside workspace')
  k,o=map(load,(a.checkpoint,a.observation))
  if a.mode=='check':
   require(a.output is None and a.expected_previous_sha256 is None,'check has no write options');r=assess(c,k,o)
  else:
   require(a.output is not None,'explicit output required');r=refresh(c,k,o,a.output,a.expected_previous_sha256,reserved=(a.config,a.checkpoint,a.observation))
 except (Block,ValueError,OSError,TypeError,KeyError) as e:r=result('BLOCKED',str(e) if type(e) is Block else type(e).__name__)
 print(json.dumps(r,sort_keys=True));return {'READY_FOR_REVIEW':0,'ACTIVE_NO_START':3,'BLOCKED':2}[r['status']]
if __name__=='__main__':sys.exit(main())





