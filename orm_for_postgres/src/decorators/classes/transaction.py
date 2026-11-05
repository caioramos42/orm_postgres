import inspect
import re
from functools import wraps
from typing import Any, Callable

from orm_for_postgres.src.decorators.functions.transactions import _parameter_values
from orm_for_postgres.src.decorators.functions.with_context import With_context


def _unwrap_descriptor(value: Any) -> Any:
    if isinstance(value, (staticmethod, classmethod)):
        return value.__func__
    return value


def SavePoint(func: Callable) -> Callable:
    target = _unwrap_descriptor(func)
    target.__transaction_savepoint__ = True
    return func


def Rollback(savepoint_func: Callable) -> Callable:
    savepoint = _unwrap_descriptor(savepoint_func)
    if not callable(savepoint):
        raise TypeError("Rollback target must be a query function")

    def decorator(func: Callable) -> Callable:
        target = _unwrap_descriptor(func)
        target.__transaction_rollback_to__ = savepoint
        return func

    return decorator


def Transaction(transaction_class: type) -> Callable:
    actions: list[tuple[str, Callable]] = []
    for name, descriptor in vars(transaction_class).items():
        func = _unwrap_descriptor(descriptor)
        if callable(getattr(func, "__execute_with_context__", None)):
            actions.append((name, func))

    if not actions:
        raise ValueError("transaction class must declare at least one Query method")

    action_indices = {id(func): index for index, (_, func) in enumerate(actions)}
    savepoint_names: dict[int, str] = {}
    rollback_targets: dict[int, int] = {}

    for index, (name, func) in enumerate(actions):
        if getattr(func, "__transaction_savepoint__", False):
            safe_name = re.sub(r"\W", "_", name)
            savepoint_names[index] = f"orm_sp_{index}_{safe_name}"

        rollback_target = getattr(func, "__transaction_rollback_to__", None)
        if rollback_target is not None:
            target_index = action_indices.get(id(rollback_target))
            if target_index is None or target_index >= index:
                raise ValueError(
                    f"Rollback target for {name!r} must be an earlier "
                    "query method in the transaction class"
                )
            if target_index not in savepoint_names:
                raise ValueError(
                    f"Rollback target for {name!r} must be marked with @SavePoint"
                )
            rollback_targets[index] = target_index

    needs_instance = any(
        getattr(func, "__query_has_receiver__", False)
        and not isinstance(
            vars(transaction_class).get(name), (staticmethod, classmethod)
        )
        for name, func in actions
    )

    def decorate(func_base: Callable) -> Callable:
        base_signature = inspect.signature(func_base)
        base_parameters = tuple(base_signature.parameters.values())
        receiver_name = (
            base_parameters[0].name
            if base_parameters and base_parameters[0].name in {"self", "cls"}
            else None
        )

        @wraps(func_base)
        @With_context()
        def transaction(ctx, *args, **kwargs):
            bound = base_signature.bind(*args, **kwargs)
            bound.apply_defaults()
            available_arguments = dict(bound.arguments)
            if receiver_name is not None:
                available_arguments.pop(receiver_name)

            transaction_instance = (
                transaction_class() if needs_instance else transaction_class
            )
            results = []
            for index, (name, func) in enumerate(actions):
                query = getattr(transaction_instance, name)
                query_args, query_kwargs = _parameter_values(
                    func, available_arguments
                )
                try:
                    result = query.__execute_with_context__(
                        ctx, *query_args, **query_kwargs
                    )
                except Exception:
                    target_index = rollback_targets.get(index)
                    if target_index is not None:
                        ctx.cursor.execute(
                            f"ROLLBACK TO SAVEPOINT {savepoint_names[target_index]}"
                        )
                    raise

                results.append(result)
                savepoint_name = savepoint_names.get(index)
                if savepoint_name is not None:
                    ctx.cursor.execute(f"SAVEPOINT {savepoint_name}")
            return results

        return transaction

    return decorate
