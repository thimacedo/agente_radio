"""V3 optional monthly pre-synthesis/upload existence guard; metadata only."""
import argparse, datetime as dt, json, re, sys
from pathlib import Path
from guard_publicacao_radio import FOLDER, WEEK, active_index, folder, parents, complete, equivalent_key, same_sha, sha, uid, require, normalized, trash_status

def complete_scope(pages,parent,active):
    """Direct-child connector scope proof, without fabricating parent_ids."""
    require(isinstance(pages,list) and pages,'listing absent');expected=None;tokens=set();seen=set();out=[]
    for i,p in enumerate(pages):
        require(p.get('parent_id')==parent and 'request_token' in p and p['request_token']==expected and 'next_token' in p and p.get('unfiltered') is True and p.get('incompleteSearch') is False,'listing parent/filter/page mismatch')
        require(i==0 or expected is not None,'unexpected page after terminal')
        require(isinstance(p.get('files'),list),'missing listing files')
        for f in p['files']:
            require(uid(f.get('id')) and isinstance(f.get('name'),str) and isinstance(f.get('mimeType'),str) and f['id'] not in seen,'listing file metadata invalid')
            if f.get('parents') is not None:require(parents(f)==parent,'listing parent mismatch')
            else:require(p.get('parent_scope_proof')=='google_drive_list_folder_page_direct_child','missing direct child scope proof')
            if f['mimeType']==FOLDER:
                folder(f,active)
                if f.get('parents') is None:require(active.get(f['id'],{}).get('parent_ids')==[parent],'folder parent proof missing')
            else:trash_status(f)
            seen.add(f['id']);out.append(f)
        expected=p['next_token'];require(expected is None or (isinstance(expected,str) and bool(expected) and expected not in tokens),'pagination cycle');tokens.add(expected)
    require(expected is None,'listing incomplete');return out

def assess(policy,target,snapshot,now=None,max_age=900):
    now=now or dt.datetime.now(dt.timezone.utc)
    day=dt.date.fromisoformat(target['date']);n=target['number'];require(type(n) is int and n>0,'invalid target number')
    name=target.get('name');h=target.get('sha256');key=(day,n)
    if name:require(equivalent_key(name)==key,'target name/date/number mismatch')
    if h:require(sha(h),'invalid target hash')
    chain=snapshot['chain'];require(len(chain)==6,'canonical chain required')
    active=active_index(chain,snapshot.get('active_search_evidence',[]))
    for x in chain:folder(x,active)
    year=policy['years'][str(day.year)];month=year['months'][f'{day.month:02d}'];pins=year['ancestors']
    require(len(pins)==4 and all(x['id']==p['id'] and x['name']==p['name'] for x,p in zip(chain[:4],pins)),'ancestor policy mismatch')
    require(chain[4]['id']==month['id'] and chain[4]['name']==month['name'],'month policy mismatch')
    for p,c in zip(chain,chain[1:]):require(parents(c)==p['id'],'lineage mismatch')
    require(snapshot.get('source')=='google_drive_list_folder_page' and snapshot.get('month_id')==month['id'],'inventory provenance mismatch')
    observed=dt.datetime.fromisoformat(snapshot['captured_at'].replace('Z','+00:00'));require(observed.tzinfo is not None,'inventory timestamp timezone missing')
    age=(now-observed).total_seconds();require(age>=0,'future snapshot')
    monthly=complete_scope(snapshot.get('month_pages'),month['id'],active)
    dirs={x['id']:x for x in monthly if x['mimeType']==FOLDER}
    require(chain[5]['name']==f'{day.day:02d} {day.month:02d} - {WEEK[day.weekday()]}' and chain[5]['id'] in dirs,'target leaf/date absent in month inventory')
    scans=snapshot.get('day_pages',{});require(isinstance(scans,dict) and set(scans)<=set(dirs),'unknown day inventory')
    all_files=[(x,'MENSAL_DIRETO') for x in monthly if x['mimeType']!=FOLDER];nested=False
    for did,pages in scans.items():
        found=complete_scope(pages,did,active)
        nested |= any(x['mimeType']==FOLDER for x in found)
        all_files.extend((x,'DIA_DESTINO' if did==chain[5]['id'] else 'OUTRO_DIA') for x in found if x['mimeType']!=FOLDER)
    seen=set();matches=[];unknown=0;missing_hash=0
    for x,where in all_files:
        require(x['id'] not in seen,'duplicate id across inventory folders');seen.add(x['id'])
        if not (x['name'].casefold().endswith('.mp3') or x['mimeType'].startswith('audio/')):continue
        k=equivalent_key(x['name']);same_name=bool(name and normalized(name)==normalized(x['name']));same_hash=same_sha(h,x.get('sha256Checksum'))
        if k==key or same_name or same_hash:matches.append({'location':where,'identity_match':k==key,'name_match':same_name,'sha_match':same_hash,'id':x['id']})
        if not k:unknown+=1
        if h and not sha(x.get('sha256Checksum')):missing_hash+=1
    fresh=age<=max_age and snapshot.get('serial_guarded_since_capture') is True
    if matches:return {'status':'MASTER_EXISTENTE_RETER','ok':False,'match_count':len(matches),'matches':matches,'snapshot_fresh':fresh,'action':'gate existing master, never synthesize or upload duplicate'}
    complete_inventory=set(scans)==set(dirs) and not nested
    if not (fresh and complete_inventory) or unknown or missing_hash:return {'status':'N/D','ok':False,'match_count':0,'snapshot_fresh':fresh,'complete':complete_inventory,'unknown_audio_identity':unknown,'missing_hash':missing_hash,'action':'no absence claim; refresh or human decision'}
    return {'status':'SEM_EQUIVALENTE_NO_INVENTARIO','ok':True,'match_count':0,'snapshot_fresh':True,'complete':True,'files_examined':len(all_files)}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('policy',type=Path);ap.add_argument('target',type=Path);ap.add_argument('snapshot',type=Path);ap.add_argument('--max-age-seconds',type=int,default=900);a=ap.parse_args()
    try:
        require(0<a.max_age_seconds<=3600,'max age must be 1..3600 seconds');read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'));r=assess(read(a.policy),read(a.target),read(a.snapshot),max_age=a.max_age_seconds);print(json.dumps(r));return 0 if r['ok'] else 3 if r['status']=='MASTER_EXISTENTE_RETER' else 2
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,OSError) as e:print(json.dumps({'status':'N/D','ok':False,'error':str(e) if type(e) is ValueError else type(e).__name__}));return 2
if __name__=='__main__':sys.exit(main())