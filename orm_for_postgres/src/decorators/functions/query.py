import inspect
import re
from functools import wraps
from typing import Any, Callable

from orm_for_postgres.src.decorators.functions.with_context import With_context

_FIRST_WORD = re.compile(r"\s*(\w+)")
_READ_KEYWORDS = {"SELECT", "VALUES", "SHOW", "EXPLAIN"}
_WRITE_KEYWORDS = {"INSERT", "UPDATE", "DELETE", "WITH"}


def _build_query(sql: tuple[str, ...]) -> str:
    """Junta as partes, valida e garante o ';' final."""
    query = " ".join(part.strip() for part in sql if part.strip())
    if not query:
        raise ValueError("a query não pode ser vazia")
    return query if query.endswith(";") else query + ";"


def _bind_params(sig: inspect.Signature, args: tuple, kwargs: dict) -> tuple:
    """
    Converte os argumentos da chamada (posicionais e/ou nomeados) em uma
    tupla na ordem dos parâmetros da função, aplicando os valores default.
    """
    bound = sig.bind(*args, **kwargs)
    bound.apply_defaults()
    params: list[Any] = []
    for name, p in sig.parameters.items():
        value = bound.arguments[name]
        if p.kind is p.VAR_POSITIONAL:
            params.extend(value)
        elif p.kind is p.VAR_KEYWORD:
            raise TypeError(
                f"{name!r}: **kwargs não é suportado (os placeholders são posicionais)"
            )
        else:
            params.append(value)
    return tuple(params)


def _make_decorator(sql: tuple[str, ...], commit: bool) -> Callable:
    query = _build_query(sql)   # valida na hora de decorar, não na hora de chamar

    def decorator(func: Callable) -> Callable:
        sig = inspect.signature(func)
        parameters = tuple(sig.parameters.values())
        has_receiver = bool(
            parameters and parameters[0].name in {"self", "cls"}
        )
        query_sig = (
            sig.replace(parameters=parameters[1:])
            if has_receiver
            else sig
        )

        def execute(ctx, *args, should_commit: bool, rollback_on_error: bool, **kwargs):
            params = _bind_params(query_sig, args, kwargs)
            try:
                ctx.cursor.execute(query, params)
                result = (
                    [dict(row) for row in ctx.cursor.fetchall()]
                    if ctx.cursor.description is not None
                    else None
                )
                if should_commit:
                    ctx.conn.commit()
                return result
            except Exception:
                if rollback_on_error:
                    ctx.conn.rollback()
                raise

        @wraps(func)
        @With_context()
        def wrapper(ctx, *args, **kwargs):
            if has_receiver:
                if not args:
                    raise TypeError(
                        f"unbound query method {func.__qualname__} requires an instance"
                    )
                args = args[1:]
            return execute(
                ctx,
                *args,
                should_commit=commit,
                rollback_on_error=True,
                **kwargs,
            )

        def execute_with_context(ctx, *args, **kwargs):
            return execute(
                ctx,
                *args,
                should_commit=False,
                rollback_on_error=False,
                **kwargs,
            )

        wrapper.__query = sql
        wrapper.__original = func
        wrapper.__query_has_receiver__ = has_receiver
        wrapper.__execute_with_context__ = execute_with_context
        wrapper.__transaction_savepoint__ = getattr(
            func, "__transaction_savepoint__", False
        )
        if hasattr(func, "__transaction_rollback_to__"):
            wrapper.__transaction_rollback_to__ = func.__transaction_rollback_to__
        return wrapper

    return decorator


def QuerySelect(*sql: str) -> Callable:
    """
    Decorator para consultas que devolvem linhas.

    Exemplo:
        @QuerySelect("SELECT * FROM my_table WHERE id = %s LIMIT %s")
        def get_by_id(id: int, limit: int) -> list[dict]: ...

        get_by_id(1, 10)
        get_by_id(id=1, limit=10)     # também funciona
    """
    return _make_decorator(sql, commit=False)


def QueryInsert(*sql: str) -> Callable:
    """
    Decorator para INSERT / UPDATE / DELETE (faz commit).
    Com RETURNING, devolve as linhas; sem, devolve None.

    Exemplo:
        @QueryInsert("INSERT INTO my_table (col1, col2) VALUES (%s, %s)")
        def insert(col1: str, col2: str) -> None: ...
    """
    return _make_decorator(sql, commit=True)


QueryUpdate = QueryInsert
QueryDelete = QueryInsert


def Query(*sql: str) -> Callable:
    """
    Escolhe QuerySelect ou QueryInsert pela primeira palavra da query
    (sem diferenciar maiúsculas de minúsculas).

    Exemplo:
        @Query("SELECT * FROM my_table")
        def get_all() -> list[dict]: ...

        @Query("INSERT INTO my_table (a) VALUES (%s)")
        def add(a: str) -> None: ...
    """
    query = _build_query(sql)
    keyword = _FIRST_WORD.match(query).group(1).upper()

    if keyword in _READ_KEYWORDS:
        return QuerySelect(*sql)
    if keyword in _WRITE_KEYWORDS:
        return QueryInsert(*sql)
    raise ValueError(
        f"Query não reconhecida: começa com {keyword!r}. "
        f"Use QuerySelect ou QueryInsert explicitamente."
    )