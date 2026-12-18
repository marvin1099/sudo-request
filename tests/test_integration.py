"""End-to-end tests with the fake-sudo fixture.

A real daemon (temp socket/config) serves real client processes; the
fake `sudo` on PATH pretends the timestamp is valid, so no password is
needed. Covers stdout/stderr/exit codes/stdin, cwd isolation, the audit
log, timeout-deny, and the sudo-password path (proving the daemon never
steals password keystrokes from sudo).
"""

import json
import base64
import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from helpers import DaemonCase, base_config, load_script


class RoundtripTest(DaemonCase, unittest.TestCase):
    def setUp(self):
        self.start_daemon()

    def test_echo_delegated_and_sudo(self):
        out = self.run_client("-u", "echo", "hello")
        self.assertEqual((out.returncode, out.stdout), (0, b"hello\n"))
        out = self.run_client("echo", "hello-sudo")
        self.assertEqual((out.returncode, out.stdout), (0, b"hello-sudo\n"))

    def test_exit_code_and_stderr(self):
        out = self.run_client("-u", "sh", "-c", "echo to-err >&2; exit 42")
        self.assertEqual(out.returncode, 42)
        self.assertEqual(out.stderr, b"to-err\n")

    def test_stdin_pipe(self):
        out = self.run_client("-u", "cat", input=b"piped-data\n")
        self.assertEqual((out.returncode, out.stdout), (0, b"piped-data\n"))

    def test_passthrough_dash_command(self):
        out = self.run_client("-p", "echo", "fine")
        self.assertEqual(out.stdout, b"fine\n")

    def test_concurrent_cwd_isolation(self):
        da = os.path.join(self.tmp, "cwda")
        db = os.path.join(self.tmp, "cwdb")
        os.makedirs(da)
        os.makedirs(db)
        for _ in range(3):
            results = {}
            threads = [
                threading.Thread(
                    target=lambda d, k: results.update(
                        {k: self.run_client("-u", "pwd", cwd=d)}),
                    args=(d, k))
                for d, k in ((da, "a"), (db, "b"))
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=20)
            self.assertEqual(results["a"].stdout.strip(), os.fsencode(da))
            self.assertEqual(results["b"].stdout.strip(), os.fsencode(db))


class AuditLogTest(DaemonCase, unittest.TestCase):
    def audit_file(self):
        return os.path.join(self.tmp, "audit.jsonl")

    def read_audit(self):
        with open(self.audit_file(), encoding="utf-8") as fh:
            return [json.loads(line) for line in fh]

    def setUp(self):
        self.start_daemon({"audit_log": "{TMP}/audit.jsonl"})

    def test_entry_fields_and_defaults(self):
        out = self.run_client("-u", "echo", "hi")
        self.assertEqual(out.returncode, 0)
        entries = self.read_audit()
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertEqual(e["command"], ["echo", "hi"])
        self.assertEqual(e["decision"], "auto-accepted")
        self.assertEqual(e["exit"], 0)
        self.assertEqual(e["mode"], "delegated")
        self.assertIn("uid", e)
        self.assertIn("env", e)
        # Output is off by default so the log can't fill up fast.
        self.assertNotIn("stdout", e)
        self.assertNotIn("stderr", e)

    def test_stdin_captured(self):
        self.run_client("-u", "cat", input=b"logged-input\n")
        entries = self.read_audit()
        self.assertEqual(entries[-1]["stdin"], "logged-input\n")

    def test_output_capture_opt_in(self):
        self.start_daemon({"audit_log": "{TMP}/audit.jsonl",
                           "audit_stdout": True, "audit_stderr": True})
        self.run_client("-u", "sh", "-c", "echo out; echo err >&2")
        entries = self.read_audit()
        self.assertEqual(entries[-1]["stdout"], "out\n")
        self.assertEqual(entries[-1]["stderr"], "err\n")

    def test_phrase_authorized_setting_change_is_logged_without_phrase(self):
        phrase = "maple amber river sparrow"
        mod = load_script()
        self.start_daemon({
            "audit_log": "{TMP}/audit.jsonl",
            "auto_accept": False,
            "special_access": {
                "settings_phrases": [mod._new_phrase_record(phrase)],
                "password_phrases": [],
            },
        })

        out = self.run_client("-s", "set", "auto_accept", "on", phrase)
        self.assertEqual(out.returncode, 0, out.stderr)
        entries = self.read_audit()
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["mode"], "settings")
        self.assertEqual(entry["operation"], "set")
        self.assertEqual(entry["setting"], "auto_accept")
        self.assertEqual(entry["value"], "on")
        self.assertEqual(entry["decision"], "changed")
        self.assertNotIn(phrase, json.dumps(entry))


class DenyTest(DaemonCase, unittest.TestCase):
    def test_confirm_timeout_denies(self):
        # auto_accept off + no one answering: the confirm timeout
        # denies the request instead of hanging forever.
        self.start_daemon({"auto_accept": False, "confirm_timeout": 2})
        out = self.run_client("-u", "echo", "never", timeout=20)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"denied", out.stderr)


class PasswordTest(DaemonCase, unittest.TestCase):
    def test_password_reaches_sudo_unstolen(self):
        """Fake sudo demands a password line on stdin.

        The daemon must suspend its own stdin grabbing while sudo reads,
        so the secret lands in sudo (auth succeeds) and never shows up
        as an "unknown command" in the daemon window.
        """
        rfd, wfd = os.pipe()
        # wfd stays open in the test: the pipe never hits EOF while waiting.
        self.start_daemon(
            {"auto_accept": True},
            stdin=rfd,
            extra_env={"FAKE_SUDO_UNLOCKED": "0",
                       "FAKE_SUDO_PASSWORD": "secret"})
        os.close(rfd)
        result = {}

        def client():
            result["out"] = self.run_client("-u", "echo", "unlocked",
                                            timeout=20)

        t = threading.Thread(target=client)
        t.start()
        time.sleep(2)  # let the worker reach sudo's password read
        os.write(wfd, b"secret\n")
        t.join(timeout=25)
        os.close(wfd)
        out = result["out"]
        self.assertEqual(out.returncode, 0)
        self.assertEqual(out.stdout, b"unlocked\n")
        self.assertNotIn("unknown command 'secret'", self.daemon_log_text())


class SpecialAccessTest(DaemonCase, unittest.TestCase):
    def setUp(self):
        phrases = [
            "maple amber river sparrow",
            "copper meadow quiet lantern",
            "willow planet cedar orbit",
            "orange fox valley sail",
        ]
        mod = load_script()
        records = [mod._new_phrase_record(phrase) for phrase in phrases]
        self.phrases = phrases
        self.start_daemon({
            "auto_accept": False,
            "special_access": {
                "settings_phrases": records,
                "password_phrases": [],
            },
        })

    def test_pull_is_phrase_free_and_settings_codes_are_one_use(self):
        out = self.run_client("-s", "pull")
        self.assertEqual(out.returncode, 0)
        state = json.loads(out.stdout)
        self.assertFalse(state["auto_accept"])
        self.assertTrue(state["sudo_unlocked"])
        self.assertEqual(state["settings_phrases_remaining"], 4)

        out = self.run_client("-s", "set", "auto_accept", "on",
                              self.phrases[0])
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(b"auto_accept=on", out.stdout)
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertTrue(state["auto_accept"])
        self.assertEqual(state["settings_phrases_remaining"], 3)

        reused = self.run_client("-s", "set", "auto_accept", "off",
                                 self.phrases[0])
        self.assertEqual(reused.returncode, 1)
        out = self.run_client("-s", "set", "auto_accept", "off",
                              self.phrases[1])
        self.assertEqual(out.returncode, 0, out.stderr)
        out = self.run_client("-s", "set", "keep_sudo", "on",
                              self.phrases[2])
        self.assertEqual(out.returncode, 0, out.stderr)
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertTrue(state["keep_sudo"])
        out = self.run_client("-s", "set", "keep_sudo", "off",
                              self.phrases[3])
        self.assertEqual(out.returncode, 0, out.stderr)
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertFalse(state["auto_accept"])
        self.assertFalse(state["keep_sudo"])


class SpecialPasswordTest(DaemonCase, unittest.TestCase):
    def setUp(self):
        self.phrase = "walnut orbit harbor moonlight"
        mod = load_script()
        record = mod._new_phrase_record(self.phrase)
        # The test-only fake gpg yields the fake sudo password for decrypt.
        record["encrypted_password"] = base64.b64encode(
            b"fake-ciphertext").decode("ascii")
        self.start_daemon({
            "auto_accept": True,
            "keep_sudo": True,
            "audit_log": "{TMP}/audit.jsonl",
            "special_access": {
                "settings_phrases": [],
                "password_phrases": [record],
            },
        }, extra_env={"FAKE_SUDO_UNLOCKED": "0",
                      "FAKE_SUDO_PASSWORD": "secret"})

    def test_password_phrase_refreshes_ticket_without_running_a_command(self):
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertFalse(state["sudo_unlocked"])

        out = self.run_client("-s", "passphrase", self.phrase)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout,
                         b"sudo timestamp refreshed; no command was run\n")
        self.assertNotIn(self.phrase.encode(), self.daemon_log_text().encode())
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertTrue(state["sudo_unlocked"])

        command = self.run_client("echo", "one-time-unlocked-command")
        self.assertEqual(command.returncode, 0, command.stderr)
        self.assertEqual(command.stdout, b"one-time-unlocked-command\n")

        reused = self.run_client("-s", "passphrase", self.phrase)
        self.assertEqual(reused.returncode, 1)
        self.assertIn(b"invalid, already used", reused.stderr)

    def test_private_password_file_refreshes_ticket_and_remains_for_user(self):
        path = os.path.join(self.tmp, "sudo-password")
        with open(path, "wb") as fh:
            fh.write(b"secret\n")
        os.chmod(path, 0o600)

        before = json.loads(self.run_client("-s", "pull").stdout)
        self.assertFalse(before["sudo_unlocked"])
        out = self.run_client("-s", "password-file", path)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout,
                         b"sudo timestamp refreshed; no command was run\n")
        self.assertTrue(os.path.exists(path))
        after = json.loads(self.run_client("-s", "pull").stdout)
        self.assertTrue(after["sudo_unlocked"])
        self.assertNotIn(b"secret", self.daemon_log_text().encode())
        with open(os.path.join(self.tmp, "audit.jsonl"),
                  encoding="utf-8") as fh:
            audit_text = fh.read()
        self.assertNotIn("secret", audit_text)
        self.assertNotIn(path, audit_text)
        audit_entry = json.loads(audit_text)
        self.assertEqual(audit_entry["source"], "password-file")
        os.unlink(path)

    def test_password_file_authorizes_runtime_setting_change(self):
        path = os.path.join(self.tmp, "admin-password")
        with open(path, "wb") as fh:
            fh.write(b"secret\n")
        os.chmod(path, 0o600)

        out = self.run_client(
            "-s", "set", "auto_accept", "off", "--password-file", path)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, b"auto_accept=off (runtime only)\n")
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertFalse(state["auto_accept"])
        self.assertTrue(state["sudo_unlocked"])
        self.assertTrue(os.path.exists(path))

        with open(os.path.join(self.tmp, "audit.jsonl"),
                  encoding="utf-8") as fh:
            audit_text = fh.read()
        self.assertNotIn("secret", audit_text)
        self.assertNotIn(path, audit_text)
        audit_entry = json.loads(audit_text)
        self.assertEqual(audit_entry["mode"], "settings")
        self.assertEqual(audit_entry["setting"], "auto_accept")
        self.assertEqual(audit_entry["value"], "off")
        self.assertEqual(audit_entry["authorization"], "password-file")
        os.unlink(path)

    def test_password_file_setting_change_rejects_bad_password(self):
        path = os.path.join(self.tmp, "admin-password")
        with open(path, "wb") as fh:
            fh.write(b"wrong-password\n")
        os.chmod(path, 0o600)

        out = self.run_client(
            "-s", "set", "auto_accept", "off", "--password-file", path)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"sudo rejected", out.stderr)
        state = json.loads(self.run_client("-s", "pull").stdout)
        self.assertTrue(state["auto_accept"])
        self.assertFalse(state["sudo_unlocked"])
        os.unlink(path)

    def test_password_file_rejects_insecure_permissions_and_symlinks(self):
        path = os.path.join(self.tmp, "sudo-password")
        with open(path, "wb") as fh:
            fh.write(b"secret\n")
        os.chmod(path, 0o644)

        out = self.run_client("-s", "password-file", path)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"must not allow group/other access", out.stderr)
        self.assertFalse(json.loads(self.run_client("-s", "pull").stdout)
                         ["sudo_unlocked"])

        os.chmod(path, 0o600)
        link = os.path.join(self.tmp, "password-link")
        os.symlink(path, link)
        out = self.run_client("-s", "password-file", link)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"cannot safely open password file", out.stderr)


if __name__ == "__main__":
    unittest.main()
