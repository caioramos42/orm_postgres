# ORM para PostgreSQL

Projeto experimental para declarar tabelas Python com anotações de tipo, gerar
DDL para PostgreSQL e executar consultas parametrizadas com `psycopg2`.

> **Estado do projeto:** ainda não é um ORM completo nem está pronto para
> produção. As entidades geram SQL, mas não são objetos persistentes; consultas
> são escritas manualmente. Consulte [Limitações atuais](#limitações-atuais)
> antes de usar em uma aplicação.

## Conteúdo

- [Requisitos e configuração](#requisitos-e-configuração)
- [Declarando entidades](#declarando-entidades)
- [Constraints](#constraints)
- [Chaves estrangeiras](#chaves-estrangeiras)
- [Consultas](#consultas)
- [Gerando arquivos SQL](#gerando-arquivos-sql)
- [Testes](#testes)
- [Limitações atuais](#limitações-atuais)

## Requisitos e configuração

O projeto usa Python, `psycopg2` e `python-dotenv`. Em um ambiente virtual,
instale as dependências:

```bash
python -m pip install psycopg2-binary python-dotenv
```

Crie um arquivo `.env` na raiz do projeto com os dados de conexão:

```dotenv
HOST=localhost
PORT=5432
DB_NAME=minha_base
USER=meu_usuario
PASSWORD=minha_senha
```

`PORT` é opcional e assume `5432`. O módulo de contexto carrega as variáveis
com `python-dotenv`; uma conexão é aberta quando uma função decorada com
`Query` é chamada.

## Declarando entidades

Use `@Entity` em uma classe anotada. Os nomes das colunas vêm das anotações e o
nome da tabela é o nome da classe convertido para `snake_case`.

```python
from typing import Optional

from orm_for_postgres.src.constraints.constraints import (
    Identity,
    PrimaryKey,
    Unique,
)
from orm_for_postgres.src.decorators.classes.entity import Entity


@Entity
class Usuario:
    id: PrimaryKey[Identity[int]]
    nome: str
    email: Unique[str]
    apelido: Optional[str]
```

Essa declaração gera SQL semelhante a:

```sql
CREATE TABLE IF NOT EXISTS usuario(
    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    apelido TEXT
);
```

As colunas são `NOT NULL` por padrão. `Optional[T]`, `T | None` ou o marcador
`Nullable[T]` tornam a coluna anulável. `PrimaryKey[T]` adiciona uma identidade
automaticamente quando ela não é declarada; `PrimaryKey[Identity[T]]` deixa
isso explícito. Se nenhuma chave primária for declarada, a geração atual
adiciona uma coluna `id SERIAL` e uma chave primária para `id`.

É possível escolher outro nome de tabela:

```python
@Entity(table_name="usuarios")
class Usuario:
    id: PrimaryKey[int]
    nome: str
```

Para inspecionar o DDL gerado sem acessar o banco:

```python
print(Usuario.get_query())
# ou
print(Usuario.__query__)
```

## Constraints

`Unique[T]` e outros marcadores podem ser usados nas anotações de coluna.
Constraints de tabela e expressões `CHECK` são declaradas com `@Constraint`:

```python
from orm_for_postgres.src.constraints.constraints import PrimaryKey, Unique
from orm_for_postgres.src.decorators.functions.constraint import Constraint


@Entity
class Produto:
    id: PrimaryKey[int]
    nome: str
    preco: float

    @staticmethod
    @Constraint(lambda c: c.preco >= 0)
    def preco_nao_negativo(): ...

    @staticmethod
    @Constraint(lambda c: Unique(c.nome, c.preco))
    def nome_preco_unicos(): ...
```

Para combinar expressões, use `&` (AND) ou `|` (OR):

```python
@Constraint(lambda c: (c.id > 0) & (c.id != 0))
def id_positivo(): ...
```

Os nomes das colunas acessados em `c` são inseridos no SQL gerado. Use essa API
para expressões constantes definidas no código, não para incorporar entrada de
usuário.

## Chaves estrangeiras

Uma coluna anotada com outra entidade é tratada como chave estrangeira. Por
padrão, o nome da coluna precisa conter o nome da entidade referenciada; a
parte final indica a coluna de destino. Por exemplo,
`usuario_id: Usuario` aponta para `usuario.id` e
`usuario_email: Usuario` aponta para `usuario.email`.

```python
@Entity
class Usuario:
    id: PrimaryKey[int]
    email: Unique[str]


@Entity
class Pedido:
    id: PrimaryKey[int]
    usuario_id: Optional[Usuario]
```

A regra padrão também reconhece o sufixo `_fk`, como em
`usuario_email_fk: Optional[Usuario]`. Colunas de FK são não anuláveis, salvo
quando anotadas como opcionais.

O decorador permite personalizar a resolução com `extra_fk_rules` (regras do
usuário antes da regra padrão), `fk_rules` (substitui todas as regras) e
`use_default_fk_rules=False` (desativa a regra padrão). Uma regra recebe um
`FKContext` e deve retornar `FKResolution(reference_column="...")` ou `None`.

## Consultas

`@Query` escolhe entre leitura e escrita com base na primeira palavra do SQL.
`@QuerySelect` e `@QueryInsert` permitem escolher explicitamente. Os valores
devem usar placeholders `%s` do `psycopg2` e são passados como parâmetros,
separados do texto SQL:

```python
from typing import Any

from orm_for_postgres.src.decorators.functions.query import Query, QuerySelect


class UsuarioQueries:
    @staticmethod
    @QuerySelect("SELECT id, nome FROM usuario WHERE id = %s")
    def buscar_por_id(id: int) -> list[dict[str, Any]]: ...

    @staticmethod
    @Query("INSERT INTO usuario (nome, email) VALUES (%s, %s)")
    def inserir(nome: str, email: str) -> None: ...


usuarios = UsuarioQueries.buscar_por_id(id=1)
UsuarioQueries.inserir("Ana", "ana@example.com")
```

As funções decoradas servem como declaração da assinatura e dos parâmetros;
seus corpos não são executados. Os argumentos podem ser passados por posição
ou por nome, e valores default da assinatura são aplicados quando omitidos.

Consultas que retornam linhas devolvem uma lista de dicionários. Uma escrita
sem `RETURNING` devolve `None`; com `RETURNING`, devolve as linhas retornadas.
`QueryInsert` faz commit explicitamente. As chamadas abrem e fecham uma
conexão individual por meio de `Context`; não há sessão compartilhada entre
chamadas.

A classificação automática entende `SELECT`, `VALUES`, `SHOW` e `EXPLAIN`
como leitura, e `INSERT`, `UPDATE`, `DELETE` e `WITH` como escrita. Como
`WITH` pode representar operações diferentes, escolha `QuerySelect` ou
`QueryInsert` explicitamente nesses casos.

## Gerando arquivos SQL

`make_migration` grava o DDL gerado em um arquivo `.sql`:

```python
from orm_for_postgres.src.migrations.make_migration import make_migration

make_migration(Usuario)
```

Por padrão, o arquivo recebe o nome `<entidade>_migration.sql` dentro de
`migrations/`. Também é possível informar `migration_path` e `migration_name`.
Esse comando **gera um arquivo; não aplica o SQL ao banco**. O arquivo com o
mesmo nome é sobrescrito se já existir, então revise e preserve migrações antes
de executar novamente.

## Testes

Execute os testes automatizados pela raiz do repositório:

```bash
python run_tests.py
```

Para executar somente os testes de consultas:

```bash
python -m unittest orm_for_postgres.tests.test_query -v
```

Os testes de consultas usam mocks para não precisar de um PostgreSQL ativo.

## Limitações atuais

- Não há criação/carregamento de objetos persistentes, relações navegáveis,
  sessão, identidade de objetos ou operações CRUD automáticas.
- As consultas são SQL escrito manualmente. As anotações de tipo não validam
  automaticamente se os argumentos correspondem à quantidade de placeholders.
- As operações decoradas abrem uma conexão por chamada; várias chamadas não
  compartilham uma transação. Os módulos de transação existentes ainda não
  fornecem uma API funcional completa.
- A classificação de `Query` é baseada na primeira palavra do comando, não em
  um parser SQL.
- O suporte a tipos e constraints é limitado e precisa de validação para cada
  uso; por exemplo, `datetime` é atualmente gerado como `DATE`.
- Valores default atribuídos como atributos Python da entidade não são
  convertidos automaticamente em `DEFAULT` no DDL.
- A geração de migração não mantém histórico/versionamento nem aplica
  migrações.
- O exemplo em `main.py` executa código ao ser importado. Evite importá-lo em
  aplicações enquanto ele não for isolado de forma segura.
- A suíte completa pode conter falhas ou erros preexistentes; confirme o
  resultado atual antes de depender dela como verificação de release.
