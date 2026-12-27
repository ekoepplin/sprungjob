"""dbt namespace stub for sqlfluff linting (issue #69). Loaded via
[sqlfluff:templater:jinja] library_path. Not used by dbt; returns plausible
BigQuery-flavoured SQL for the dbt.* cross-dialect helpers the models call."""


def safe_cast(expr, type_):
    return f"safe_cast({expr} as {type_})"


def dateadd(datepart, interval, from_date):
    return f"date_add({from_date}, interval {interval} {datepart})"


def concat(fields):
    # dbt's concat takes a single list of expressions, not *args.
    return "concat(" + ", ".join(fields) + ")"


def current_timestamp():
    return "current_timestamp()"


def date_trunc(datepart, timestamp):
    return f"date_trunc({timestamp}, interval 1 {datepart})"


def type_numeric():
    return "numeric"

def type_float():
    return "float64"


def type_string():
    return "string"
