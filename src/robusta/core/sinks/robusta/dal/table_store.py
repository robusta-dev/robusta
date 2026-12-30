import logging
from typing import Any, Callable, Dict, List, Optional, Set
from uuid import uuid4

from postgrest.types import ReturnMethod
from supabase import Client

STORED_KEYS_PAGE_SIZE = 1000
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

    def __upsert(self, table: str, rows: List[Dict[str, Any]]) -> None:
        if rows:
            self.client.table(table).upsert(rows, returning=ReturnMethod.minimal).execute()

    def __prune(self, table: str, cluster: str, keys: List[str]) -> None:
        key_column = INVENTORY_COLUMNS[table][1]
        for stored_key in self.__stored_keys(table, cluster, key_column) - set(keys):
            self.__delete(table, cluster, stored_key)

    def __stored_keys(self, table: str, cluster: str, key_column: str) -> Set[str]:
        stored_keys: Set[str] = set()
        page_start = 0
        while True:
            query = self.__cluster_rows(self.client.table(table).select(key_column), table, cluster)
            page = query.order(key_column).range(page_start, page_start + STORED_KEYS_PAGE_SIZE - 1).execute().data
            stored_keys.update(row[key_column] for row in page)
            if len(page) < STORED_KEYS_PAGE_SIZE:
                return stored_keys
            page_start += STORED_KEYS_PAGE_SIZE

    def __delete(self, table: str, cluster: str, key: str) -> None:
        delete = self.client.table(table).delete(returning=ReturnMethod.minimal)
        self.__cluster_rows(delete, table, cluster).eq(INVENTORY_COLUMNS[table][1], key).execute()

    def agent_upsert_services_v1(self, _cluster: str, _rows: List[Dict[str, Any]]) -> None:
        self.__upsert("Services", _rows)

    def agent_prune_services_v1(self, _cluster: str, _keys: List[str]) -> None:
        self.__prune("Services", _cluster, _keys)

    def agent_delete_service_v1(self, _cluster: str, _service_key: str) -> None:
        self.__delete("Services", _cluster, _service_key)

    def agent_upsert_nodes_v1(self, _cluster: str, _rows: List[Dict[str, Any]]) -> None:
        self.__upsert("Nodes", _rows)

    def agent_prune_nodes_v1(self, _cluster: str, _keys: List[str]) -> None:
        self.__prune("Nodes", _cluster, _keys)

    def agent_delete_node_v1(self, _cluster: str, _name: str) -> None:
        self.__delete("Nodes", _cluster, _name)

    def agent_upsert_jobs_v1(self, _cluster: str, _rows: List[Dict[str, Any]]) -> None:
        self.__upsert("Jobs", _rows)

    def agent_prune_jobs_v1(self, _cluster: str, _keys: List[str]) -> None:
        self.__prune("Jobs", _cluster, _keys)

    def agent_delete_job_v1(self, _cluster: str, _service_key: str) -> None:
        self.__delete("Jobs", _cluster, _service_key)

    def agent_upsert_namespaces_v1(self, _cluster: str, _rows: List[Dict[str, Any]]) -> None:
        self.__upsert("Namespaces", _rows)

    def agent_prune_namespaces_v1(self, _cluster: str, _keys: List[str]) -> None:
        self.__prune("Namespaces", _cluster, _keys)

    def agent_delete_namespace_v1(self, _cluster: str, _name: str) -> None:
        self.__delete("Namespaces", _cluster, _name)

    def agent_upsert_openshift_groups_v1(self, _cluster: str, _rows: List[Dict[str, Any]]) -> None:
        self.__upsert("OpenshiftGroups", _rows)

    def agent_persist_finding_v1(self, _cluster: str, _issue: Dict[str, Any], _evidence: List[Dict[str, Any]]) -> None:
        for evidence in _evidence:
            try:
                self.client.table("Evidence").insert(evidence, returning=ReturnMethod.minimal).execute()
            except Exception:
                logging.exception(f"Failed to persist evidence of finding {_issue['id']}")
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

    def agent_create_session_token_v1(self) -> str:
        token = str(uuid4())
        self.client.table("AuthTokens").insert(
            {"account_id": self.account_id, "user_id": self.user_id, "token": token, "type": "RUNNER"},
            returning=ReturnMethod.minimal,
        ).execute()
        return token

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
