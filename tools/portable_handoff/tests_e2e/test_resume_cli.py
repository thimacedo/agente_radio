import ctypes
import datetime as dt
import os
import socket
import unittest
from pathlib import Path

from harness import IsolatedClone, sha, write_json, read_json
from synthetic_receipts import receipt, repin


class ResumeCLI(unittest.TestCase):
    def setUp(self):
        self.h = IsolatedClone(parts=('resume','reconciler'))
        self.addCleanup(self.h.close)
        self.root = self.h.workspace
        self.stage = self.root / 'stage'
        self.stage.mkdir()
        self.now = dt.datetime.now(dt.timezone.utc)
        self.scope = 'SAME_ID_REVIEW'
        self.config = dict(schema_version=1, mode='synthetic', workspace=str(self.root), stage='stage',
                           host='fixture-machine', queue_id='synthetic-episode', scope=self.scope,
                           allowed_scopes=[self.scope], safe_volumes=[self.root.anchor],
                           min_ram_bytes=100, min_commit_bytes=100, min_free_bytes=100,
                           max_age_seconds=900, lock_path='stage/runner.lock',
                           required_proofs=['source', 'plan', 'gate', 'candidate', 'backup'], refresh_output='stage/validated.json')
        source_path=write_json(self.stage/'source.json',{'synthetic':True,'role':'source'})
        backup_path=write_json(self.stage/'backup.json',{'synthetic':True,'role':'backup'})
        write_json(self.stage/'candidate.json',{'synthetic':True,'role':'candidate'})
        self.checkpoint = dict(schema_version=1, host=self.config['host'], queue_id=self.config['queue_id'],
                               stage=self.config['stage'], scope=self.scope,
                               created_at_utc=self.stamp(-30), expires_at_utc=self.stamp(300),
                               source=dict(id='fixture-source', revision='fixture-revision', sha256=sha(source_path),
                                           provenance='authenticated_source_readback', captured_at_utc=self.stamp(-20)),
                               drive=dict(scope=self.scope, provenance='authorized_connector_readback',
                                          permission='review_only', inventory_complete=True, captured_at_utc=self.stamp(-20),
                                          target_id='fixture-target',target_revision='fixture-target-revision',target_sha256=sha(backup_path)), proofs=[])
        self.rewrite_descriptors()
        self.observation = dict(schema_version=1, host=self.config['host'], queue_id=self.config['queue_id'], stage='stage',
                                captured_at_utc=self.stamp(0), adapter='synthetic', pid=None, pid_identity=None,
                                lease_id=None, lock_present=False, ram_bytes=200, commit_bytes=200, free_bytes=200,
                                process_status='absent')
        self.output = self.stage / 'validated.json'

    def rewrite_descriptors(self):
        k=self.checkpoint;s=k['source'];d=k['drive']
        descriptor={field:k[field] for field in ('schema_version','host','stage','queue_id','scope')}
        descriptor.update(source_id=s['id'],source_revision=s['revision'],source_sha256=s['sha256'],
                          target_id=d['target_id'],target_revision=d['target_revision'],target_sha256=d['target_sha256'])
        plan=write_json(self.stage/'plan.json',descriptor)
        write_json(self.stage/'gate.json',{**descriptor,'decision':'PASS','plan_sha256':sha(plan),'candidate_sha256':sha(self.stage/'candidate.json')})
        proofs=[]
        for role in self.config['required_proofs']:
            path=self.stage/(role+'.json')
            proofs.append(dict(role=role,path=str(path.relative_to(self.root)),sha256=sha(path),bytes=path.stat().st_size))
        k['proofs']=proofs

    def stamp(self, seconds):
        return (self.now + dt.timedelta(seconds=seconds)).isoformat()

    def cli(self, mode='check', *extra, expected='READY_FOR_REVIEW'):
        files = [write_json(self.root / name, obj) for name, obj in [('config.json', self.config), ('checkpoint.json', self.checkpoint), ('observation.json', self.observation)]]
        result, record = self.h.run('resume/resume.py', mode, '--config', files[0], '--checkpoint', files[1], '--observation', files[2], *extra)
        self.assertEqual(record['status'], expected, (record, result.stderr))
        self.assertEqual(result.returncode, {'READY_FOR_REVIEW': 0, 'ACTIVE_NO_START': 3, 'BLOCKED': 2}[expected])
        self.assertFalse(record['authorizes_dispatch'])
        if mode == 'check':
            self.assertTrue(record['read_only'])
        return record

    def test_ready_for_review_never_dispatches(self):
        self.cli()
        self.assertFalse(self.output.exists())

    def test_active_pid_lease_never_restarts(self):
        # Actual test process is alive. Mode is still synthetic, never probes production.
        self.observation.update(pid=os.getpid(), pid_identity='fixture-start', lease_id='fixture-lease',
                                lock_present=True, process_status='alive')
        self.cli(expected='ACTIVE_NO_START')
        self.assertFalse(self.output.exists())

    @unittest.skipUnless(os.name=='nt','native process identity test requires Windows')
    def test_native_live_pid_lock_is_observed_without_dispatch(self):
        # Read the creation timestamp of this test process, not another app.
        class FT(ctypes.Structure):
            _fields_=[('lo',ctypes.c_ulong),('hi',ctypes.c_ulong)]
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.GetCurrentProcess.restype=ctypes.c_void_p
        a,b,c,d=FT(),FT(),FT(),FT()
        self.assertTrue(kernel.GetProcessTimes(ctypes.c_void_p(kernel.GetCurrentProcess()),ctypes.byref(a),ctypes.byref(b),ctypes.byref(c),ctypes.byref(d)))
        host=socket.gethostname();identity=str((a.hi<<32)|a.lo)
        self.config.update(mode='local',host=host)
        self.checkpoint['host']=host
        self.rewrite_descriptors()
        self.observation.update(adapter='local',host=host,pid=os.getpid(),pid_identity=identity,
                                lease_id='synthetic-native-lease',lock_present=True,process_status='alive')
        lock={k:self.observation[k] for k in ('pid','pid_identity','lease_id','queue_id','stage','host')}
        write_json(self.stage/'runner.lock',lock)
        self.cli(expected='ACTIVE_NO_START')
        self.assertFalse(self.output.exists())

    def test_stale_lease_blocks(self):
        self.observation.update(pid=os.getpid(), pid_identity='old-start', lease_id='old-lease',
                                lock_present=True, process_status='identity_mismatch')
        self.cli(expected='BLOCKED')

    def test_stale_source_blocks(self):
        self.checkpoint['source']['captured_at_utc'] = self.stamp(-901)
        self.cli(expected='BLOCKED')

    def test_missing_source_proof_blocks(self):
        self.checkpoint['proofs'] = [p for p in self.checkpoint['proofs'] if p['role'] != 'source']
        self.cli(expected='BLOCKED')

    def test_malformed_source_blocks(self):
        self.checkpoint['source']['sha256'] = 'not-a-sha'
        self.cli(expected='BLOCKED')

    def test_boolean_schema_version_is_not_integer(self):
        self.checkpoint['schema_version']=True
        self.cli(expected='BLOCKED')

    def test_tampered_proof_blocks(self):
        (self.stage / 'source.json').write_bytes(b'{"tampered":true}')
        self.cli(expected='BLOCKED')

    def test_provider_429_no_review_or_success_state(self):
        # The real CLI has no provider dispatch. Model failed readback explicitly
        # as permission/inventory unknown; there is no retryable live request.
        self.checkpoint['drive'].update(permission='unknown', inventory_complete=False)
        self.cli('refresh', '--output', self.output, expected='BLOCKED')
        self.assertFalse(self.output.exists())

    def test_refresh_cas_and_interrupted_lock(self):
        # Interrupted writer fixture: an orphan lock, with a partial temp file.
        lock = self.output.with_name(self.output.name + '.lock')
        tmp = self.output.with_name(self.output.name + '.partial.tmp')
        lock.write_text('synthetic-interruption', encoding='utf8')
        tmp.write_text('{', encoding='utf8')
        self.cli('refresh', '--output', self.output, expected='BLOCKED')
        self.assertFalse(self.output.exists())
        self.assertTrue(lock.exists())
        # Explicit fixture-only recovery; no automatic deletion of real locks.
        lock.unlink()
        self.cli('refresh', '--output', self.output)
        old = self.output.read_bytes()
        prior = sha(self.output)
        self.cli('refresh', '--output', self.output, expected='BLOCKED')
        self.assertEqual(self.output.read_bytes(), old)
        self.cli('refresh', '--output', self.output, '--expected-previous-sha256', prior)
        self.assertEqual(self.output.read_bytes(), old)
        self.assertEqual(tmp.read_text(encoding='utf8'), '{')

    def test_valid_hash_but_source_identity_mismatch_blocks(self):
        # An independent security invariant: source metadata is not enough if
        # its SHA is inconsistent with the role=source proof already verified.
        self.checkpoint['source']['sha256'] = 'f' * 64
        self.cli(expected='BLOCKED')

    def test_alias_proof_cannot_cover_multiple_roles(self):
        source=next(p for p in self.checkpoint['proofs'] if p['role']=='source')
        gate=next(p for p in self.checkpoint['proofs'] if p['role']=='gate')
        gate.update(path=source['path'],sha256=source['sha256'],bytes=source['bytes'])
        self.cli(expected='BLOCKED')

    def test_backup_target_digest_mismatch_blocks(self):
        self.checkpoint['drive']['target_sha256']='9'*64
        self.rewrite_descriptors()
        self.cli(expected='BLOCKED')

    def test_gate_must_link_actual_candidate(self):
        (self.stage/'candidate.json').write_text('new independently hashed candidate',encoding='utf8')
        proof=next(p for p in self.checkpoint['proofs'] if p['role']=='candidate')
        proof.update(sha256=sha(self.stage/'candidate.json'),bytes=(self.stage/'candidate.json').stat().st_size)
        self.cli(expected='BLOCKED')

    def test_review_to_simulated_readback_across_both_actual_clis(self):
        # The actual resume CLI gives no dispatch permission. Only a separate
        # synthetic reviewed receipt can be reconciled; the same source,
        # backup/target and candidate bytes are bound across the two stages.
        self.cli()
        self.assertFalse(self.output.exists())
        for root in (self.h.workspace,self.h.stage):
            (root/'receipts').mkdir();(root/'proofs').mkdir()
        k=self.checkpoint;s=k['source'];d=k['drive']
        candidate=self.stage/'candidate.json';backup=self.stage/'backup.json'
        old={'id':d['target_id'],'name':'synthetic-shared-target.mp3','parent':'synthetic-parent','sha256':d['target_sha256'],
             'bytes':backup.stat().st_size,'mime':'audio/mpeg','revision':d['target_revision'],'acl_sha256':'d'*64,'acl_count':3}
        rec,path=receipt(self.h,method='REPLACE_SAME_ID',previous={'master':old},source_override={x:s[x] for x in ('id','revision','sha256')},
                         candidate_override={'sha256':sha(candidate),'bytes':candidate.stat().st_size})
        state=self.h.state/'integrated.json';policy=self.h.base/'policy.json'
        args=['--workspace',self.h.workspace,'--stage',self.h.stage,'--state',state,'--policy',policy]
        failure={**rec,'status':'PROVIDER_429'};repin(self.h,path,failure)
        result,r=self.h.run('reconciler/reconcile.py',*args,'--save-state','--expect-added','BOLETIM:2026-01-01:41')
        self.assertEqual((result.returncode,r['status'],r['verified']),(2,'RETIDO',0));self.assertFalse(state.exists())
        # Explicit synthetic fixture replacement with independently approved readback: no automatic retry.
        repin(self.h,path,rec)
        result,r=self.h.run('reconciler/reconcile.py',*args,'--save-state','--expect-added','BOLETIM:2026-01-01:41')
        self.assertEqual((result.returncode,r['status'],r['verified'],r['delta']['added']),(0,'OK',1,1))
        persisted=read_json(state)['body']['items']['BOLETIM:2026-01-01:41']
        self.assertEqual(persisted['source']['sha256'],s['sha256'])
        self.assertEqual(persisted['master']['sha256'],sha(candidate));self.assertEqual(persisted['master']['id'],d['target_id'])
        before=state.read_bytes()
        result,r=self.h.run('reconciler/reconcile.py',*args)
        self.assertEqual((result.returncode,r['verified'],r['delta']['added']),(0,1,0));self.assertEqual(state.read_bytes(),before)

    def test_offline_boundary_denies_socket(self):
        test_script = self.h.root / 'socket_probe.py'
        test_script.write_text('import socket\nsocket.socket()\n', encoding='utf8')
        result, _ = self.h.run('socket_probe.py', parse_json=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('E2E offline guard denied: socket.', result.stderr)


if __name__ == '__main__':
    unittest.main()
