from datetime import datetime, timedelta

type HostTime = tuple[int, tuple[int, int | None]]

_MICROSECOND = timedelta(microseconds=1)


def host_time(stamp: datetime) -> HostTime:
    """Keep wall time and offset separate for Python's same-timezone comparison rule."""
    wall = timedelta(
        days=stamp.toordinal(),
        hours=stamp.hour,
        minutes=stamp.minute,
        seconds=stamp.second,
        microseconds=stamp.microsecond,
    )
    offset = stamp.utcoffset()
    return wall // _MICROSECOND, (
        0 if stamp.tzinfo is None else id(stamp.tzinfo),
        None if offset is None else offset // _MICROSECOND,
    )
