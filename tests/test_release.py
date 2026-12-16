import unittest
from unittest.mock import patch
from pathlib import Path
from ghostbutton import __version__
from ghostbutton.cli import main

class ReleaseTests(unittest.TestCase):
    def test_version_consistency(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn(f'version = "{__version__}"', (root / 'pyproject.toml').read_text())
    def test_cli_failure_threshold(self):
        report = dict(url='http://example.test', score=88, duration_seconds=1, counts=dict(error=1, warning=0, review=0), issues=[])
        with patch('ghostbutton.cli.scan', return_value=report), patch('sys.argv', ['ghostbutton', 'scan', 'http://example.test', '--authorized', '--fail-on', 'error']):
            self.assertEqual(main(), 1)
    def test_cli_unavailable_score(self):
        report = dict(url='http://example.test', score=None, duration_seconds=1, counts=dict(error=1, warning=0, review=0), issues=[])
        with patch('ghostbutton.cli.scan', return_value=report), patch('sys.argv', ['ghostbutton', 'scan', 'http://example.test', '--authorized']):
            self.assertEqual(main(), 2)
