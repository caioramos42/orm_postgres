class EntityBase:
    __entity__ = True
    def get_query(cls) -> str:...
    
def set_entity_base(cls) -> EntityBase:
    namespace = dict(cls.__dict__)
    cls.__weakref__ = None
    namespace.pop("__dict__", None)
    namespace.pop("__weakref__", None)

    return type(
        cls.__name__,
        (EntityBase, *cls.__bases__),
        namespace
    )
    