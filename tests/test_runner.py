import os
import select
import sys
import tempfile
import unittest

from reprolab.runner import run_command


class RunnerTests(unittest.TestCase):
    def test_bounded_capture_drains_both_streams(self):
        script = ("import os\nfor i in range(256):\n"
                  " os.write(1, b'x'*16384)\n os.write(2, b'y'*16384)")
        result = run_command([sys.executable, "-c", script], max_output_bytes=127)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual((result.stdout, result.stderr), (b"x"*127, b"y"*127))
        self.assertTrue(result.stdout_truncated and result.stderr_truncated)

    def test_exact_limit_zero_and_invalid_limits(self):
        command = [sys.executable, "-c", "print('abc')"]
        exact = run_command(command, max_output_bytes=4)
        self.assertFalse(exact.stdout_truncated)
        empty = run_command(command, max_output_bytes=0)
        self.assertTrue(empty.stdout_truncated)
        self.assertFalse(empty.stderr_truncated)
        self.assertEqual(empty.stdout, b"")
        for value in (True, "4", -1, 2**25):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError)):
                run_command(command, max_output_bytes=value)

    def test_timeout_kills_descendant_and_reaps_parent(self):
        script = """import os, time
child = os.fork()
if child:
    print(child, flush=True)
    os._exit(0)
time.sleep(8)
"""
        result = run_command([sys.executable, "-c", script], timeout=1)
        self.assertEqual(result.status, "timeout")
        # The grandchild held the pipes open after its parent exited.
        try:
            fd = os.pidfd_open(int(result.stdout))
        except ProcessLookupError:
            return
        try:
            self.assertTrue(select.select([fd], [], [], 2)[0])
        finally:
            os.close(fd)

    def test_timeout_after_closing_pipes(self):
        script = "import os,time; os.close(1); os.close(2); time.sleep(5)"
        self.assertEqual(run_command([sys.executable, "-c", script], timeout=0.5).status,
                         "timeout")

    def test_success(self):
        command = [sys.executable, "-c", "import sys; assert sys.stdin.read() == ''"]
        result = run_command(command)
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.exit_code, 0)
        self.assertIsNone(result.error)
        self.assertEqual(result.command, tuple(command))

    def test_stdout(self):
        result = run_command([sys.executable, "-c", "print('hello  ')"])
        self.assertEqual(result.stdout, b"hello  \n")
        self.assertEqual(result.stderr, b"")

    def test_separate_stderr(self):
        script = "import sys; print('ok'); print('warning', file=sys.stderr)"
        result = run_command([sys.executable, "-c", script])
        self.assertEqual(result.stdout, b"ok\n")
        self.assertEqual(result.stderr, b"warning\n")
        self.assertEqual(result.exit_code, 0)

    def test_nonzero_exit(self):
        result = run_command([sys.executable, "-c", "raise SystemExit(7)"])
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.exit_code, 7)
        self.assertIsNone(result.error)

    def test_argument_with_spaces(self):
        script = "import sys; print(sys.argv[1])"
        result = run_command([sys.executable, "-c", script, "my document.txt"])
        self.assertEqual(result.stdout, b"my document.txt\n")

    def test_duration(self):
        result = run_command([sys.executable, "-c", "import time; time.sleep(0.05)"])
        self.assertEqual(result.exit_code, 0)
        self.assertGreaterEqual(result.duration_seconds, 0.05)

    def test_timeout_reaps_child(self):
        script = "import os, time; print(os.getpid(), flush=True); time.sleep(10)"
        result = run_command([sys.executable, "-c", script], timeout=1)
        self.assertEqual(result.status, "timeout")
        self.assertIsNone(result.exit_code)
        self.assertIsNone(result.error)
        self.assertGreaterEqual(result.duration_seconds, 0.9)
        self.assertLess(result.duration_seconds, 10)
        with self.assertRaises(ChildProcessError):
            os.waitpid(int(result.stdout), os.WNOHANG)

    def test_recovery_after_timeout(self):
        sleeper = [sys.executable, "-c", "import time; time.sleep(10)"]
        result = run_command(sleeper, timeout=0.1)
        self.assertEqual(result.status, "timeout")
        self.assertEqual((result.stdout, result.stderr), (b"", b""))
        followup = run_command([sys.executable, "-c", "print('ready')"])
        self.assertEqual(followup.exit_code, 0)
        self.assertEqual(followup.stdout, b"ready\n")

    def test_partial_output_on_timeout(self):
        script = (
            "import sys, time\n"
            "print('started', flush=True)\n"
            "print('waiting', file=sys.stderr, flush=True)\n"
            "time.sleep(10)"
        )
        result = run_command([sys.executable, "-c", script], timeout=1)
        self.assertEqual(result.status, "timeout")
        self.assertEqual(result.stdout, b"started\n")
        self.assertEqual(result.stderr, b"waiting\n")

    def test_missing_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_command([os.path.join(directory, "missing")])
        self.assertEqual(result.status, "launch_error")
        self.assertIsNone(result.exit_code)
        self.assertTrue(result.error)
        self.assertEqual((result.stdout, result.stderr), (b"", b""))
        self.assertGreaterEqual(result.duration_seconds, 0)

    def test_invalid_command(self):
        for command in ([], [""], ["python3", "bad\0arg"]):
            with self.subTest(command=command), self.assertRaises(ValueError):
                run_command(command)
        for command in ("python3", None, ["python3", 1]):
            with self.subTest(command=command), self.assertRaises(TypeError):
                run_command(command)

    def test_invalid_timeout(self):
        command = [sys.executable, "-c", "pass"]
        for timeout in (0, -1, float("inf"), float("-inf"), float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                run_command(command, timeout=timeout)
        for timeout in (None, True, "1"):
            with self.subTest(timeout=timeout), self.assertRaises(TypeError):
                run_command(command, timeout=timeout)

    def test_non_utf8_output(self):
        script = r"import sys; sys.stdout.buffer.write(b'\xff\xfe')"
        result = run_command([sys.executable, "-c", script])
        self.assertEqual(result.stdout, b"\xff\xfe")

    def test_empty_output(self):
        result = run_command([sys.executable, "-c", "pass"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual((result.stdout, result.stderr), (b"", b""))
