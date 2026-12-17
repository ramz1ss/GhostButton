import unittest

from ghostbutton.evidence import classify


class EvidenceTests(unittest.TestCase):
    def test_classifications(self):
        cases = [
            ({}, ('inconclusive', 'unresponsive')),
            ({'changed': True}, ('pass', 'client_side')),
            ({'dialog': True}, ('pass', 'client_side')),
            ({'popup': True}, ('pass', 'client_side')),
            ({'network': [{'status': 200, 'state': 'response'}]}, ('pass', 'network_success')),
            ({'changed': True, 'network': [{'status': 503, 'state': 'response'}]}, ('fail', 'network_failure')),
            ({'network': [{'state': 'failed'}]}, ('fail', 'network_failure')),
            ({'changed': True, 'network': [{'state': 'blocked'}]}, ('inconclusive', 'write_blocked')),
            ({'network': [{'state': 'pending'}]}, ('inconclusive', 'loading_pending')),
            ({'changed': True, 'busy': True}, ('inconclusive', 'loading_pending')),
            ({'changed': True, 'errors': ['exception']}, ('fail', 'runtime_error')),
            ({'click_error': 'timeout'}, ('inconclusive', 'probe_inconclusive')),
            ({'network': [{'status': 302, 'state': 'response'}]}, ('inconclusive', 'probe_inconclusive')),
        ]
        for signals, expected in cases:
            with self.subTest(signals=signals):
                self.assertEqual(classify(**signals)[:2], expected)
