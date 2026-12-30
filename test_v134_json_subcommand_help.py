"""v1.3.4 — `--json` help must describe the command that was asked about.

Reported as issue #3: `greet --help --json` returned the *root* parser's
help (`usage: demo [-h] <command> ...`) instead of `greet`'s own
(`usage: demo greet [-h] [--shout] [name]`).

The cause was structural, not a typo. In JSON mode stdout belongs to the
envelope, so `run()` redirected stdout while argparse parsed. That is
right for a parse error, but `--help` writes its text to stdout and then
raises SystemExit(0) — so the help text was thrown away with the
redirect, and the handler printed the root parser's help instead. The
exit code was 0 either way, so a script reading `result.help` could not
tell that the subcommand options were missing.

Both tests below fail against 1.3.6.
"""

import io
import json
import unittest
from contextlib import redirect_stdout

import tiny_cli as tc


def _json_envelope(app: tc.App, argv):
    """Run app with argv, return the parsed JSON envelope."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = app.run(argv=argv)
    lines = [ln for ln in buf.getvalue().splitlines() if ln.strip().startswith("{")]
    assert lines, "expected a JSON envelope line in stdout, got: " + buf.getvalue()
    return rc, json.loads(lines[-1])


class TestJsonHelpDescribesTheCommand(unittest.TestCase):
    def _demo_app(self) -> tc.App:
        app = tc.App(name="demo")

        @app.command()
        def greet(name: str, shout: bool = tc.option("--shout", default=False, type=bool, help="uppercase")):
            pass

        return app

    def test_subcommand_help_json_lists_subcommand_options(self):
        """The reported bug: JSON help named the root parser, not greet."""
        app = self._demo_app()
        rc, data = _json_envelope(app, ["greet", "--help", "--json"])
        self.assertEqual(rc, tc.OK)
        help_text = data["result"]["help"]
        self.assertIn("usage: demo greet", help_text)
        self.assertIn("--shout", help_text)
        self.assertNotIn("<command>", help_text)

    def test_json_and_text_help_agree_on_the_command(self):
        """Both modes must describe the same command."""
        app = self._demo_app()

        text_buf = io.StringIO()
        with redirect_stdout(text_buf):
            app.run(argv=["greet", "--help"])
        text_help = text_buf.getvalue()

        _, data = _json_envelope(app, ["greet", "--help", "--json"])
        json_help = data["result"]["help"]

        self.assertIn("usage: demo greet", text_help)
        self.assertIn("usage: demo greet", json_help)
        self.assertIn("--shout", text_help)
        self.assertIn("--shout", json_help)

    def test_root_help_json_still_describes_the_root(self):
        """The fix must not turn root help into subcommand help."""
        app = self._demo_app()
        rc, data = _json_envelope(app, ["--help", "--json"])
        self.assertEqual(rc, tc.OK)
        help_text = data["result"]["help"]
        self.assertIn("usage: demo", help_text)
        self.assertIn("<command>", help_text)

    def test_help_envelope_shape_is_unchanged(self):
        """The envelope contract other consumers rely on stays put."""
        app = self._demo_app()
        _, data = _json_envelope(app, ["greet", "--help", "--json"])
        self.assertEqual(data["exit_code"], tc.OK)
        self.assertIsNone(data["error"])
        self.assertIsNone(data["command"])
        self.assertIsNone(data["args"])
        self.assertIn("help", data["result"])


if __name__ == "__main__":
    unittest.main()
