"""dbt `api` namespace stub for sqlfluff linting (issue #69). Loaded via
[sqlfluff:templater:jinja] library_path. The models only use
api.Column.translate_type(), which in dbt maps a type name to the dialect's
type string; here it is the identity, except float maps to float64 (the alias
commented below)."""


# BigQuery spells the float type FLOAT64; sqlfluff's bigquery dialect rejects
# `cast(... as float)`. Map it so linted SQL stays parseable.
_TYPE_ALIASES = {"float": "float64"}


class _Column:
    @staticmethod
    def translate_type(data_type):
        return _TYPE_ALIASES.get(data_type, data_type)


Column = _Column()