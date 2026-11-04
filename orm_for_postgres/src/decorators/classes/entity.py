"""
Decorator `Entity` com regras de FK (chave estrangeira) configuráveis.

Prioridade na resolução de uma coluna cujo tipo é outra Entity:
    1. ForeignKey(...) explícito no Annotated      (sempre vence)
    2. fk_rules / extra_fk_rules do usuário
    3. Regras default (DEFAULT_FK_RULES)
    4. TypeError claro se nada casar

Uso:
    @Entity                                    # regras default
    class Post:
        id: int
        user_id: User

    @Entity(extra_fk_rules=[minha_regra])      # a sua primeiro, depois as default
    class Comment: ...

    @Entity(fk_rules=[minha_regra])            # só a sua
    class Tag: ...

    @Entity(use_default_fk_rules=False)        # nenhuma inferência automática
    class Log: ...

    @Entity(table_name="usuarios")             # nome de tabela customizado
    class User: ...
"""
import enum
import inspect
import math
import re
from dataclasses import dataclass
from types import UnionType
from typing import (
    Annotated,
    Any,
    Callable,
    Protocol,
    Sequence,
    TypeVar,
    Union,
    dataclass_transform,
    get_args,
    get_origin,
    overload,
)

from orm_for_postgres.src.constraints.constraints import (
    DBConstraint,
    ForeignKey,
    Identity,
    Nullable,
    PrimaryKey,
)
from orm_for_postgres.src.decorators.classes.base_entity import (
    EntityBase,
    set_entity_base,
)
from orm_for_postgres.src.types.checkers import get_sql_type

T = TypeVar("T")


# --------------------------------------------------------------------------- #
# Regras de FK
# --------------------------------------------------------------------------- #

def to_sql_literal(value: Any) -> str:
    """Converte um valor Python em literal SQL."""
    if isinstance(value, _RawSQL):
        return value.expression
    if value is None:
        return "NULL"
    if isinstance(value, bool):                      # antes de int (bool é int)
        return "TRUE" if value else "FALSE"
    if isinstance(value, enum.Enum):                 # antes de int/str (IntEnum, StrEnum)
        return to_sql_literal(value.value)
    if isinstance(value, float):
        return str(value) if math.isfinite(value) else f"'{value}'"
    if isinstance(value, Decimal):
        return str(value) if value.is_finite() else f"'{value}'"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return f"'{value.isoformat()}'"
    if isinstance(value, dt.timedelta):
        return f"'{value.total_seconds()} seconds'"
    if isinstance(value, uuid.UUID):
        return f"'{value}'"
    if isinstance(value, (bytes, bytearray)):
        return "'\\x" + bytes(value).hex() + "'"
    if isinstance(value, dict):
        return to_sql_literal(json.dumps(value))
    raise TypeError(
        f"valor default do tipo {type(value).__name__} não suportado; "
        f'use sql("...") para escrever a expressão SQL manualmente'
    )

def _default_clause(name: str, default: Any, nullable: bool) -> str:
    """Devolve 'DEFAULT <literal>' ou '' quando não há default."""
    if default is _MISSING:
        return ""
    if default is None:
        if nullable:
            return ""          # NULL já é o default implícito de uma coluna nullable
        raise TypeError(
            f"column {name!r}: default None em coluna NOT NULL; "
            f"use Optional[...] ou outro valor"
        )
    return f"DEFAULT {to_sql_literal(default)}"
 
 
def _get_default(cls: type, name: str) -> Any:
    """Valor atribuído a `name` na classe (ou nas bases), ou _MISSING."""
    for klass in cls.__mro__:
        if klass is object or klass is EntityBase:
            continue
        if name in vars(klass):
            return vars(klass)[name]
    return _MISSING


@dataclass(frozen=True)
class FKContext:
    """Informações que uma regra recebe para decidir se casa ou não."""
    attr_name: str                       # ex: "owner_user_id"
    target: type[EntityBase]             # ex: User
    target_columns: dict[str, Any]       # nome -> tipo base da coluna da entidade alvo
    nullable: bool


@dataclass(frozen=True)
class FKResolution:
    """Resultado de uma regra: qual coluna da entidade alvo é referenciada."""
    reference_column: str


class FKRule(Protocol):
    """Regra: devolve FKResolution se se aplica, ou None se não se aplica."""
    def __call__(self, ctx: FKContext) -> FKResolution | None: ...


def to_snake(name: str) -> str:
    """UserAccount -> user_account"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _find_sublist(haystack: list[str], needle: list[str]) -> int:
    """Índice onde `needle` aparece contíguo em `haystack`, ou -1."""
    n = len(needle)
    for i in range(len(haystack) - n + 1):
        if haystack[i:i + n] == needle:
            return i
    return -1


def default_name_rule(ctx: FKContext) -> FKResolution | None:
    """
    user_id         -> User.id
    owner_user_id   -> User.id
    user_email      -> User.email
    user_account_id_fk  -> UserAccount.id
    """
    cls_tokens = to_snake(ctx.target.__name__).split("_")
    attr_tokens = ctx.attr_name.lower().split("_")[:-1] if ctx.attr_name.lower().endswith("_fk") else ctx.attr_name.lower().split("_")
    pos = _find_sublist(attr_tokens, cls_tokens)
    if pos == -1:
        return None

    rest = attr_tokens[pos + len(cls_tokens):]
    ref_col = "_".join(rest) if rest else "id"

    if ref_col not in ctx.target_columns:
        return None
    return FKResolution(reference_column=ref_col)


DEFAULT_FK_RULES: tuple[FKRule, ...] = (default_name_rule,)


def resolve_fk(ctx: FKContext, rules: Sequence[FKRule]) -> FKResolution | None:
    """A primeira regra que responder vence."""
    for rule in rules:
        result = rule(ctx)
        if result is not None:
            return result
    return None


# --------------------------------------------------------------------------- #
# Parsing de anotações
# --------------------------------------------------------------------------- #

def parse_column(annotation) -> tuple[Any, bool, list[DBConstraint]]:
    """Retorna (tipo_base, nullable, [marcadores])."""
    nullable = False
    markers: list[DBConstraint] = []
    while True:
        origin = get_origin(annotation)
        if origin is Annotated:
            base, *meta = get_args(annotation)
            markers.extend(m for m in meta if isinstance(m, DBConstraint))
            annotation = base
        elif origin is Union or origin is UnionType:
            args = get_args(annotation)
            rest = [a for a in args if a is not type(None)]
            if len(rest) == len(args) or len(rest) != 1:
                raise TypeError(
                    f"unsupported union {annotation!r}; only Optional[X] is supported"
                )
            nullable = True
            annotation = rest[0]
        else:
            return annotation, nullable, markers


def collect_annotations(cls: type) -> dict[str, Any]:
    """Anotações da classe e das bases (a classe filha sobrescreve a base)."""
    result: dict[str, Any] = {}
    for klass in reversed(cls.__mro__):
        if klass is object or klass is EntityBase:
            continue
        result.update(inspect.get_annotations(klass, eval_str=True))
    return result


def _target_columns(target: type) -> dict[str, Any]:
    """nome -> tipo base das colunas da entidade alvo."""
    annotations = collect_annotations(target)
    columns = {n: parse_column(a)[0] for n, a in annotations.items()}
    # Se a alvo não declara "id", o Entity injeta "id SERIAL" (inteiro).
    columns.setdefault("id", int)
    return columns


def _is_entity(base: Any) -> bool:
    return isinstance(base, type) and issubclass(base, EntityBase)


# --------------------------------------------------------------------------- #
# Geração do SQL de cada coluna
# --------------------------------------------------------------------------- #

def get_column_sql(
    name: str,
    annotation,
    rules: Sequence[FKRule],
) -> tuple[str, bool]:
    """Retorna (sql_da_coluna, é_primary_key)."""
    base, nullable, markers = parse_column(annotation)

    # Nullable como marcador equivale a Optional[...]
    if any(isinstance(m, Nullable) for m in markers):
        nullable = True
    markers = [m for m in markers if not isinstance(m, Nullable)]

    # ---- Coluna cujo tipo é outra Entity -> chave estrangeira ------------- #
    if _is_entity(base):
        fk_marker = next((m for m in markers if isinstance(m, ForeignKey)), None)
        target_cols = _target_columns(base)

        if fk_marker is None:
            resolution = resolve_fk(FKContext(name, base, target_cols, nullable), rules)
            if resolution is None:
                raise TypeError(
                    f"column {name!r}: nenhuma regra de FK casou para "
                    f"{base.__name__}. Use Annotated[..., ForeignKey(...)] "
                    f"ou passe uma regra em fk_rules/extra_fk_rules."
                )
            fk_marker = ForeignKey(
                reference=base,
                table_column=name,
                reference_column=resolution.reference_column,
            )

        ref_column = fk_marker.reference_column
        if ref_column not in target_cols:
            raise TypeError(
                f"column {name!r}: {base.__name__} não possui a coluna {ref_column!r}"
            )

        parts = [get_sql_type(name, target_cols[ref_column])]
        if not nullable:
            parts.append("NOT NULL")
        parts.append(fk_marker.column_sql())
        return " ".join(parts), False

    # ---- Coluna normal ---------------------------------------------------- #
    is_pk = any(isinstance(m, PrimaryKey) for m in markers)
    if is_pk and not any(isinstance(m, Identity) for m in markers):
        markers.append(Identity())

    if nullable:
        for m in markers:
            if m.implies_not_null:
                raise TypeError(
                    f"column {name!r}: {type(m).__name__} cannot be nullable"
                )

    parts = [get_sql_type(name, base)]
    if not nullable and not any(m.implies_not_null for m in markers):
        parts.append("NOT NULL")
    parts.extend(m.column_sql() for m in markers)
    return " ".join(parts), is_pk


def get_query(cls) -> str:
    if not getattr(cls, "__entity__", False):
        raise TypeError(f"{cls.__name__} is not an Entity class")
    return cls.__query__


# --------------------------------------------------------------------------- #
# Construção da entidade
# --------------------------------------------------------------------------- #

def _build_entity(
    cls: type[T],
    table_name: str | None,
    rules: tuple[FKRule, ...],
) -> type[T]:
    cls = set_entity_base(cls)
    cls.__table_name__ = table_name or to_snake(cls.__name__)

    annotations = collect_annotations(cls)

    results = [get_column_sql(n, t, rules) for n, t in annotations.items()]
    columns = [sql for sql, _ in results]
    has_primary_key = any(is_pk for _, is_pk in results)

    # Constraints declaradas por métodos decorados (com __constraint__)
    constraints: list[str] = []
    for attr in vars(cls).values():
        fn = getattr(attr, "__func__", attr)  # desembrulha staticmethod/classmethod
        constraint = getattr(fn, "__constraint__", None)
        if constraint:
            constraints.append(constraint)

    # Sem PK explícita: usa (ou cria) a coluna "id"
    if not has_primary_key:
        if "id" not in annotations:
            columns.insert(0, "id SERIAL")
        constraints.insert(0, "PRIMARY KEY (id)")

    cls.__constraints__ = constraints
    body = ",\n    ".join(columns + constraints)
    cls.__query__ = f"CREATE TABLE IF NOT EXISTS {cls.__table_name__}(\n    {body}\n);"
    cls.get_query = classmethod(get_query)
    return cls


@overload
def Entity(cls: type[T], /) -> type[T]: ...
@overload
def Entity(
    *,
    table_name: str | None = None,
    fk_rules: Sequence[FKRule] | None = None,    # substitui TODAS as regras
    extra_fk_rules: Sequence[FKRule] = (),       # roda ANTES das default
    use_default_fk_rules: bool = True,
) -> Callable[[type[T]], type[T]]: ...


@dataclass_transform()
def Entity(
    cls=None,
    *,
    table_name=None,
    fk_rules=None,
    extra_fk_rules=(),
    use_default_fk_rules=True,
):
    """
    Decorator base para criar uma Entity.

    Pode ser usado como `@Entity` ou `@Entity(...)`.

    Exemplo:
        @Entity
        class Product:
            id: int
            name: str

    Resultado:
        CREATE TABLE IF NOT EXISTS product(
            id INT NOT NULL ...,
            name TEXT NOT NULL,
            PRIMARY KEY (id)
        );

    Parâmetros:
        table_name:           nome da tabela (padrão: snake_case do nome da classe)
        fk_rules:             lista que SUBSTITUI todas as regras (default inclusive)
        extra_fk_rules:       regras do usuário executadas ANTES das default
        use_default_fk_rules: False desliga as regras default
    """
    if fk_rules is not None:
        rules = tuple(fk_rules)
    else:
        rules = (
            *extra_fk_rules,
            *(DEFAULT_FK_RULES if use_default_fk_rules else ()),
        )

    def wrap(c: type[T]) -> type[T]:
        return _build_entity(c, table_name, rules)

    return wrap if cls is None else wrap(cls)