"""Run FFmpeg and Blender without a shell, honouring cancellation."""

import subprocess
import tempfile
import time

from app.services.job_errors import JobError


def run_tool(command: list[str], check_cancelled, cwd=None, env=None, log_path=None) -> None:
    """Run to completion. The program's output is kept at log_path if given."""
    with open(log_path, "w+b") if log_path else tempfile.TemporaryFile() as log:
        try:
            process = subprocess.Popen(
                command, cwd=cwd, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL
            )
        except OSError as exc:
            raise JobError(
                f"Cannot run '{command[0]}'. Install it or set its path in .env."
            ) from exc
        try:
            while process.poll() is None:
                check_cancelled()
                time.sleep(0.2)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode != 0:
            log.seek(0)
            raise JobError(f"{command[0]} failed: {summarize(log.read())}")


def summarize(output: bytes) -> str:
    """Prefer the lines naming the error; both tools print much progress noise."""
    lines = output.decode(errors="replace").splitlines()
    errors = dict.fromkeys(line.strip() for line in lines if "error" in line.lower())
    return ("\n".join(errors) or "\n".join(lines))[-1500:]
