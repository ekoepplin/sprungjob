"""dbt namespace stub for sqlfluff linting (issue #69). Loaded via
[sqlfluff:templater:jinja] library_path. Not used by dbt; returns plausible
BigQuery-flavoured SQL for the dbt.* cross-dialect helpers the models call."""


def safe_cast(expr, type_):
    return f"safe_cast({expr} as {type_})"


def dateadd(datepart, interval, from_date):
    return f"date_add({from_date}, interval {interval} {datepart})"


def concat(*parts):
    return " || ".join(str(part) for part in parts)


def current_timestamp():
    return "current_timestamp()"