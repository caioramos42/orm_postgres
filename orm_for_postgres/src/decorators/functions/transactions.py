from typing import Any, Callable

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