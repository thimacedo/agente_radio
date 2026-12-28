"""Fail-closed local publication metadata guard. No I/O except supplied JSON."""
import argparse, datetime, hashlib, json, re, sys, unicodedata
from pathlib import Path
FOLDER='application/vnd.google-apps.folder'
WEEK=('SEG','TER','QUA','QUI','SEX','SAB','DOM')
MONTH=('JANEIRO','FEVEREIRO','MARCO','ABRIL','MAIO','JUNHO','JULHO','AGOSTO','SETEMBRO','OUTUBRO','NOVEMBRO','DEZEMBRO')
SHA=re.compile(r'[0-9a-fA-F]{64}')
MASTER=re.compile(r'^BOLETIM_RADIO_TJRN_(\d{2})_(\d{2})_(\d{4})_B0*([1-9]\d*)__[^/\\]+\.mp3$',re.I)
def require(x,reason):
    if not x:raise ValueError(reason)
def uid(s):return isinstance(s,str) and bool(re.fullmatch(r'[A-Za-z0-9_-]{10,}',s))
def normalized(s):return unicodedata.normalize('NFKC',s).casefold().strip()
def sha(s):return isinstance(s,str) and bool(SHA.fullmatch(s))
def same_sha(a,b):return sha(a) and sha(b) and a.lower()==b.lower()
def master_key(name):
    m=MASTER.fullmatch(name) if isinstance(name,str) else None
    if not m:return None
    d,mo,y,n=map(int,m.groups())
    try:return datetime.date(y,mo,d),n
    except ValueError:return None
def equivalent_key(name):
    m=re.match(r'^BOLETIM_RADIO_TJRN_(\d{2})_(\d{2})_(\d{4})_B0*([1-9]\d*)(?:[^0-9]|$)',name,re.I)
    if not m:return None
    d,mo,y,n=map(int,m.groups())
    try:return datetime.date(y,mo,d),n
    except ValueError:return None
def parents(meta):
    p=meta.get('parents');require(isinstance(p,list) and len(p)==1 and uid(p[0]),'exact single parent required');return p[0]
def active_queries(chain):
    esc=lambda x:x.replace('\\','\\\\').replace("'","\\'")
    root=f"name = '{esc(chain[0]['name'])}'"
    clauses=[root]+[f"(name = '{esc(f['name'])}' and '{chain[i-1]['id']}' in parents)" for i,f in enumerate(chain[1:5],1)]+[f"'{f['id']}' in parents" for f in chain[4:6]]
    return {'trashed = false and ('+' or '.join(clauses)+')','trashed = false and '+root}
def active_index(chain,proofs):
    valid=active_queries(chain);out={}
    for e in proofs:
        require(e.get('source')=='google_drive_search' and e.get('is_error') is False and e.get('query') in valid and isinstance(e.get('results'),list),'invalid active search evidence')
        for x in e['results']:
            require(uid(x.get('id')) and isinstance(x.get('title'),str) and x.get('mime_type')==FOLDER,'active evidence malformed')
            prior=out.get(x['id']);require(prior is None or prior==x,'conflicting active evidence');out[x['id']]=x
    return out
def trash_status(meta):
    value=meta.get('trashed');require(value is None or type(value) is bool,'trash status malformed');return value
def folder(meta,active):
    require(isinstance(meta,dict) and uid(meta.get('id')) and isinstance(meta.get('name'),str) and meta.get('mimeType')==FOLDER,'folder metadata incomplete or invalid')
    status=trash_status(meta);require(status is not True,'trashed folder')
    if status is not False:
        x=active.get(meta['id'],{});require(x.get('title')==meta['name'] and x.get('mime_type')==FOLDER and (not meta.get('parents') or x.get('parent_ids')==meta['parents']),'folder active status unproven')
def bytes_num(value):
    return int(value) if (type(value) is int or isinstance(value,str) and value.isdecimal()) and int(value)>0 else None
def complete(pages,parent,active):
    require(isinstance(pages,list) and pages,'listing absent');expected=None;seen_tokens=set();seen=set();out=[]
    for i,page in enumerate(pages):
        require(isinstance(page,dict) and page.get('parent_id')==parent and 'request_token' in page and page['request_token']==expected and 'next_token' in page and page.get('unfiltered') is True and page.get('incompleteSearch') is False,'listing parent/filter/page mismatch')
        require(i==0 or expected is not None,'unexpected page after terminal')
        files=page.get('files');require(isinstance(files,list),'missing listing files')
        for f in files:
            require(isinstance(f,dict) and uid(f.get('id')) and isinstance(f.get('name'),str) and parents(f)==parent and f['id'] not in seen and isinstance(f.get('mimeType'),str),'listing metadata/duplicate id invalid')
            if f['mimeType']==FOLDER:folder(f,active)
            else:trash_status(f)
            seen.add(f['id']);out.append(f)
        expected=page['next_token'];require(expected is None or (isinstance(expected,str) and bool(expected) and expected not in seen_tokens),'pagination cycle/token invalid');seen_tokens.add(expected)
    require(expected is None,'listing incomplete: next page outstanding');return out
def pre(policy,request):
    m=request.get('master',{});key=master_key(m.get('name'));require(key is not None,'master name malformed');day,num=key
    require(m.get('date')==day.isoformat() and type(m.get('number')) is int and m['number']==num and sha(m.get('sha256')) and type(m.get('bytes')) is int and m['bytes']>0,'master identity/date/hash/bytes mismatch')
    chain=request.get('chain');require(isinstance(chain,list) and len(chain)==6,'canonical root/year/program/audio/month/day chain required')
    active=active_index(chain,request.get('active_search_evidence',[]))
    for f in chain:folder(f,active)
    root,year,program,audio,month,leaf=chain
    year_policy=policy.get('years',{}).get(str(day.year),{});pins=year_policy.get('ancestors');month_policy=year_policy.get('months',{}).get(f'{day.month:02d}',{})
    require(isinstance(pins,list) and len(pins)==4,'canonical ancestors not pinned')
    for f,pin in zip(chain[:4],pins):
        require(uid(pin.get('id')) and f['id']==pin['id'] and f['name']==pin.get('name'),'canonical ancestor mismatch')
    require(year['name']==f'00_PRODUCAO_{day.year}' and program['name']=='01_BOLETINS_DIARIOS' and audio['name']=='03_AUDIOS_RADIO','canonical year/program/audio names mismatch')
    month_abbr=('JAN','FEV','MAR','ABR','MAI','JUN','JUL','AGO','SET','OUT','NOV','DEZ')
    expected_month=f'{day.month:02d} - {month_abbr[day.month-1]} - {day.year%100:02d}'
    require(uid(month_policy.get('id')) and month['id']==month_policy['id'] and month['name']==month_policy.get('name')==expected_month,'month/year identity mismatch')
    for parent,child in zip(chain,chain[1:]):require(parents(child)==parent['id'],'wrong folder lineage')
    expected=f'{day.day:02d} {day.month:02d} - {WEEK[day.weekday()]}'
    require(leaf['name']==expected,'wrong destination date/weekday/name')
    require(request.get('destination_id')==leaf['id'],'destination id differs from leaf')
    siblings=complete(request.get('month_pages'),month['id'],active);matches=[x for x in siblings if normalized(x['name'])==normalized(expected)]
    require(len(matches)==1 and matches[0]['id']==leaf['id'] and matches[0]['mimeType']==FOLDER,'ambiguous or missing day in complete month listing')
    contents=complete(request.get('destination_pages'),leaf['id'],active)
    for f in contents:
        if f['name'].casefold().endswith('.mp3') or f['mimeType'].startswith('audio/'):
            require(sha(f.get('sha256Checksum')) and bytes_num(f.get('size')),'audio listing lacks checksum/bytes')
        require(normalized(f['name'])!=normalized(m['name']) and equivalent_key(f['name'])!=key and not same_sha(f.get('sha256Checksum'),m['sha256']),'equivalent master already exists')
    return {'ok':True,'stage':'PRE_PUBLICACAO','date':day.isoformat(),'number':num,'destination_checked':expected,'proof_sha256':hashlib.sha256(json.dumps({'policy':policy,'request':request},sort_keys=True,separators=(',',':')).encode()).hexdigest()}
def post(policy,request,readback):
    proof=pre(policy,request);m=request['master'];rb=readback.get('file',{});uid_expected=readback.get('uploaded_id')
    require(readback.get('pre_proof_sha256')==proof['proof_sha256'],'preflight receipt mismatch')
    require(uid_expected not in {f['id'] for page in request['destination_pages'] for f in page['files']},'readback id existed before upload')
    require(uid(uid_expected) and rb.get('id')==uid_expected and rb.get('name')==m['name'] and rb.get('mimeType')=='audio/mpeg' and trash_status(rb) is not True and parents(rb)==request['destination_id'] and same_sha(rb.get('sha256Checksum'),m['sha256']),'post-readback id/name/parent/sha mismatch')
    size=rb.get('size');require(bytes_num(size)==m['bytes'],'post-readback bytes mismatch')
    active=active_index(request['chain'],request.get('active_search_evidence',[]))
    current=complete(readback.get('destination_pages'),request['destination_id'],active);matches=[x for x in current if x['id']==uid_expected]
    require(len(matches)==1,'post upload not present uniquely in current complete listing')
    found=matches[0];require(found['name']==rb['name'] and found.get('mimeType')==rb['mimeType']=='audio/mpeg' and found.get('trashed') is not True and same_sha(found.get('sha256Checksum'),m['sha256']) and bytes_num(found.get('size'))==m['bytes'],'post listing readback mismatch')
    for f in current:
        if f['id']!=uid_expected:
            if f['name'].casefold().endswith('.mp3') or f['mimeType'].startswith('audio/'):require(sha(f.get('sha256Checksum')) and bytes_num(f.get('size')),'post audio listing lacks checksum/bytes')
            require(normalized(f['name'])!=normalized(m['name']) and equivalent_key(f['name'])!=master_key(m['name']) and not same_sha(f.get('sha256Checksum'),m['sha256']),'post duplicate detected')
    return {**proof,'stage':'POS_READBACK','trash_status':'verified_false' if rb.get('trashed') is False and found.get('trashed') is False else 'unknown_new_create_and_list_proof'}
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['pre','post']);p.add_argument('policy',type=Path);p.add_argument('request',type=Path);p.add_argument('--readback',type=Path);a=p.parse_args()
    try:
        read=lambda x:json.loads(x.read_text(encoding='utf-8-sig'))
        result=pre(read(a.policy),read(a.request)) if a.mode=='pre' else post(read(a.policy),read(a.request),read(a.readback));print(json.dumps(result));return 0
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,OSError) as e:
        print(json.dumps({'ok':False,'error':str(e) if type(e) is ValueError else type(e).__name__}));return 2
if __name__=='__main__':sys.exit(main())