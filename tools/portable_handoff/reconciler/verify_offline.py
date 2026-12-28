"""Run synthetic CLI suite in an isolated clean copy with network calls denied."""
import os,pathlib,shutil,subprocess,sys,tempfile
FILES=('reconcile.py','fixtures.py','test_reconcile.py')
with tempfile.TemporaryDirectory(prefix='reconcile_portable_test_') as d:
 p=pathlib.Path(d);src=pathlib.Path(__file__).resolve().parent
 for n in FILES:shutil.copyfile(src/n,p/n)
 (p/'sitecustomize.py').write_text('import socket\ndef deny(*a,**k): raise AssertionError("Network prohibited in tests")\nsocket.socket=deny\nsocket.create_connection=deny\nsocket.getaddrinfo=deny\n',encoding='utf8')
 env={**os.environ,'PYTHONPATH':str(p),'PYTHONDONTWRITEBYTECODE':'1'}
 out=subprocess.run([sys.executable,'-B','-m','unittest','test_reconcile','-q'],cwd=p,env=env)
 sys.exit(out.returncode)
