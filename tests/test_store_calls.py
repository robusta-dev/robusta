import re
from pathlib import Path

SOURCE_ROOT = Path(__file__).parent.parent / "src" / "robusta"
TABLE_CALL = re.compile(r"\.(?:table|from_|from_table)\(\s*([A-Z_]+|[\"'][^\"']+[\"'])")
ALLOWED_TABLE_CALLS = [("core/sinks/robusta/dal/supabase_dal.py", "ACCOUNT_RESOURCE_TABLE")]


def find_table_calls():
    return [
        (source_file.relative_to(SOURCE_ROOT).as_posix(), table)
        for source_file in sorted(SOURCE_ROOT.rglob("*.py"))
        for table in TABLE_CALL.findall(source_file.read_text())
    ]


def test_store_is_called_through_functions_only():
    assert find_table_calls() == ALLOWED_TABLE_CALLS
