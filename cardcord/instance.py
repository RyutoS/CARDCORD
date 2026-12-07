"""Single-instance lock for the private state directory. Author: Ryuto."""
import contextlib
from pathlib import Path


@contextlib.contextmanager
def state_lock(directory: Path):
    """Prevent simultaneous browser sessions or access resets in the same profile."""
    path = directory / ".run.lock"
    with path.open("a+b") as handle:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            import msvcrt
        except ImportError:
            msvcrt = None
        if msvcrt:
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("CardCord já está usando essa pasta de dados. Feche a outra instância.") from exc
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError("CardCord já está usando essa pasta de dados. Feche a outra instância.") from exc
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)
