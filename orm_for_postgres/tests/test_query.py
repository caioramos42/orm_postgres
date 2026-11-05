import unittest
from unittest.mock import MagicMock, Mock, patch

from orm_for_postgres.src.decorators.functions.query import (
    Query,
    QueryInsert,
    QuerySelect,
)
from orm_for_postgres.src.decorators.classes.transaction import (
    Rollback,
    SavePoint,
    Transaction as ClassTransaction,
)
from orm_for_postgres.src.decorators.functions.transactions import (
    Transaction as FunctionTransaction,
)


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

        run = FunctionTransaction(update_farm, find_farm)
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
        run = FunctionTransaction(queries.update_farm, queries.find_farm)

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

        run = FunctionTransaction(FarmQueries.find_farm)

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

            @FunctionTransaction(find_farm, update_farm)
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
            FunctionTransaction("find_farm")

    def test_transaction_rejects_non_query_functions(self):
        with self.assertRaisesRegex(TypeError, "accepts only functions decorated"):
            FunctionTransaction(lambda: None)

    def test_transaction_class_executes_actions_in_declaration_order(self):
        class FarmTransaction:
            @staticmethod
            @QueryInsert("INSERT INTO farm (id) VALUES (%s)")
            @SavePoint
            def create_farm(id):
                ...

            @staticmethod
            @QueryInsert("UPDATE farm SET name = %s WHERE id = %s")
            def rename_farm(id, name):
                ...

            @staticmethod
            @QuerySelect("SELECT * FROM farm WHERE id = %s")
            def find_farm(id):
                ...

        class FarmService:
            @ClassTransaction(FarmTransaction)
            def create_and_find(self, id, name):
                raise AssertionError("transaction declaration body must not run")

        results = FarmService().create_and_find(id=5, name="green")

        self.assertEqual(len(results), 3)
        self.assertEqual(
            [call.args[0] for call in self.cursor.execute.call_args_list],
            [
                "INSERT INTO farm (id) VALUES (%s);",
                "SAVEPOINT orm_sp_0_create_farm",
                "UPDATE farm SET name = %s WHERE id = %s;",
                "SELECT * FROM farm WHERE id = %s;",
            ],
        )
        self.context_manager.__enter__.assert_called_once_with()
        self.context_manager.__exit__.assert_called_once_with(None, None, None)

    def test_transaction_class_supports_instance_query_methods(self):
        class FarmTransaction:
            @QueryInsert("INSERT INTO farm (id) VALUES (%s)")
            def create_farm(self, id):
                ...

            @QuerySelect("SELECT * FROM farm WHERE id = %s")
            def find_farm(self, id):
                ...

        class FarmService:
            @ClassTransaction(FarmTransaction)
            def create_and_find(self, id):
                ...

        FarmService().create_and_find(id=5)

        self.assertEqual(
            [call.args for call in self.cursor.execute.call_args_list],
            [
                ("INSERT INTO farm (id) VALUES (%s);", (5,)),
                ("SELECT * FROM farm WHERE id = %s;", (5,)),
            ],
        )

    def test_transaction_class_rolls_back_to_marked_savepoint_and_stops(self):
        class FarmTransaction:
            @staticmethod
            @SavePoint
            @QueryInsert("INSERT INTO farm (id) VALUES (%s)")
            def create_farm(id):
                ...

            @staticmethod
            @Rollback(create_farm)
            @QueryInsert("UPDATE farm SET name = %s WHERE id = %s")
            def rename_farm(id, name):
                ...

            @staticmethod
            @QuerySelect("SELECT * FROM farm WHERE id = %s")
            def find_farm(id):
                ...

        class FarmService:
            @ClassTransaction(FarmTransaction)
            def create_and_find(self, id, name):
                ...

        def execute(sql, params=None):
            if sql.startswith("UPDATE"):
                raise RuntimeError("update failed")
            return None

        self.cursor.execute.side_effect = execute

        with self.assertRaisesRegex(RuntimeError, "update failed"):
            FarmService().create_and_find(id=5, name="green")

        self.assertEqual(
            [call.args[0] for call in self.cursor.execute.call_args_list],
            [
                "INSERT INTO farm (id) VALUES (%s);",
                "SAVEPOINT orm_sp_0_create_farm",
                "UPDATE farm SET name = %s WHERE id = %s;",
                "ROLLBACK TO SAVEPOINT orm_sp_0_create_farm",
            ],
        )

    def test_transaction_class_requires_rollback_target_to_precede_action(self):
        @SavePoint
        @QueryInsert("INSERT INTO farm (id) VALUES (%s)")
        def later_step(id):
            ...

        with self.assertRaisesRegex(ValueError, "earlier query method"):
            class InvalidTransaction:
                @staticmethod
                @Rollback(later_step)
                @QueryInsert("INSERT INTO farm (id) VALUES (%s)")
                def first(id):
                    ...

                @staticmethod
                @QueryInsert("INSERT INTO farm (id) VALUES (%s)")
                def later(id):
                    ...

            ClassTransaction(InvalidTransaction)

    def test_transaction_requires_at_least_one_query(self):
        with self.assertRaisesRegex(ValueError, "at least one query"):
            FunctionTransaction()


if __name__ == "__main__":
    unittest.main()
