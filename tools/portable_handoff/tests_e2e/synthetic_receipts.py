"""Independent fictional receipt generator for actual reconciliation CLI tests."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone

from harness import read_json, sha, write_json


def receipt(h, tag='alpha', number=41, method='CREATE', previous=None, root='workspace', master_override=None,
            source_override=None, candidate_override=None, sheet_target_override=None):
    rootpath = h.workspace if root == 'workspace' else h.stage
    identity = {'program': 'BOLETIM', 'date': '2026-01-01', 'number': number}
    source = {'id': f'synthetic-source-{number}', 'revision': 'synthetic-source-rev-A', 'sha256': 'a'*64}
    if source_override is not None:
        source=deepcopy(source_override)
    master = {'id': f'synthetic-master-{number}', 'name': f'synthetic-master-{number}.mp3', 'parent': 'synthetic-day-folder',
              'sha256': 'b'*64, 'bytes': 101, 'mime': 'audio/mpeg', 'revision': 'synthetic-master-rev-A',
              'acl_sha256': 'd'*64, 'acl_count': 3}
    if master_override is not None:
        master = deepcopy(master_override)
    old = None
    if method == 'REPLACE_SAME_ID':
        old = deepcopy(previous['master'] if previous else master)
        master = {**old, 'sha256': 'e'*64, 'bytes': 103, 'revision': 'synthetic-master-rev-B'}
        if candidate_override is not None:
            master.update(candidate_override)
    elif method == 'RECONCILE':
        old = deepcopy(master)
    sheet_target=deepcopy(sheet_target_override) if sheet_target_override is not None else {'sheet_id':'synthetic_sheet_id','row':number+1}
    common = {'identity': identity, 'source': source, 'master': master, 'sheet_target':sheet_target}
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    if method == 'REPLACE_SAME_ID':
        t0 += timedelta(minutes=10)
    t = lambda seconds: (t0 + timedelta(seconds=seconds)).isoformat()

    def proof(kind, obj):
        path = write_json(rootpath / 'proofs' / f'{tag}_{kind}.json', obj)
        return {'file': path.name, 'sha256': sha(path)}

    backup = proof('backup', {'schema': 'radio_backup_v1', 'identity': identity, 'master': old, 'verified': True, 'preserved': True}) if method == 'REPLACE_SAME_ID' else None
    evidence = [proof(kind, {'schema': 'radio_evidence_v1', **common, 'kind': kind, 'decision': 'PASS'}) for kind in ('TECHNICAL', 'EDITORIAL')]
    gate = proof('gate', {'schema': 'radio_gate_v1', **common, 'decision': 'APPROVED', 'independent': True,
                          'technical_pass': True, 'decode_pass': True, 'editorial_pass': True, 'approved_at': t(120),
                          'evidence': evidence, 'old_master': old, 'backup': backup, 'repair_focal_or_justified': method=='REPLACE_SAME_ID'})
    pre = proof('preflight', {'schema': 'radio_preflight_v1', **common, 'captured_at': t(0), 'complete_scope': True,
                              'serial_guarded': True, 'lease_id': 'synthetic-lease', 'source_verified': True,
                              'local_identity_verified': True, 'history_checked': True, 'existing': [] if old is None else [old], 'backup': backup})
    before = {'status':'PENDING', 'file_name':'', 'source_id':source['id'], 'protected':'keep'}
    after = {**before, 'status':'APPROVED', 'file_name':master['name']}
    rb = proof('readback', {'schema':'radio_readback_v1', **common, 'observed_at':t(180), 'complete_scope':True, 'lease_id':'synthetic-lease',
                            'canonical_matches':[master], 'operation':{'create':int(method=='CREATE'), 'update':int(method=='REPLACE_SAME_ID')},
                            'sheet':{**sheet_target,'before':before,'after':after}, 'old_revision_preserved':method=='REPLACE_SAME_ID','old_master':old})
    record = {'schema':'radio_reconcile_receipt_v1', **common, 'method':method,'status':'COMPLETED_READBACK','gate':gate,'preflight':pre,'readback':rb,'backup':backup,'delivered_at':t(180)}
    path = write_json(rootpath/'receipts'/f'{tag}.json', record)
    policy_path=h.base/'policy.json'
    policy=read_json(policy_path) if policy_path.exists() else {'schema':'radio_reconcile_policy_v1','max_age_seconds':900,'pins':[]}
    policy['pins'].append({'root':root,'file':path.name,'sha256':sha(path),'gate':gate,'preflight':pre,'readback':rb,'backup':backup,'independent_review':True})
    write_json(policy_path,policy)
    return record,path


def repin(h,path,record):
    write_json(path,record)
    policy_path=h.base/'policy.json';policy=read_json(policy_path)
    label='stage' if path.is_relative_to(h.stage) else 'workspace'
    pin=next(x for x in policy['pins'] if x['root']==label and x['file']==path.name)
    pin['sha256']=sha(path)
    for field in ('gate','preflight','readback','backup'):
        pin[field]=record[field]
    write_json(policy_path,policy)


def amend(h,path,record,field,mutate):
    proof=path.parent.parent/'proofs'/record[field]['file']
    data=read_json(proof);mutate(data);write_json(proof,data)
    record[field]['sha256']=sha(proof);repin(h,path,record)
