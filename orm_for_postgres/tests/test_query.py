import unittest
from unittest.mock import MagicMock, Mock, patch

from orm_for_postgres.src.decorators.functions.query import (
    Query,
    QueryInsert,
    QuerySelect,
)
from orm_for_postgres.src.decorators.functions.transactions import Transaction


class TestQuery(unittest.TestCase):
    def setUp(self):
        self.cursor = Mock()
        self.cursor.description = object()
        self.cursor.fetchall.return_value = [{"id": 1}]
        self.connection = Mock()
        self.context = Mock()
        self.context.cursor = self.cursor
        self.context.conn = self.connection

        self.context_manager = MagicMock()
        self.context_manager.__enter__.return_value = self.context
        self.context_manager.__exit__.return_value = False

        context_patcher = patch(
            "orm_for_postgres.src.decorators.functions.with_context.Context",
            return_value=self.context_manager,
        )
        context_patcher.start()
        self.addCleanup(context_patcher.stop)

    def test_select_joins_sql_parts_and_returns_rows(self):
        @QuerySelect(" SELECT id ", "FROM farm WHERE name = %s ")
        def find_farm(name):
            ...

        result = find_farm("green")

        self.cursor.execute.assert_called_once_with(
            "SELECT id FROM farm WHERE name = %s;", ("green",)
        )
        self.assertEqual(result, [{"id": 1}])
        self.connection.commit.assert_not_called()

    def test_query_binds_keyword_arguments_in_signature_order(self):
        @Query("SELECT * FROM farm WHERE id = %s AND name = %s LIMIT %s")
        def find_farm(id, name="default", limit=1):
            ...

        find_farm(limit=5, name="green", id=7)

        self.cursor.execute.assert_called_once_with(
            "SELECT * FROM farm WHERE id = %s AND name = %s LIMIT %s;",
            (7, "green", 5),
        )

    def test_query_applies_default_arguments(self):
        @QuerySelect("SELECT * FROM farm WHERE id = %s")
        def find_farm(id=4):
            ...

        find_farm()

        self.cursor.execute.assert_called_once_with(
            "SELECT * FROM farm WHERE id = %s;", (4,)
        )

    def test_insert_commits_and_returns_rows_when_available(self):
        @Query("INSERT INTO farm (name) VALUES (%s) RETURNING id")
        def add_farm(name):
            ...

        result = add_farm("green")

        self.cursor.execute.assert_called_once_with(
            "INSERT INTO farm (name) VALUES (%s) RETURNING id;", ("green",)
        )
        self.assertEqual(result, [{"id": 1}])
        self.connection.commit.assert_called_once_with()

    def test_insert_without_returning_rows_returns_none(self):
        self.cursor.description = None

        @QueryInsert("INSERT INTO farm (name) VALUES (%s)")
        def add_farm(name):
            ...

        self.assertIsNone(add_farm("green"))
        self.cursor.fetchall.assert_not_called()
        self.connection.commit.assert_called_once_with()

    def test_query_failure_rolls_back_and_propagates(self):
        self.cursor.execute.side_effect = RuntimeError("database error")

        @QueryInsert("DELETE FROM farm WHERE id = %s")
        def delete_farm(id):
            ...

        with self.assertRaisesRegex(RuntimeError, "database error"):
            delete_farm(8)

        self.connection.rollback.assert_called_once_with()

    def test_invalid_call_does_not_execute_query(self):
        @QuerySelect("SELECT * FROM farm WHERE id = %s")
        def find_farm(id):
            ...

        with self.assertRaises(TypeError):
            find_farm()

        self.cursor.execute.assert_not_called()

    def test_keyword_variadic_parameters_are_rejected(self):
        @QuerySelect("SELECT %s")
        def find_farm(**values):
            ...

        with self.assertRaisesRegex(TypeError, r"\*\*kwargs não é suportado"):
            find_farm(id=4)

        self.cursor.execute.assert_not_called()

    def test_empty_query_is_rejected_when_decorating(self):
        with self.assertRaisesRegex(ValueError, "query não pode ser vazia"):
            QuerySelect(" ", "")

    def test_query_rejects_unrecognized_statement(self):
        with self.assertRaisesRegex(ValueError, "Query não reconhecida"):
            Query("CREATE TABLE farm (id INT)")

    def test_transaction_runs_query_decorators_in_one_context(self):
        @QueryInsert("UPDATE farm SET name = %s WHERE id = %s")
        def update_farm(name, id):
            ...

        @QuerySelect("SELECT * FROM farm WHERE name = %s AND id = %s")
        def find_farm(name, id):
            ...

        run = Transaction(update_farm, find_farm)
        result = run("green", 4)

        self.assertEqual(result, [[{"id": 1}], [{"id": 1}]])
        self.cursor.execute.assert_any_call(
            "UPDATE farm SET name = %s WHERE id = %s;", ("green", 4)
        )
        self.cursor.execute.assert_any_call(
            "SELECT * FROM farm WHERE name = %s AND id = %s;", ("green", 4)
        )
        self.context_manager.__enter__.assert_called_once_with()
        self.context_manager.__exit__.assert_called_once_with(None, None, None)
        self.connection.commit.assert_not_called()

    def test_instance_query_method_does_not_bind_self_as_sql_parameter(self):
        class FarmQueries:
            @QuerySelect("SELECT * FROM farm WHERE id = %s")
            def find_farm(self, id):
                ...

        result = FarmQueries().find_farm(4)

        self.cursor.execute.assert_called_once_with(
            "SELECT * FROM farm WHERE id = %s;", (4,)
        )
        self.assertEqual(result, [{"id": 1}])

    def test_transaction_runs_bound_instance_query_methods(self):
        class FarmQueries:
            @QueryInsert("UPDATE farm SET name = %s WHERE id = %s")
            def update_farm(self, name, id):
                ...

            @QuerySelect("SELECT * FROM farm WHERE name = %s AND id = %s")
            def find_farm(self, name, id):
                ...

        queries = FarmQueries()
        run = Transaction(queries.update_farm, queries.find_farm)

        result = run("green", 4)

        self.assertEqual(result, [[{"id": 1}], [{"id": 1}]])
        self.cursor.execute.assert_any_call(
            "UPDATE farm SET name = %s WHERE id = %s;", ("green", 4)
        )
        self.cursor.execute.assert_any_call(
            "SELECT * FROM farm WHERE name = %s AND id = %s;", ("green", 4)
        )
        self.context_manager.__enter__.assert_called_once_with()

    def test_transaction_runs_unbound_instance_query_methods(self):
        class FarmQueries:
            @QuerySelect("SELECT * FROM farm WHERE id = %s")
            def find_farm(self, id):
                ...

        run = Transaction(FarmQueries.find_farm)

        result = run(FarmQueries(), 4)

        self.assertEqual(result, [[{"id": 1}]])
        self.cursor.execute.assert_called_once_with(
            "SELECT * FROM farm WHERE id = %s;", (4,)
        )

    def test_transaction_decorator_maps_arguments_to_instance_queries(self):
        class FarmQueries:
            @QuerySelect("SELECT * FROM farm WHERE id = %s")
            def find_farm(self, id):
                ...

            @QueryInsert("UPDATE farm SET name = %s WHERE id = %s")
            def update_farm(self, name, id):
                ...

            @Transaction(find_farm, update_farm)
            def update_and_find(self, id: int, name: str) -> None:
                raise AssertionError("transaction declaration body must not run")

        queries = FarmQueries()
        result = queries.update_and_find(id=4, name="green")

        self.assertEqual(result, [[{"id": 1}], [{"id": 1}]])
        self.cursor.execute.assert_any_call(
            "SELECT * FROM farm WHERE id = %s;", (4,)
        )
        self.cursor.execute.assert_any_call(
            "UPDATE farm SET name = %s WHERE id = %s;", ("green", 4)
        )
        self.context_manager.__enter__.assert_called_once_with()
        self.context_manager.__exit__.assert_called_once_with(None, None, None)

    def test_transaction_rejects_strings_instead_of_query_functions(self):
        with self.assertRaisesRegex(TypeError, "decorated with Query"):
            Transaction("find_farm")

    def test_transaction_rejects_non_query_functions(self):
        with self.assertRaisesRegex(TypeError, "accepts only functions decorated"):
            Transaction(lambda: None)

    def test_transaction_requires_at_least_one_query(self):
        with self.assertRaisesRegex(ValueError, "at least one query"):
            Transaction()


if __name__ == "__main__":
    unittest.main()
