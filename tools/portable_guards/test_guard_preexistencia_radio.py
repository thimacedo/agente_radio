import unittest,datetime as dt,copy
from guard_preexistencia_radio import assess
from test_guard_publicacao_radio import fixture,folder,page,audio,IDS,H,H2
NOW=dt.datetime(2026,12,26,18,tzinfo=dt.timezone.utc)
def data():
    p,r=fixture(18);month=r['chain'][4]['id'];dest=r['chain'][5]['id'];other=folder(IDS[6],'17 12 - QUI',month)
    s={'source':'google_drive_list_folder_page','chain':r['chain'],'month_id':month,'captured_at':'2026-12-26T17:59:30Z','serial_guarded_since_capture':True,'month_pages':[page(month,[r['chain'][-1],other])],'day_pages':{dest:[page(dest,[])],IDS[6]:[page(IDS[6],[])]}}
    return p,r['master'],s
def add(s,where,sha=H2,name='BOLETIM_RADIO_TJRN_18_12_2026_B1__EXISTENTE.mp3'):
    a=audio(name,sha)
    if where=='month':a['parents']=[s['month_id']];s['month_pages'][0]['files'].append(a)
    else:a['parents']=[IDS[6]];s['day_pages'][IDS[6]][0]['files'].append(a)
class Guard(unittest.TestCase):
    def test_monthly_direct(self):
        p,t,s=data();add(s,'month');r=assess(p,t,s,NOW);self.assertEqual(r['status'],'MASTER_EXISTENTE_RETER');self.assertEqual(r['matches'][0]['location'],'MENSAL_DIRETO')
    def test_wrong_leaf(self):
        p,t,s=data();add(s,'other');r=assess(p,t,s,NOW);self.assertEqual(r['status'],'MASTER_EXISTENTE_RETER');self.assertEqual(r['matches'][0]['location'],'OUTRO_DIA')
    def test_empty_and_absence(self):
        p,t,s=data();self.assertTrue(assess(p,t,s,NOW)['ok']);del s['day_pages'][IDS[6]];self.assertEqual(assess(p,t,s,NOW)['status'],'N/D')
    def test_stale_known_vs_unknown(self):
        p,t,s=data();s['captured_at']='2026-12-26T16:00:00Z';self.assertEqual(assess(p,t,s,NOW)['status'],'N/D');add(s,'month');self.assertEqual(assess(p,t,s,NOW)['status'],'MASTER_EXISTENTE_RETER')
    def test_missing_hash_synthesis_vs_upload(self):
        p,t,s=data();add(s,'other',name='BOLETIM_RADIO_TJRN_17_12_2026_B1__OUTRO.mp3');del s['day_pages'][IDS[6]][0]['files'][0]['sha256Checksum'];self.assertEqual(assess(p,t,s,NOW)['status'],'N/D');t.pop('sha256');self.assertTrue(assess(p,t,s,NOW)['ok'])
    def test_samehash_wrong_name(self):
        p,t,s=data();add(s,'other',sha=H,name='BOLETIM_RADIO_TJRN_17_12_2026_B2__OUTRO.mp3');self.assertEqual(assess(p,t,s,NOW)['status'],'MASTER_EXISTENTE_RETER')
    def test_direct_child_unknown_parent_scope(self):
        p,t,s=data();add(s,'other',name='BOLETIM_RADIO_TJRN_17_12_2026_B3__OUTRO.mp3');pg=s['day_pages'][IDS[6]][0];del pg['files'][0]['parents']
        with self.assertRaises(ValueError):assess(p,t,s,NOW)
        pg['parent_scope_proof']='google_drive_list_folder_page_direct_child';self.assertTrue(assess(p,t,s,NOW)['ok'])
        pg['files'][0]['parents']=[IDS[7]]
        with self.assertRaises(ValueError):assess(p,t,s,NOW)
    def test_partial_page(self):
        p,t,s=data();s['day_pages'][IDS[6]][0]['next_token']='pending'
        with self.assertRaises(ValueError):assess(p,t,s,NOW)
    def test_nonmatching_audio_invalid_trash_not_absence(self):
        p,t,s=data();add(s,'other',name='BOLETIM_RADIO_TJRN_17_12_2026_B3__OUTRO.mp3');s['day_pages'][IDS[6]][0]['files'][0]['trashed']='invalid'
        with self.assertRaises(ValueError):assess(p,t,s,NOW)
if __name__=='__main__':unittest.main()