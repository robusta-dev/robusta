import re
from pathlib import Path
from types import SimpleNamespace

from robusta.core.sinks.robusta.dal.table_store import TableStore

SOURCE_ROOT = Path(__file__).parent.parent / "src" / "robusta"
DAL_FILE = "core/sinks/robusta/dal/supabase_dal.py"
TABLE_FALLBACK_FILE = "core/sinks/robusta/dal/table_store.py"
TABLE_CALL = re.compile(r"client\.(?:table|from_|from_table)\(\s*([A-Za-z_]+|[\"'][^\"']+[\"'])")
STORE_FUNCTION = re.compile(r"agent_\w+_v1")


def find_table_calls():
    return [
        (source_file.relative_to(SOURCE_ROOT).as_posix(), table)
        for source_file in sorted(SOURCE_ROOT.rglob("*.py"))
        if source_file.relative_to(SOURCE_ROOT).as_posix() != TABLE_FALLBACK_FILE
        for table in TABLE_CALL.findall(source_file.read_text())
    ]


def test_store_is_called_through_functions_only():
    assert find_table_calls() == []


def test_every_store_function_has_a_table_fallback():
    store_functions = set(STORE_FUNCTION.findall((SOURCE_ROOT / DAL_FILE).read_text()))
    table_fallbacks = set(re.findall(r"def (agent_\w+_v1)", (SOURCE_ROOT / TABLE_FALLBACK_FILE).read_text()))
    assert store_functions and store_functions <= table_fallbacks


def test_table_fallback_follows_the_client_in_use():
    dal = SimpleNamespace(client="first")
    table_store = TableStore(lambda: dal.client, "account", "user")
    dal.client = "second"
    assert table_store.client == "second"
