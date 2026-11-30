import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import patch

from call_control import recall


Thread = threading.Thread


class DebounceTests(unittest.TestCase):
    def setUp(self):
        self.threads = []
        self.releases = []
        self.thread_patch = patch(
            'call_control.debounce.threading.Thread', side_effect=self.make_thread
        )
        self.thread_patch.start()
        self.addCleanup(self.cleanup_workers)

    def make_thread(self, *args, **kwargs):
        thread = Thread(*args, **kwargs)
        self.threads.append(thread)
        return thread

    def cleanup_workers(self):
        for event in self.releases:
            event.set()
        for thread in self.threads:
            thread.join(2)
        self.thread_patch.stop()
        self.assertTrue(all(not t.is_alive() for t in self.threads))

    def test_latest_arguments_and_quiet_interval(self):
        done = threading.Event()
        calls = []

        def target(value, *, label):
            calls.append((value, label, time.monotonic()))
            done.set()

        wrapped = recall(target, 0.05)
        self.assertIsNone(wrapped(1, label='old'))
        start = time.monotonic()
        self.assertIsNone(wrapped(2, label='latest'))
        self.assertTrue(done.wait(2))
        self.assertEqual([(v, label) for v, label, _ in calls], [(2, 'latest')])
        self.assertGreaterEqual(calls[0][2] - start, 0.05)

    def test_later_request_restarts_quiet_interval(self):
        done = threading.Event()
        calls = []

        def target(value):
            calls.append((value, time.monotonic()))
            done.set()

        wrapped = recall(target, 0.15)
        wrapped('old')
        # A separated request must receive a full new interval.
        threading.Event().wait(0.03)
        start = time.monotonic()
        wrapped('new')
        self.assertTrue(done.wait(2))
        self.assertEqual([value for value, _ in calls], ['new'])
        self.assertGreaterEqual(calls[0][1] - start, 0.15)

    def test_multiple_rounds_and_idle_worker_exit(self):
        done = threading.Event()
        calls = []

        def target(value):
            calls.append(value)
            done.set()

        wrapped = recall(target, 0.01)
        self.assertEqual(self.threads, [])  # No thread just for creating a wrapper.
        for value in range(3):
            done.clear()
            wrapped(value)
            self.assertTrue(done.wait(2))
            self.threads[-1].join(2)
            self.assertFalse(self.threads[-1].is_alive())
        self.assertEqual(calls, [0, 1, 2])
        self.assertTrue(all(t.daemon for t in self.threads))

    def test_instances_are_independent(self):
        calls = []
        done = {'first': threading.Event(), 'second': threading.Event()}

        def target(name, value):
            calls.append((name, value))
            done[name].set()

        first = recall(target, 0.02)
        second = recall(target, 0.06)
        first('first', 1)
        second('second', 2)
        first('first', 3)
        self.assertTrue(done['first'].wait(2))
        self.assertTrue(done['second'].wait(2))
        self.assertCountEqual(calls, [('first', 3), ('second', 2)])

    def test_requests_during_execution_form_next_round(self):
        started = threading.Event()
        release = threading.Event()
        done = threading.Event()
        self.releases.append(release)
        calls = []

        def target(value):
            calls.append((value, time.monotonic()))
            if value == 1:
                started.set()
                release.wait(2)
            else:
                done.set()

        wrapped = recall(target, 0.04)
        wrapped(1)
        self.assertTrue(started.wait(2))
        wrapped(2)
        start = time.monotonic()
        wrapped(3)
        release.set()
        self.assertTrue(done.wait(2))
        self.threads[-1].join(2)
        self.assertEqual([v for v, _ in calls], [1, 3])
        self.assertGreaterEqual(calls[1][1] - start, 0.04)
        self.assertEqual(len(self.threads), 1)

    def test_expired_next_round_waits_for_running_target(self):
        started = threading.Event()
        release = threading.Event()
        done = threading.Event()
        self.releases.append(release)
        calls = []

        def target(value):
            calls.append(value)
            if value == 1:
                started.set()
                release.wait(2)
            else:
                done.set()

        wrapped = recall(target, 0.01)
        wrapped(1)
        self.assertTrue(started.wait(2))
        wrapped(2)
        self.assertFalse(done.wait(0.04))
        self.assertEqual(calls, [1])
        release.set()
        self.assertTrue(done.wait(2))
        self.assertEqual(calls, [1, 2])
        self.assertEqual(len(self.threads), 1)

    def test_failure_is_logged_and_next_round_still_runs(self):
        entered = threading.Event()
        release = threading.Event()
        done = threading.Event()
        self.releases.append(release)
        calls = []

        def target(value):
            calls.append(value)
            if value == 'fail':
                entered.set()
                release.wait(2)
                raise ValueError('expected failure')
            done.set()

        wrapped = recall(target, 0.01)
        with self.assertLogs('call_control.debounce', level='ERROR') as logs:
            wrapped('fail')
            self.assertTrue(entered.wait(2))
            wrapped('ok')
            release.set()
            self.assertTrue(done.wait(2))
            self.threads[-1].join(2)
        self.assertEqual(calls, ['fail', 'ok'])
        self.assertIn('ValueError: expected failure', logs.output[0])

    def test_bound_method_and_function_metadata(self):
        done = threading.Event()

        class Receiver:
            def receive(self, value):
                self.value = value
                done.set()

        receiver = Receiver()
        wrapped = recall(receiver.receive, 0.01)
        self.assertEqual(wrapped.__name__, 'receive')
        wrapped(42)
        self.assertTrue(done.wait(2))
        self.assertEqual(receiver.value, 42)

    def test_mutable_arguments_are_not_deep_copied(self):
        started = threading.Event()
        release = threading.Event()
        done = threading.Event()
        self.releases.append(release)
        observed = []

        def target(value):
            if value is None:
                started.set()
                release.wait(2)
            else:
                observed.append(value[:])
                done.set()

        wrapped = recall(target, 0.01)
        wrapped(None)
        self.assertTrue(started.wait(2))
        values = [1]
        wrapped(values)
        values.append(2)
        release.set()
        self.assertTrue(done.wait(2))
        self.assertEqual(observed, [[1, 2]])

    def test_invalid_wait_values(self):
        for value in (True, False, '1', None, object()):
            with self.subTest(value=value), self.assertRaises(TypeError):
                recall(lambda: None, value)
        for value in (0, -1, float('inf'), float('-inf'), float('nan'), 10**400):
            with self.subTest(value=value), self.assertRaises(ValueError):
                recall(lambda: None, value)
        recall(lambda: None, 1)
        recall(lambda: None, 1e300)
        self.assertEqual(self.threads, [])

    def test_invalid_targets(self):
        async def coroutine():
            return None

        async def async_generator():
            yield None

        def generator():
            yield None

        class Callable:
            def __call__(self):
                return None

        for target in (None, 1, len, Callable(), coroutine, async_generator, generator):
            with self.subTest(target=target), self.assertRaises(TypeError):
                recall(target, 0.01)
        self.assertEqual(self.threads, [])

    def test_process_exits_while_waiting_or_executing(self):
        scripts = [
            'from call_control import recall\ndef fn(): pass\nrecall(fn, 1e300)()',
            'from call_control import recall\nimport threading\n'
            'started = threading.Event()\n'
            'def fn():\n started.set()\n threading.Event().wait(60)\n'
            'recall(fn, 0.01)()\nassert started.wait(2)',
        ]
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
        for script in scripts:
            with self.subTest(script=script):
                result = subprocess.run(
                    [sys.executable, '-B', '-c', script],
                    env=env, capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, '')


if __name__ == '__main__':
    unittest.main()
