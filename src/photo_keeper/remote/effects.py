from collections.abc import Callable

from photo_keeper.errors import KeeperError


def attempt(effect: Callable[..., object], /, *args: object) -> tuple[int, object]:
    """Carry the original host exception through the native call, including interrupts."""
    try:
        return 0, effect(*args)
    except KeeperError as error:
        return 1, error
    except OSError as error:
        return 2, error
    except BaseException as error:  # noqa: BLE001 -- Return it to the outer Python caller.
        return 3, error
