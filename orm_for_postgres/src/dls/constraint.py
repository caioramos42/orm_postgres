class ConstraintExpression:
    def __init__(self, sql: str):
        self.sql = sql

    def __and__(self, other):
        return ConstraintExpression(f"({self.sql} AND {other.sql})")

    def __or__(self, other):
        return ConstraintExpression(f"({self.sql} OR {other.sql})")

    def __str__(self):
        return self.sql


def _literal(value) -> str:
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    if value is None:
        return "NULL"
    return str(value)


class ConstraintColumn:
    def __init__(self, name: str):
        self.name = name

    def _expr(self, op, value):
        return ConstraintExpression(f"{self.name} {op} {_literal(value)}")

    def __gt__(self, value): return self._expr(">", value)
    def __lt__(self, value): return self._expr("<", value)
    def __ge__(self, value): return self._expr(">=", value)
    def __le__(self, value): return self._expr("<=", value)
    def __eq__(self, value): return self._expr("=", value)
    def __ne__(self, value): return self._expr("<>", value)

    def _regex(self, op, pattern):
        if not isinstance(pattern, str):
            raise TypeError("regex pattern must be a str")
        return self._expr(op, pattern)

    def regex(self, pattern: str):       # ~
        return self._regex("~", pattern)

    def iregex(self, pattern: str):      # ~*  (ignora maiúsculas/minúsculas)
        return self._regex("~*", pattern)

    def not_regex(self, pattern: str):   # !~
        return self._regex("!~", pattern)

    def not_iregex(self, pattern: str):  # !~*
        return self._regex("!~*", pattern)

    __hash__ = object.__hash__


class _ColumnProxy:
    """Qualquer atributo acessado vira uma ConstraintColumn."""
    def __getattr__(self, name: str) -> ConstraintColumn:
        return ConstraintColumn(name)


