"""Create entirely synthetic metadata envelopes and policy in a new directory."""
import argparse
from pathlib import Path
from fixtures import fixture

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--all-modes',action='store_true');p.add_argument('--njud-de',action='store_true',help='Use synthetic NJUD D/E row projection');a=p.parse_args();a.output.mkdir(parents=False,exist_ok=False)
 opts={'layout':'NJUD_DE_V1','program':'NJUD'} if a.njud_de else {};old,_,_=fixture(a.output,**opts)
 if a.all_modes:
  fixture(a.output,'RECONCILE','stage_reconcile',number=2,**opts)
  fixture(a.output,'REPLACE_SAME_ID','stage_repair',previous=old,**opts)
 print('Synthetic fixture only; no remote operations.')
if __name__=='__main__':main()
