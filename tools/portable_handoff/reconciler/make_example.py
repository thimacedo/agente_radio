"""Create entirely synthetic metadata envelopes and policy in a new directory."""
import argparse
from pathlib import Path
from fixtures import fixture

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--all-modes',action='store_true');a=p.parse_args();a.output.mkdir(parents=False,exist_ok=False)
 old,_,_=fixture(a.output)
 if a.all_modes:
  fixture(a.output,'RECONCILE','stage_reconcile',number=2)
  fixture(a.output,'REPLACE_SAME_ID','stage_repair',previous=old)
 print('Synthetic fixture only; no remote operations.')
if __name__=='__main__':main()
