import subprocess
import sys
import unittest


class NativeBenchmarkTests(unittest.TestCase):
    def test_portable_benchmark_requires_explicit_existing_source_and_cache(self):
        run = subprocess.run([sys.executable, "beemo/benchmark.py", "--host-fixtures"],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("provide --source and --cache", run.stderr)
