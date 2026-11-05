import inspect
from functools import wraps
from typing import Any, Callable

from orm_for_postgres.src.decorators.functions.with_context import With_context

class TransactionDecoratorFunction:
    def __init__(self, func: Callable, roll_back: Callable, save_point: bool):
        self.__roll_back: TransactionDecoratorFunction
        self.__save_point: bool
    
    def set_rollback(self, rollback: TransactionDecoratorFunction) -> None:
        self.__roll_back = rollback

    def set_savepoint(self) -> None:
        self.__save_point = True
    
    def __call__(self, *args: Any, **kwds: Any) -> Any: pass
        
def Rollback(last_point: Callable) -> Callable:
    def decorator(now: Callable) -> TransactionDecoratorFunction:
        transaction_decorator_function: TransactionDecoratorFunction = TransactionDecoratorFunction(now, last_point, False)
        return transaction_decorator_function
    return decorator

def SavePoint(now: TransactionDecoratorFunction) -> TransactionDecoratorFunction:
    now.set_savepoint()
    return now


def Transaction(*funcs: Callable) -> Callable:
    """Run Query-decorated functions in one context.

    Can be used as ``@Transaction(query_a, query_b)`` or called directly as
    ``Transaction(query_a, query_b)(...)``.
    """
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
            for func, (executor, query_has_receiver, _) in zip(funcs, queries):
                query_signature = inspect.signature(func)
                query_parameters = tuple(query_signature.parameters.values())
                if query_has_receiver and query_parameters:
                    query_parameters = query_parameters[1:]

                query_args = []
                query_kwargs = {}
                for parameter in query_parameters:
                    if parameter.name not in available_arguments:
                        continue
                    value = available_arguments[parameter.name]
                    if parameter.kind is parameter.POSITIONAL_ONLY:
                        query_args.append(value)
                    elif parameter.kind in (
                        parameter.POSITIONAL_OR_KEYWORD,
                        parameter.KEYWORD_ONLY,
                    ):
                        query_kwargs[parameter.name] = value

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
