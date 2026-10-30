import json
import unittest

from orm_for_postgres.src.types.checkers import get_sql_type
from orm_for_postgres.src.types.sql_types import *

class TestTypeSqlConversors(unittest.TestCase):
    def test_text_type(self):
        sql_type = get_sql_type('var_name', str)
        self.assertEqual(sql_type, 'var_name TEXT')

    def test_int_type(self):
        sql_type = get_sql_type('var_name', int)
        self.assertEqual(sql_type, 'var_name INT')    

    def test_json_type(self):
        sql_type = get_sql_type('var_name', dict)
        self.assertEqual(sql_type, 'var_name JSON')

    def test_numeric_type(self):
        sql_type = get_sql_type('var_name', Numeric(1,2))
        self.assertEqual(sql_type, 'var_name NUMERIC(1,2)')

    def test_bigint_type(self):
        sql_type = get_sql_type('var_name', BigInt)
        self.assertEqual(sql_type, 'var_name BIGINT')
        
if __name__ == '__main__':
    unittest.main()