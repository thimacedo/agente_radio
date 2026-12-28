import unittest,copy
from guard_publicacao_radio import pre,post,FOLDER,active_queries
H='a'*64;H2='b'*64
IDS=['fixture_id_'+str(i) for i in range(8)]
def folder(id,name,parent=None):
    x={'id':id,'name':name,'mimeType':FOLDER,'trashed':False}
    if parent:x['parents']=[parent]
    return x
def page(parent,files,token=None,nxt=None):return {'parent_id':parent,'request_token':token,'next_token':nxt,'unfiltered':True,'incompleteSearch':False,'files':files}
def fixture(day=17):
    names=['ROOT','00_PRODUCAO_2026','01_BOLETINS_DIARIOS','03_AUDIOS_RADIO','12 - DEZ - 26',f'{day} 12 - '+{16:'QUA',17:'QUI',18:'SEX'}[day]]
    chain=[folder(IDS[i],n,IDS[i-1] if i else None) for i,n in enumerate(names)]
    p={'years':{'2026':{'ancestors':[{'id':f['id'],'name':f['name']} for f in chain[:4]],'months':{'12':{'id':IDS[4],'name':names[4]}}}}}
    m={'name':f'BOLETIM_RADIO_TJRN_{day}_12_2026_B1__TESTE.mp3','date':f'2026-12-{day}','number':1,'sha256':H,'bytes':100}
    r={'master':m,'chain':chain,'destination_id':IDS[5],'month_pages':[page(IDS[4],[chain[-1]])],'destination_pages':[page(IDS[5],[])]}
    return p,r
def audio(name,sha=H2):return {'id':IDS[7],'name':name,'mimeType':'audio/mpeg','trashed':False,'parents':[IDS[5]],'sha256Checksum':sha,'size':'100'}
class Tests(unittest.TestCase):
    def test_success17_18(self):
        for d in (17,18):p,r=fixture(d);self.assertTrue(pre(p,r)['ok'])
    def test_16_vs17(self):
        p,r=fixture();r['chain'][-1]['name']='16 12 - QUA'
        with self.assertRaises(ValueError):pre(p,r)
    def test_wrong_weekday(self):
        p,r=fixture(18);r['chain'][-1]['name']='18 12 - QUI'
        with self.assertRaises(ValueError):pre(p,r)
    def test_duplicate(self):
        p,r=fixture();r['destination_pages'][0]['files']=[audio('BOLETIM_RADIO_TJRN_17_12_2026_B01__OTHER.mp3')]
        with self.assertRaises(ValueError):pre(p,r)
    def test_same_hash(self):
        p,r=fixture();r['destination_pages'][0]['files']=[audio('OUTRO.mp3',H)]
        with self.assertRaises(ValueError):pre(p,r)
    def test_incomplete_pages(self):
        p,r=fixture();r['destination_pages'][0]['next_token']='page2'
        with self.assertRaises(ValueError):pre(p,r)
        r['destination_pages'].append(page(IDS[5],[],token='page2'));self.assertTrue(pre(p,r)['ok'])
        r['destination_pages'][1]['request_token']='other'
        with self.assertRaises(ValueError):pre(p,r)
    def test_wrong_origin_and_parent(self):
        p,r=fixture();r['chain'][3]['id']=IDS[6]
        with self.assertRaises(ValueError):pre(p,r)
        p,r=fixture();r['chain'][-1]['parents']=[IDS[6]]
        with self.assertRaises(ValueError):pre(p,r)
    def test_wrong_month(self):
        p,r=fixture();r['chain'][4]['name']='12 - DEZ - 25'
        with self.assertRaises(ValueError):pre(p,r)
    def test_ambiguous_leaf(self):
        p,r=fixture();r['month_pages'][0]['files'].append(folder(IDS[6],r['chain'][-1]['name'],IDS[4]))
        with self.assertRaises(ValueError):pre(p,r)
    def test_hash_missing(self):
        p,r=fixture();x=audio('OUTRO.mp3');del x['sha256Checksum'];r['destination_pages'][0]['files']=[x]
        with self.assertRaises(ValueError):pre(p,r)
    def test_unknown_and_trashed_collision(self):
        p,r=fixture()
        for status in (None,True):
            f=audio('BOLETIM_RADIO_TJRN_17_12_2026_B01__OTHER.mp3')
            if status is None:del f['trashed']
            else:f['trashed']=status
            r['destination_pages'][0]['files']=[f]
            with self.assertRaises(ValueError):pre(p,r)
        f=audio('OUTRO.mp3');del f['trashed'];r['destination_pages'][0]['files']=[f];self.assertTrue(pre(p,r)['ok'])
    def test_active_folder_missing_and_evidence(self):
        p,r=fixture();del r['chain'][0]['trashed']
        with self.assertRaises(ValueError):pre(p,r)
        x=r['chain'][0];query=[q for q in active_queries(r['chain']) if ' and (' not in q][0]
        r['active_search_evidence']=[{'source':'google_drive_search','is_error':False,'query':query,'results':[{'id':x['id'],'title':x['name'],'mime_type':FOLDER}]}]
        self.assertTrue(pre(p,r)['ok']);x['trashed']=True
        with self.assertRaises(ValueError):pre(p,r)
    def test_post_unknown_requires_current_listing(self):
        p,r=fixture();proof=pre(p,r);f=audio(r['master']['name'],H);del f['trashed'];rb={'uploaded_id':IDS[7],'pre_proof_sha256':proof['proof_sha256'],'file':f}
        with self.assertRaises(ValueError):post(p,r,rb)
        rb['destination_pages']=[page(IDS[5],[copy.deepcopy(f)])];self.assertEqual(post(p,r,rb)['trash_status'],'unknown_new_create_and_list_proof')
        rb['destination_pages'][0]['files'][0]['trashed']=True
        with self.assertRaises(ValueError):post(p,r,rb)
    def test_post_and_mismatches(self):
        p,r=fixture();proof=pre(p,r);rb={'uploaded_id':IDS[7],'pre_proof_sha256':proof['proof_sha256'],'file':{**audio(r['master']['name'],H),'size':'100'}};rb['destination_pages']=[page(IDS[5],[copy.deepcopy(rb['file'])])];self.assertEqual(post(p,r,rb)['stage'],'POS_READBACK')
        for k,v in [('sha256Checksum',H2),('name','bad.mp3'),('parents',[IDS[6]]),('size','101'),('id',IDS[6])]:
            bad=copy.deepcopy(rb);bad['file'][k]=v
            with self.subTest(k=k),self.assertRaises(ValueError):post(p,r,bad)
    def test_post_wrong_mime_readback_or_listing(self):
        p,r=fixture();proof=pre(p,r);f=audio(r['master']['name'],H);rb={'uploaded_id':IDS[7],'pre_proof_sha256':proof['proof_sha256'],'file':f,'destination_pages':[page(IDS[5],[copy.deepcopy(f)])]}
        for scope in ('readback','listing','both'):
            bad=copy.deepcopy(rb)
            if scope in ('readback','both'):bad['file']['mimeType']='text/plain'
            if scope in ('listing','both'):bad['destination_pages'][0]['files'][0]['mimeType']='text/plain'
            with self.subTest(scope=scope),self.assertRaises(ValueError):post(p,r,bad)
    def test_post_invalid_independent_readback_trash(self):
        p,r=fixture();proof=pre(p,r);f=audio(r['master']['name'],H);rb={'uploaded_id':IDS[7],'pre_proof_sha256':proof['proof_sha256'],'file':copy.deepcopy(f),'destination_pages':[page(IDS[5],[f])]}
        for malformed in ('invalid',0,1,{},[]):
            rb['file']['trashed']=malformed
            with self.subTest(trashed=malformed),self.assertRaises(ValueError):post(p,r,rb)
        rb['file']['trashed']=None;self.assertEqual(post(p,r,rb)['trash_status'],'unknown_new_create_and_list_proof')
        rb['file']['trashed']=False;self.assertEqual(post(p,r,rb)['trash_status'],'verified_false')
        rb['file']['trashed']=True
        with self.assertRaises(ValueError):post(p,r,rb)
    def test_folder_invalid_trash_even_positive_proof(self):
        p,r=fixture();x=r['chain'][0];x['trashed']='invalid';query=[q for q in active_queries(r['chain']) if ' and (' not in q][0]
        r['active_search_evidence']=[{'source':'google_drive_search','is_error':False,'query':query,'results':[{'id':x['id'],'title':x['name'],'mime_type':FOLDER}]}]
        for malformed in ('invalid',0,1,{},[]):
            x['trashed']=malformed
            with self.subTest(trashed=malformed),self.assertRaises(ValueError):pre(p,r)
        x['trashed']=None;self.assertTrue(pre(p,r)['ok'])
        x['trashed']=False;self.assertTrue(pre(p,r)['ok'])
        x['trashed']=True
        with self.assertRaises(ValueError):pre(p,r)
if __name__=='__main__':unittest.main()