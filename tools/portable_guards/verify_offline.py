"""Execute the unchanged synthetic guard fixtures with socket construction denied."""
import socket
import unittest
from unittest.mock import patch

def deny(*args,**kwargs):
    raise AssertionError('Network prohibited in offline guard tests')

def main():
    with patch.object(socket,'socket',side_effect=deny),patch.object(socket,'create_connection',side_effect=deny),patch.object(socket,'getaddrinfo',side_effect=deny):
        suite=unittest.defaultTestLoader.loadTestsFromNames(['test_guard_publicacao_radio','test_guard_preexistencia_radio'])
        if suite.countTestCases()!=26:raise SystemExit('Unexpected fixture count')
        result=unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() and result.testsRun==26 else 1
if __name__=='__main__':raise SystemExit(main())
