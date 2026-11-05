import inspect
from functools import wraps
from typing import Any, Callable

from orm_for_postgres.src.decorators.functions.with_context import With_context


def _parameter_values(
    func: Callable,
    available_arguments: dict[str, Any],
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    signature = inspect.signature(func)
    parameters = tuple(signature.parameters.values())
    if getattr(func, "__query_has_receiver__", False) and parameters:
        parameters = parameters[1:]

    args = []
    kwargs = {}
    for parameter in parameters:
        if parameter.name not in available_arguments:
            if parameter.default is inspect.Parameter.empty:
                raise TypeError(
                    f"transaction is missing argument {parameter.name!r} "
                    f"required by query {func.__qualname__}"
                )
            continue
        value = available_arguments[parameter.name]
        if parameter.kind is parameter.POSITIONAL_ONLY:
            args.append(value)
        elif parameter.kind in (
            parameter.POSITIONAL_OR_KEYWORD,
            parameter.KEYWORD_ONLY,
        ):
            kwargs[parameter.name] = value
    return tuple(args), kwargs


def Transaction(*funcs: Callable) -> Callable:
    """Execute Query methods in order, either directly or via a decorator."""
    if not funcs:
        raise ValueError("Transaction requires at least one query")

    queries: list[tuple[Callable, bool, bool]] = []
    for func in funcs:
        executor = getattr(func, "__execute_with_context__", None)
        if not callable(executor):
            raise TypeError(
                "Transaction accepts only functions decorated with Query, "
                "QuerySelect, or QueryInsert"
            )
        has_receiver = getattr(func, "__query_has_receiver__", False)
        is_bound_method = getattr(func, "__self__", None) is not None
        queries.append((executor, has_receiver, is_bound_method))

    def execute_queries(ctx, *args, **kwargs):
        results = []
        for executor, has_receiver, is_bound_method in queries:
            query_args = args
            if has_receiver and not is_bound_method:
                if not query_args:
                    raise TypeError("an instance is required for an unbound query method")
                query_args = query_args[1:]
            results.append(executor(ctx, *query_args, **kwargs))
        return results

    def decorate(func_base: Callable) -> Callable:
        base_signature = inspect.signature(func_base)
        base_parameters = tuple(base_signature.parameters.values())
        has_receiver = bool(
            base_parameters and base_parameters[0].name in {"self", "cls"}
        )
        receiver_name = base_parameters[0].name if has_receiver else None

        @wraps(func_base)
        @With_context()
        def transaction(ctx, *args, **kwargs):
            bound = base_signature.bind(*args, **kwargs)
            bound.apply_defaults()
            available_arguments = dict(bound.arguments)
            if receiver_name is not None:
                available_arguments.pop(receiver_name)

            results = []
            for func, (executor, _, _) in zip(funcs, queries):
                query_args, query_kwargs = _parameter_values(
                    func, available_arguments
                )
                results.append(executor(ctx, *query_args, **query_kwargs))
            return results

        return transaction

    @wraps(funcs[0])
    def transaction_or_decorator(*args, **kwargs):
        if (
            len(args) == 1
            and not kwargs
            and callable(args[0])
            and not hasattr(args[0], "__execute_with_context__")
        ):
            return decorate(args[0])

        return With_context()(execute_queries)(*args, **kwargs)

    return transaction_or_decorator
