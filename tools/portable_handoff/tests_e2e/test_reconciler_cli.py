import hashlib
import json
import unittest

from harness import IsolatedClone, read_json, write_json, sha
from synthetic_receipts import receipt, repin, amend

KEY='BOLETIM:2026-01-01:41'


class ReconcilerCLI(unittest.TestCase):
    def setUp(self):
        self.h=IsolatedClone(parts=('reconciler',))
        self.addCleanup(self.h.close)
        self.state=self.h.state/'verified.json'
        for root in (self.h.workspace,self.h.stage):
            (root/'receipts').mkdir()
            (root/'proofs').mkdir()

    def cli(self,*flags,expected='OK'):
        p,r=self.h.run('reconciler/reconcile.py','--workspace',self.h.workspace,'--stage',self.h.stage,
                       '--state',self.state,'--policy',self.h.base/'policy.json',*flags)
        self.assertEqual(r['status'],expected,(r,p.stderr))
        self.assertEqual(p.returncode,0 if expected=='OK' else 2)
        self.assertFalse(any(x.get('code')=='missing_or_unsafe_receipts_directory' for x in r.get('errors',[])), 'Malformed fixture, not a valid rejection test')
        return r

    def save(self):
        return self.cli('--save-state','--expect-added',KEY)

    def test_dry_then_exact_commit_recount_zero(self):
        receipt(self.h)
        r=self.cli();self.assertEqual(r['verified'],1);self.assertEqual(r['delta']['added'],1);self.assertTrue(r['read_only']);self.assertFalse(self.state.exists())
        self.cli('--save-state','--expect-added','WRONG-ID',expected='RETIDO');self.assertFalse(self.state.exists())
        self.save();old=self.state.read_bytes()
        r=self.cli();self.assertEqual(r['verified'],1);self.assertEqual(r['delta']['added'],0)
        self.assertEqual(r['delta']['changed'],0);self.assertEqual(self.state.read_bytes(),old)
        self.assertEqual(r['metrics']['metadata_reads'],1);self.assertEqual(r['metrics']['cache_hits'],1)

    def test_duplicate_receipt_two_locations_counts_once(self):
        receipt(self.h);receipt(self.h,tag='clone',root='stage')
        r=self.cli();self.assertEqual(r['verified'],1);self.assertEqual(r['delta']['added'],1)
        self.save();r=self.cli();self.assertEqual(r['delta']['added'],0)

    def test_same_id_valid_revision_preserves_count(self):
        previous, _=receipt(self.h);self.save()
        receipt(self.h,tag='update',root='stage',method='REPLACE_SAME_ID',previous=previous)
        r=self.cli();self.assertEqual(r['verified'],1);self.assertEqual(r['delta']['changed'],1);self.assertEqual(r['delta']['added'],0)
        self.cli('--save-state','--expect-changed',KEY)
        self.assertEqual(self.cli()['delta']['changed'],0)

    def test_same_id_across_two_items_is_not_two_deliveries(self):
        first,_=receipt(self.h)
        receipt(self.h,tag='wrong-item',number=42,root='stage',master_override=first['master'])
        r=self.cli(expected='RETIDO');self.assertLess(r['verified'],2)
        self.assertFalse(self.state.exists())

    def test_same_audio_sha_distinct_ids_across_editions_is_quarantined(self):
        # Separate Drive IDs, identical bytes represented by SHA, conflicting editorial identities.
        receipt(self.h)
        receipt(self.h,tag='duplicate-audio',number=42,root='stage')
        r=self.cli(expected='RETIDO');self.assertLess(r['verified'],2)
        self.assertFalse(self.state.exists())

    def test_same_sheet_target_across_items_quarantined(self):
        first,_=receipt(self.h)
        second={**first['master'],'id':'distinct-master-id','name':'distinct-master.mp3','sha256':'8'*64}
        receipt(self.h,tag='row-conflict',number=42,root='stage',master_override=second,sheet_target_override=first['sheet_target'])
        r=self.cli(expected='RETIDO');self.assertLess(r['verified'],2)

    def test_same_item_conflicting_master_quarantined(self):
        first,_=receipt(self.h);self.save();before=self.state.read_bytes()
        newer={**first['master'],'id':'different-synthetic-id','sha256':'9'*64}
        receipt(self.h,tag='conflict',root='stage',master_override=newer)
        self.cli('--save-state',expected='RETIDO');self.assertEqual(self.state.read_bytes(),before)

    def test_missing_backup_cannot_replace(self):
        first,_=receipt(self.h);self.save();before=self.state.read_bytes()
        r,p=receipt(self.h,tag='missing-backup',root='stage',method='REPLACE_SAME_ID',previous=first)
        (p.parent.parent/'proofs'/r['backup']['file']).unlink()
        self.cli('--save-state','--expect-changed',KEY,expected='RETIDO');self.assertEqual(self.state.read_bytes(),before)

    def test_approved_receipt_without_readback_does_not_count(self):
        r,p=receipt(self.h);(p.parent.parent/'proofs'/r['readback']['file']).unlink()
        out=self.cli('--save-state','--expect-added',KEY,expected='RETIDO')
        self.assertEqual(out['verified'],0);self.assertFalse(self.state.exists())

    def test_simulated_publish_failure_429_never_counts(self):
        r,p=receipt(self.h)
        # An externally supplied fixture says the provider returned 429, not
        # a completed readback. This does not exercise any live publisher.
        r['status']='PROVIDER_429';repin(self.h,p,r)
        out=self.cli('--save-state','--expect-added',KEY,expected='RETIDO')
        self.assertEqual(out['verified'],0);self.assertFalse(self.state.exists())

    def test_duplicate_readback_canonical_matches_blocks(self):
        r,p=receipt(self.h);amend(self.h,p,r,'readback',lambda q:q['canonical_matches'].append(q['master']))
        out=self.cli(expected='RETIDO');self.assertEqual(out['verified'],0)

    def test_partial_receipt_and_interrupted_state_do_not_create_success(self):
        r,p=receipt(self.h);p.write_text('{',encoding='utf8')
        self.cli('--save-state','--expect-added',KEY,expected='RETIDO');self.assertFalse(self.state.exists())
        repin(self.h,p,r)
        self.state.write_text('{',encoding='utf8')
        self.cli('--save-state','--expect-added',KEY,expected='RETIDO');self.assertEqual(self.state.read_text(encoding='utf8'),'{')
        # Operator recovers a synthetic corrupt state explicitly. No automatic erasure.
        self.state.unlink();self.save();self.assertEqual(self.cli()['delta']['added'],0)

    def test_interrupted_atomic_state_lock_blocks_then_restarts(self):
        receipt(self.h); lock=self.state.with_name(self.state.name+'.lock');lock.write_text('interrupted fixture',encoding='utf8')
        self.cli('--save-state','--expect-added',KEY,expected='RETIDO');self.assertFalse(self.state.exists());self.assertTrue(lock.exists())
        lock.unlink();self.save();old=self.state.read_bytes();self.assertEqual(self.cli()['delta']['added'],0);self.assertEqual(self.state.read_bytes(),old)

    def test_tamper_trusted_policy_wrong_pin_blocks(self):
        receipt(self.h);self.save();baseline=self.state.read_bytes();p=self.h.base/'policy.json'
        q=read_json(p);q['pins'][0]['sha256']='0'*64;write_json(p,q)
        self.cli('--save-state',expected='RETIDO');self.assertEqual(self.state.read_bytes(),baseline)

    def test_tamper_cached_proof_blocks(self):
        r,p=receipt(self.h);self.save();baseline=self.state.read_bytes();f=p.parent.parent/'proofs'/r['gate']['file']
        data=read_json(f);data['decision']='REJECTED';write_json(f,data)
        self.cli('--save-state',expected='RETIDO');self.assertEqual(self.state.read_bytes(),baseline)

    def test_tampered_state_digest_blocks(self):
        receipt(self.h);self.save();body=read_json(self.state);body['digest']='0'*64;write_json(self.state,body);before=self.state.read_bytes()
        self.cli('--save-state',expected='RETIDO');self.assertEqual(self.state.read_bytes(),before)

    def test_self_consistent_forged_cache_cannot_override_pinned_receipt(self):
        receipt(self.h);self.save();envelope=read_json(self.state);body=envelope['body']
        # The state hash is an integrity checksum, not a security signature.
        # A malicious or erroneous self-consistent cache must not outrank
        # the unchanged independently pinned receipt and its proofs.
        body['items'][KEY]['master']['id']='forged-cache-master'
        for value in body['cache'].values():
            value['row']['master']['id']='forged-cache-master'
        canon=json.dumps(body,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('utf8')
        envelope['digest']=hashlib.sha256(canon).hexdigest();write_json(self.state,envelope)
        self.cli('--save-state',expected='RETIDO')

    def test_source_revision_mismatch_with_repin_blocks(self):
        r,p=receipt(self.h);r['source']['revision']='changed-source';repin(self.h,p,r)
        self.cli(expected='RETIDO')

    def test_lease_mismatch_in_readback_blocks(self):
        r,p=receipt(self.h);amend(self.h,p,r,'readback',lambda q:q.update(lease_id='unrelated-lease'))
        self.cli(expected='RETIDO')

    def test_sheet_target_mismatch_blocks(self):
        r,p=receipt(self.h);amend(self.h,p,r,'readback',lambda q:q['sheet'].update(sheet_id='wrong-sheet',row=99))
        self.cli(expected='RETIDO')

    def test_boolean_proof_identity_is_not_numeric_identity(self):
        # Python True == 1, but JSON true is not the integer edition number 1.
        r,p=receipt(self.h,number=1)
        amend(self.h,p,r,'gate',lambda q:q['identity'].update(number=True))
        out=self.cli(expected='RETIDO');self.assertEqual(out['verified'],0)

    def test_consumed_old_sha_not_reusable_as_another_edition_after_replacement(self):
        original,_=receipt(self.h);self.save()
        receipt(self.h,tag='update',root='stage',method='REPLACE_SAME_ID',previous=original)
        self.cli('--save-state','--expect-changed',KEY)
        baseline=self.state.read_bytes()
        # The old SHA is no longer current, but its historic editorial ownership
        # persists and prevents reuse as a different canonical edition.
        conflict={**original['master'],'id':'other-edition-original-sha','name':'other-edition.mp3'}
        receipt(self.h,tag='old-consumed-sha',number=42,master_override=conflict)
        out=self.cli('--save-state','--expect-added','BOLETIM:2026-01-01:42',expected='RETIDO')
        self.assertLess(out['verified'],2);self.assertEqual(self.state.read_bytes(),baseline)


if __name__=='__main__':unittest.main()
