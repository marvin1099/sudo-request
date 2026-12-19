"""Unit tests for the hand-rolled CLI parser.

Only argv[0] is ever read as an option, and only when it starts with '-'.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from helpers import load_script

mod = load_script()


class ParseTest(unittest.TestCase):
    def test_plain_command(self):
        self.assertEqual(mod.parse_cli(["printf", "hi"]),
                         ("run", False, ["printf", "hi"]))

    def test_passthrough(self):
        self.assertEqual(mod.parse_cli(["-p", "printf", "hi"]),
                         ("sudo-passthrough", False, ["printf", "hi"]))
        self.assertEqual(mod.parse_cli(["-p", "-weird", "--foo"]),
                         ("sudo-passthrough", False, ["-weird", "--foo"]))
        self.assertEqual(mod.parse_cli(["-p", "-h"]),
                         ("sudo-help", False, ["-h"]))
        self.assertEqual(mod.parse_cli(["-p", "--help"]),
                         ("sudo-help", False, ["--help"]))
        self.assertEqual(mod.parse_cli(["-p", "-V"]),
                         ("sudo-version", False, ["-V"]))
        self.assertEqual(mod.parse_cli(["-p", "-v"]),
                         ("sudo-passthrough", False, ["-v"]))

    def test_delegated(self):
        self.assertEqual(mod.parse_cli(["-u", "echo", "x"]),
                         ("run", True, ["echo", "x"]))
        self.assertEqual(mod.parse_cli(["-up", "echo", "x"]),
                         ("run", True, ["echo", "x"]))
        self.assertEqual(mod.parse_cli(["-pu", "echo", "x"]),
                         ("run", True, ["echo", "x"]))

    def test_special_mode(self):
        self.assertEqual(mod.parse_cli(["-s", "pull"]),
                         ("special", False, ["pull"]))
        self.assertEqual(mod.parse_special_cli(["pull"]), {"op": "pull"})
        self.assertEqual(
            mod.parse_special_cli(
                ["set", "auto_accept", "ON", "maple quiet river"]),
            {"op": "set", "setting": "auto_accept", "value": "on",
             "phrase": "maple quiet river"})
        self.assertEqual(
            mod.parse_special_cli(
                ["set", "keep_sudo", "off", "--password-file",
                 "/tmp/sudo-password"]),
            {"op": "set", "setting": "keep_sudo", "value": "off",
             "phrase": "", "argv": ["/tmp/sudo-password"]})
        self.assertEqual(
            mod.parse_special_cli(["passphrase", "seed phrase"]),
            {"op": "passphrase", "phrase": "seed phrase"})
        self.assertEqual(
            mod.parse_special_cli(["password-file", "/tmp/sudo-password"]),
            {"op": "password-file", "argv": ["/tmp/sudo-password"]})

    def test_special_mode_rejects_bad_shapes(self):
        for args in ([], ["pull", "extra"], ["set", "auto_accept", "yes", "x"],
                     ["set", "terminal", "on", "x"],
                     ["set", "auto_accept", "on", "--password-file"],
                     ["set", "auto_accept", "on", "--password-file", ""],
                     ["passphrase", "phrase", "echo", "bad"],
                     ["password-file"], ["password-file", ""]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as ctx:
                mod.parse_special_cli(args)
            self.assertEqual(ctx.exception.code, 1)

    def test_lone_dash_is_command(self):
        self.assertEqual(mod.parse_cli(["-"]), ("run", False, ["-"]))

    def test_help_and_version(self):
        for argv in (["-h"], ["--help"]):
            with self.assertRaises(SystemExit) as ctx:
                mod.parse_cli(argv)
            self.assertEqual(ctx.exception.code, 0)
        for argv in (["-v"], ["-uh"], ["-uv"]):
            with self.assertRaises(SystemExit) as ctx:
                mod.parse_cli(argv)
            self.assertEqual(ctx.exception.code, 0)

    def test_help_documents_away_from_device_gate(self):
        self.assertIn("Use only when the user explicitly says they cannot reach",
                      mod.USAGE)
        self.assertIn("phrases work\nonce", mod.USAGE)
        self.assertIn("runs no command and approves no requests", mod.USAGE)
        self.assertIn("sudo-request -s password-file FILE", mod.USAGE)
        self.assertIn("sudo-request -s set SETTING VALUE --password-file FILE",
                      mod.USAGE)
        self.assertIn("Refreshing the sudo ticket alone is not enough",
                      mod.USAGE)
        self.assertIn("also approves requests already waiting", mod.USAGE)

    def test_unknown_options_rejected(self):
        for argv in (["-x"], ["-V"], ["-flag-locking-command"],
                     ["--"], ["--version"], ["--foo"]):
            with self.assertRaises(SystemExit) as ctx:
                mod.parse_cli(argv)
            self.assertEqual(ctx.exception.code, 1, argv)

    def test_missing_command_rejected(self):
        for argv in ([], ["-u"], ["-p"]):
            with self.assertRaises(SystemExit) as ctx:
                mod.parse_cli(argv)
            self.assertEqual(ctx.exception.code, 1, argv)

    def test_daemon_token(self):
        action, delegated, command = mod.parse_cli([mod._DAEMON_TOKEN])
        self.assertEqual((action, delegated, command), ("daemon", False, []))
        # The token must stand alone.
        with self.assertRaises(SystemExit) as ctx:
            mod.parse_cli([mod._DAEMON_TOKEN, "extra"])
        self.assertEqual(ctx.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
