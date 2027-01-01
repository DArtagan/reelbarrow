import subprocess
import tempfile
from collections.abc import Iterable, Sequence
from contextlib import suppress


class AnalysisError(Exception):
    """A measurement could not be made, or its result cannot be trusted."""


def run(command: Sequence[str]) -> bytes:
    """Run a measuring tool and return its stdout, raising if it fails."""
    # A tool that cannot be started raises OSError, left uncaught. That is a
    # broken install, not a fact about the file, and as an AnalysisError it
    # would read as every file on the share failing to measure.
    result = subprocess.run(command, capture_output=True, check=False)
    _check(command, result.returncode, result.stderr)
    return result.stdout


def pipe(source: Sequence[str], sink: Sequence[str]) -> bytes:
    """Run `source | sink` and return the sink's stdout, raising as run() does.

    The source's output streams into the sink without passing through Python:
    a feature's decoded audio is hundreds of megabytes.
    """
    # The source's stderr goes to a file, not a pipe: nothing reads a pipe until
    # the sink exits, and a source that filled one would stall both.
    with tempfile.TemporaryFile() as source_stderr:
        producer = subprocess.Popen(
            source, stdout=subprocess.PIPE, stderr=source_stderr
        )
        assert producer.stdout is not None
        try:
            result = subprocess.run(
                sink, stdin=producer.stdout, capture_output=True, check=False
            )
        finally:
            producer.stdout.close()
            producer.wait()
        source_stderr.seek(0)
        _check(source, producer.returncode, source_stderr.read())
    _check(sink, result.returncode, result.stderr)
    return result.stdout


def feed(sink: Sequence[str], chunks: Iterable[bytes]) -> bytes:
    """Run `sink` on `chunks` and return its stdout, raising as run() does: for
    a stretch of a file, which a tool can't be told to read alone. What the
    sink prints is small, so it is read once everything has been given."""
    with tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(
            sink, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr
        )
        assert process.stdin is not None
        assert process.stdout is not None
        try:
            for chunk in chunks:
                process.stdin.write(chunk)
            process.stdin.close()
        except BrokenPipeError:
            # It stopped reading, and says why as it exits.
            pass
        except BaseException:
            # Left to end, it would print a result of what it had been given.
            process.kill()
            with suppress(BrokenPipeError):
                process.stdin.close()
            process.stdout.close()
            process.wait()
            raise
        output = process.stdout.read()
        process.wait()
        stderr.seek(0)
        _check(sink, process.returncode, stderr.read())
    return output


def _check(command: Sequence[str], returncode: int, stderr: bytes) -> None:
    if returncode != 0:
        message = stderr.decode(errors="replace").strip()
        raise AnalysisError(f"{command[0]} exited {returncode}: {message}")
