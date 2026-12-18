"""`modules` stub for sqlfluff linting (issue #69).

sqlfluff's jinja templater loads every file of library_path as a module and binds it under
the file's name, so the global `modules` here is a real Python module. job_tags_web_export
(#144) renders modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime(...):
the chain runs through modules.datetime, so `timezone` has to live there as well, next to
`datetime`. Everything below stands in for the standard-library objects of that chain."""

import datetime as _dt


class _StrftimeResult:
    """The value of .now(): only strftime() is called on it."""

    @staticmethod
    def strftime(fmt):
        return _dt.date(2026, 1, 20).strftime(fmt)


class _NowCallable:
    """Stands in for datetime.datetime, the class holding now()."""

    @staticmethod
    def now(tz=None):
        return _StrftimeResult()


class _DatetimeNamespace:
    """Stands in for the datetime module: .datetime is the class, .timezone the UTC marker."""

    datetime = _NowCallable
    timezone = "UTC"


# The name the model reaches through: modules.datetime.
datetime = _DatetimeNamespace
