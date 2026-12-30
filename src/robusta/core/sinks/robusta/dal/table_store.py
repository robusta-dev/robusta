from typing import Any, Callable, Dict, List, Optional

from postgrest.types import ReturnMethod
from supabase import Client

INVENTORY_COLUMNS = {
    "Services": ("cluster", "service_key"),
    "OpenshiftGroups": ("cluster", "service_key"),
    "Jobs": ("cluster_id", "service_key"),
    "Nodes": ("cluster_id", "name"),
    "Namespaces": ("cluster_id", "name"),
}


class TableStore:
    """Table calls for platforms without the store functions."""

    def __init__(self, get_client: Callable[[], Client], account_id: str, user_id: str):
        self.get_client = get_client
        self.account_id = account_id
        self.user_id = user_id

    @property
    def client(self) -> Client:
        return self.get_client()

    def __cluster_rows(self, query, table: str, _cluster: str):
        return query.eq("account_id", self.account_id).eq(INVENTORY_COLUMNS[table][0], _cluster)

    def __scan_meta(self, _scan_id: str, values: Dict[str, Any]) -> None:
        self.client.table("ScansMeta").update(values).eq("scan_id", _scan_id).execute()

    def agent_upsert_inventory_v1(self, _cluster: str, _table: str, _rows: List[Dict[str, Any]]) -> None:
        if _rows:
            self.client.table(_table).upsert(_rows, returning=ReturnMethod.minimal).execute()

    def agent_prune_inventory_v1(self, _cluster: str, _table: str, _keys: List[str]) -> None:
        key_column = INVENTORY_COLUMNS[_table][1]
        stored_rows = self.__cluster_rows(self.client.table(_table).select(key_column), _table, _cluster).execute().data
        for stored_key in {row[key_column] for row in stored_rows} - set(_keys):
            self.agent_delete_inventory_v1(_cluster, _table, stored_key)

    def agent_delete_inventory_v1(self, _cluster: str, _table: str, _key: str) -> None:
        delete = self.client.table(_table).delete(returning=ReturnMethod.minimal)
        self.__cluster_rows(delete, _table, _cluster).eq(INVENTORY_COLUMNS[_table][1], _key).execute()

    def agent_persist_finding_v1(self, _cluster: str, _issue: Dict[str, Any], _evidence: List[Dict[str, Any]]) -> None:
        for evidence in _evidence:
            self.client.table("Evidence").insert(evidence, returning=ReturnMethod.minimal).execute()
        self.client.table("Issues").insert(_issue, returning=ReturnMethod.minimal).execute()

    def agent_insert_resource_events_v1(self, _cluster: str, _rows: List[Dict[str, Any]]) -> None:
        self.client.table("ResourceEvents").upsert(
            _rows, ignore_duplicates=True, returning=ReturnMethod.minimal
        ).execute()

    def agent_insert_scan_meta_v1(self, _cluster: str, _scan_id: str, _scan_start: str, _type: str) -> None:
        self.client.rpc(
            "insert_scan_meta_v2",
            {
                "_account_id": self.account_id,
                "_cluster": _cluster,
                "_scan_id": _scan_id,
                "_scan_start": _scan_start,
                "_type": _type,
            },
        ).execute()

    def agent_set_scan_state_v1(self, _cluster: str, _scan_id: str, _state: str, _metadata: dict) -> None:
        self.__scan_meta(_scan_id, {"state": _state, "metadata": _metadata})

    def agent_persist_scan_v1(
        self, _cluster: str, _scan_id: str, _results: List[Dict[str, Any]], _scan_end: str, _grade: Any, _metadata: dict
    ) -> None:
        self.client.table("ScansResults").insert(_results, returning=ReturnMethod.minimal).execute()
        self.__scan_meta(
            _scan_id, {"state": "success", "scan_end": _scan_end, "grade": _grade, "metadata": _metadata}
        )

    def agent_publish_cluster_status_v1(self, _cluster: str, _status: Dict[str, Any]) -> None:
        self.client.table("ClustersStatus").upsert(_status, returning=ReturnMethod.minimal).execute()

    def agent_set_cluster_active_v1(self, _cluster: str, _active: bool) -> None:
        self.client.table("ClustersStatus").update({"active": _active, "updated_at": "now()"}).eq(
            "cluster_id", _cluster
        ).eq("account_id", self.account_id).execute()

    def agent_update_cluster_node_count_v1(
        self,
        _cluster: str,
        _node_count: int,
        _cpu_utilization: Optional[float],
        _memory_utilization: Optional[float],
        _pod_count: int,
    ) -> None:
        self.client.rpc(
            "update_cluster_node_count_v2",
            {
                "_account_id": self.account_id,
                "_cluster_id": _cluster,
                "_node_count": _node_count,
                "_cpu_utilization": _cpu_utilization,
                "_memory_utilization": _memory_utilization,
                "_pod_count": _pod_count,
            },
        ).execute()

    def agent_set_account_resource_status_v1(self, _cluster: str, _status: Dict[str, Any]) -> None:
        self.client.table("AccountResourceStatus").upsert(_status).execute()

    def agent_create_session_token_v1(self, _token: str) -> None:
        self.client.table("AuthTokens").insert(
            {"account_id": self.account_id, "user_id": self.user_id, "token": _token, "type": "RUNNER"},
            returning=ReturnMethod.minimal,
        ).execute()

    def agent_cluster_has_findings_v1(self, _cluster: str) -> bool:
        issues = self.client.table("Issues").select("id").eq("account_id", self.account_id).eq("cluster", _cluster)
        return len(issues.limit(1).execute().data) > 0

    def agent_account_resources_v1(
        self, _cluster: str, _resource_kind: Optional[str], _latest_revision: Optional[str]
    ) -> List[Dict[str, Any]]:
        query = (
            self.client.table("AccountResource")
            .select("entity_id", "resource_kind", "clusters_target_set", "resource_state", "deleted", "enabled", "updated_at")
            .eq("account_id", self.account_id)
        )
        if _resource_kind:
            query = query.eq("resource_kind", _resource_kind)
        if _latest_revision:
            query = query.gt("updated_at", _latest_revision)
        else:
            query = query.eq("deleted", False).eq("enabled", True)
            request = query.request if hasattr(query, "request") else query
            request.params = request.params.set("or", f'(clusters_target_set.cs.["*"], clusters_target_set.cs.["{_cluster}"])')
        return query.order(column="updated_at", desc=False).execute().data
