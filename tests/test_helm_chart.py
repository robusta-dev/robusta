import base64
import os
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

import pytest
import yaml


CHART_PATH = Path(__file__).parent.parent / "helm" / "robusta"

pytestmark = pytest.mark.skipif(shutil.which("helm") is None, reason="helm binary not available")


READ_ONLY_VERBS = {"get", "list", "watch"}


RBAC_FLAGS = [
    "enablePodDelete",
    "enableJobDelete",
    "enableNodeEdit",
    "enablePodEvict",
    "enableRobustaConfigMapCreate",
    "enableRobustaConfigMapEdit",
]


KRR_CRONJOB_DISABLED = ["--set", "runner.krrCronJob.enabled=false"]


def render_chart(extra_args: Optional[List[str]] = None) -> List[dict]:
    cmd = [
        "helm",
        "template",
        str(CHART_PATH),
        "--set",
        "clusterName=test",
        "--set",
        "sinksConfig[0].robusta_sink.name=robusta_ui_sink",
        "-s",
        "templates/runner-service-account.yaml",
        "-s",
        "templates/runner.yaml",
    ] + (extra_args or [])
    output = subprocess.check_output(cmd, text=True)
    return [doc for doc in yaml.safe_load_all(output) if doc]


def enable(*flags: str) -> List[str]:
    return [arg for flag in flags for arg in ("--set", f"runner.rbac.{flag}=true")]


def runner_config(extra_args: Optional[List[str]] = None) -> dict:
    cmd = [
        "helm",
        "template",
        str(CHART_PATH),
        "--set",
        "clusterName=test",
        "--set",
        "sinksConfig[0].robusta_sink.name=robusta_ui_sink",
        "--set",
        "enablePlatformPlaybooks=true",
        "-s",
        "templates/playbooks-config.yaml",
    ] + (extra_args or [])
    docs = [doc for doc in yaml.safe_load_all(subprocess.check_output(cmd, text=True)) if doc]
    return yaml.safe_load(base64.b64decode(docs[0]["data"]["active_playbooks.yaml"]).decode())


def playbook_names(extra_args: Optional[List[str]] = None) -> set:
    return {p.get("name") for p in runner_config(extra_args)["active_playbooks"]}


def write_rules(docs: List[dict]) -> set:
    granted = set()
    for doc in docs:
        if doc["kind"] not in ("Role", "ClusterRole"):
            continue
        for rule in doc["rules"]:
            for verb in set(rule["verbs"]) - READ_ONLY_VERBS:
                granted.update((doc["kind"], resource, verb) for resource in rule["resources"])
    return granted


def get_doc(docs: List[dict], kind: str, name_contains: str = "") -> Optional[dict]:
    for doc in docs:
        if doc["kind"] == kind and name_contains in doc["metadata"]["name"]:
            return doc
    return None


def test_runner_clusterrole_verbs():
    docs = render_chart()
    cluster_role = get_doc(docs, "ClusterRole", "runner-cluster-role")
    assert cluster_role is not None

    violations = [rule for rule in cluster_role["rules"] if not set(rule["verbs"]) <= READ_ONLY_VERBS]
    assert not violations, f"ClusterRole grants write verbs: {violations}"


def test_runner_clusterrole_no_cluster_wide_pod_exec():
    docs = render_chart()
    cluster_role = get_doc(docs, "ClusterRole", "runner-cluster-role")
    for rule in cluster_role.get("rules", []):
        assert "pods/exec" not in rule.get("resources", []), f"pods/exec must not be cluster-wide: {rule}"


def test_default_render_has_no_write_rules():
    docs = render_chart()
    assert get_doc(docs, "Role", "runner-local-role") is None
    assert write_rules(docs) == set()

    config = runner_config()
    names = {p.get("name") for p in config["active_playbooks"]}
    assert not names & {"WeeklyKRRScan", "RobustaMaintenance"}
    assert not set(config["light_actions"]) & {"delete_pod", "delete_job", "drain", "krr_scan", "pod_ps", "rollout_restart"}

    env = get_doc(docs, "Deployment", "runner")["spec"]["template"]["spec"]["containers"][0]["env"]
    assert {"name": "ENABLE_POD_DELETE", "value": "false"} in env


def test_all_flags_grant_only_listed_write_rules():
    optional_rules = [
        "--set", "enabledManagedConfiguration=true",
        "--set", "openshift.enabled=true",
        "--set", "argoRollouts=true",
        "--set", "runner.customCRD={StrimziPodSet,CNPGCluster,ExecutionContext}",
        "--api-versions", "snapshot.storage.k8s.io/v1/VolumeSnapshot",
    ]
    docs = render_chart(enable(*RBAC_FLAGS) + KRR_CRONJOB_DISABLED + optional_rules)
    assert write_rules(docs) == {
        ("ClusterRole", "nodes", "patch"),
        ("ClusterRole", "pods/eviction", "create"),
        ("ClusterRole", "pods", "delete"),
        ("ClusterRole", "jobs", "delete"),
        ("Role", "configmaps", "create"),
        ("Role", "configmaps", "update"),
        ("ClusterRole", "securitycontextconstraints", "use"),
        ("ClusterRole", "prometheusrules", "create"),
        ("ClusterRole", "prometheusrules", "delete"),
        ("ClusterRole", "prometheusrules", "patch"),
        ("ClusterRole", "prometheusrules", "update"),
    }
    configmap_update = [rule for rule in get_doc(docs, "Role", "runner-local-role")["rules"] if "update" in rule["verbs"]]
    assert configmap_update[0]["resourceNames"] == ["scheduled-jobs"]

    light_actions = runner_config(enable(*RBAC_FLAGS))["light_actions"]
    assert {"delete_pod", "delete_job", "drain", "cordon"} <= set(light_actions)
    assert not {"rollout_restart", "krr_scan", "popeye_scan", "pod_ps"} & set(light_actions)
    assert "drain" not in runner_config(enable("enableNodeEdit"))["light_actions"]


def test_no_create_setting_overrides_configmap_flags():
    no_create = enable(*RBAC_FLAGS) + ["--set", "runner.rbac.disableCreateFromServiceAccount=true"]
    docs = render_full_chart(no_create)
    assert get_doc(docs, "Role", "runner-local-role") is None
    assert get_doc(docs, "CronJob", "robusta-krr") is None
    assert not {"WeeklyKRRScan", "RobustaMaintenance"} & playbook_names(no_create)
    env = get_doc(docs, "Deployment", "robusta-runner")["spec"]["template"]["spec"]["containers"][0]["env"]
    assert {"name": "DISABLE_CREATE_FROM_SERVICE_ACCOUNT", "value": "true"} in env


def test_default_read_rules():
    docs = render_chart()
    rules = get_doc(docs, "ClusterRole", "runner-cluster-role")["rules"]
    resources = [(group, resource) for rule in rules for group in rule["apiGroups"] for resource in rule["resources"]]
    assert len(resources) == len(set(resources))
    assert not {"configmaps", "serviceaccounts", "podsecuritypolicies"} & {resource for _, resource in resources}
    optional_groups = ("argoproj.io", "fluxcd.io", "strimzi.io", "keda.sh", "crossplane.io", "istio.io", "velero.io")
    assert not [group for group, _ in resources if group == "extensions" or group.endswith(optional_groups)]


def test_optional_crd_read_rules():
    docs = render_chart(["--set", "runner.crdPermissions.flux=true", "--set", "runner.crdPermissions.externalSecrets=true"])
    groups = {group for rule in get_doc(docs, "ClusterRole", "runner-cluster-role")["rules"] for group in rule["apiGroups"]}
    assert "helm.toolkit.fluxcd.io" in groups
    assert "external-secrets.io" not in groups


def test_scheduled_jobs_configmap_read_rule():
    rules = get_doc(render_chart(enable("enableRobustaConfigMapEdit")), "Role", "runner-local-role")["rules"]
    assert rules == [{"apiGroups": [""], "resources": ["configmaps"], "resourceNames": ["scheduled-jobs"], "verbs": ["get", "update"]}]


def test_job_creating_playbooks_always_disabled():
    names = playbook_names(enable(*RBAC_FLAGS) + KRR_CRONJOB_DISABLED)
    assert not {"WeeklyKRRScan", "RobustaMaintenance"} & names


def test_namespace_scoped_rbac_renders_role_and_rolebinding():
    docs = render_chart(["--set", "runner.rbac.namespaceScoped=true"])

    assert get_doc(docs, "ClusterRole", "runner-cluster-role") is None
    assert get_doc(docs, "ClusterRoleBinding", "runner-cluster-role-binding") is None

    role = get_doc(docs, "Role", "runner-role")
    assert role is not None
    assert role["metadata"]["namespace"] == "default"
    # same rule set as the ClusterRole - spot-check a core rule survived the kind switch
    core_read = [
        r for r in role["rules"] if "pods" in r.get("resources", []) and "list" in r.get("verbs", [])
    ]
    assert core_read

    binding = get_doc(docs, "RoleBinding", "runner-role-binding")
    assert binding is not None
    assert binding["roleRef"]["kind"] == "Role"
    assert "runner-role" in binding["roleRef"]["name"]
    assert binding["subjects"][0]["kind"] == "ServiceAccount"


def test_namespace_scoped_rbac_sets_env_defaults():
    docs = render_chart(["--set", "runner.rbac.namespaceScoped=true"])
    deployment = get_doc(docs, "Deployment", "runner")
    env = {e["name"]: e.get("value") for e in deployment["spec"]["template"]["spec"]["containers"][0]["env"]}
    assert env["DISABLE_DISCOVERY"] == "true"
    assert env["CLUSTER_STATS_NAMESPACE"] == "default"
    assert env["NAMESPACE_DATA_MODE"] == "namespaced"
    assert env["HOLMES_DISCOVERY_NAMESPACE"] == "default"
    assert env["DISABLE_PROMETHEUS_DISCOVERY"] == "true"
    assert env["DISABLE_ALERTMANAGER_DISCOVERY"] == "true"


def test_default_rbac_has_no_scoped_env_or_role():
    docs = render_chart()
    assert get_doc(docs, "Role", "runner-role") is None
    assert get_doc(docs, "RoleBinding", "runner-role-binding") is None
    deployment = get_doc(docs, "Deployment", "runner")
    env_names = {e["name"] for e in deployment["spec"]["template"]["spec"]["containers"][0]["env"]}
    assert "DISABLE_DISCOVERY" not in env_names
    assert "CLUSTER_STATS_NAMESPACE" not in env_names


def render_forwarder_chart(extra_args: Optional[List[str]] = None) -> List[dict]:
    cmd = [
        "helm",
        "template",
        str(CHART_PATH),
        "--set",
        "clusterName=test",
        "--set",
        "sinksConfig[0].robusta_sink.name=robusta_ui_sink",
        "-s",
        "templates/forwarder.yaml",
        "-s",
        "templates/forwarder-service-account.yaml",
        "-s",
        "templates/kubewatch-configmap.yaml",
    ] + (extra_args or [])
    output = subprocess.check_output(cmd, text=True)
    return [doc for doc in yaml.safe_load_all(output) if doc]


def test_kubewatch_enabled_by_default():
    docs = render_forwarder_chart()
    assert get_doc(docs, "Deployment", "forwarder") is not None
    assert get_doc(docs, "Service", "forwarder") is not None
    assert get_doc(docs, "ConfigMap", "kubewatch-config") is not None
    assert get_doc(docs, "ServiceAccount", "forwarder-service-account") is not None
    assert get_doc(docs, "ClusterRole", "forwarder-cluster-role") is not None
    assert get_doc(docs, "ClusterRoleBinding", "forwarder-cluster-role-binding") is not None


def test_kubewatch_disabled_removes_everything():
    docs = render_forwarder_chart(["--set", "kubewatch.enabled=false"])
    assert docs == [], f"kubewatch.enabled=false should render no forwarder resources, got: {docs}"


def test_override_cluster_roles_still_replaces_rules():
    docs = render_chart(
        [
            "--set",
            "runner.overrideClusterRoles[0].apiGroups[0]=",
            "--set",
            "runner.overrideClusterRoles[0].resources[0]=pods",
            "--set",
            "runner.overrideClusterRoles[0].verbs[0]=get",
        ]
    )
    cluster_role = get_doc(docs, "ClusterRole", "runner-cluster-role")
    assert cluster_role["rules"] == [{"apiGroups": [""], "resources": ["pods"], "verbs": ["get"]}]


def render_full_chart(extra_args: Optional[List[str]] = None) -> List[dict]:
    cmd = [
        "helm",
        "template",
        "robusta",
        str(CHART_PATH),
        "--set",
        "clusterName=test",
        "--set",
        "sinksConfig[0].robusta_sink.name=robusta_ui_sink",
        "--set",
        "enablePrometheusStack=false",
        "--set",
        "enablePlatformPlaybooks=true",
    ] + (extra_args or [])
    return [doc for doc in yaml.safe_load_all(subprocess.check_output(cmd, text=True)) if doc]


def krr_container(docs: List[dict]) -> dict:
    cron_job = get_doc(docs, "CronJob", "robusta-krr")
    return cron_job["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]


def krr_arguments(tmp_path, extra_args: Optional[List[str]] = None, env: Optional[dict] = None) -> List[str]:
    """Runs the CronJob command with a stand-in python and returns the arguments krr.py would get."""
    container = krr_container(render_full_chart(extra_args))
    python_stub = tmp_path / "python"
    python_stub.write_text('#!/bin/sh\nif [ "$1" = -c ]; then echo generated; exit; fi\nprintf "%s\\n" "$@"\n')
    python_stub.chmod(0o755)
    process_env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", **(env or {})}
    return subprocess.check_output(container["command"], text=True, env=process_env).splitlines()


def flag_values(arguments: List[str], flag: str) -> List[str]:
    return [arguments[index + 1] for index, argument in enumerate(arguments) if argument == flag]


def test_krr_cronjob_default_resources():
    docs = render_full_chart()
    cron_job = get_doc(docs, "CronJob", "robusta-krr")
    assert cron_job["spec"]["schedule"] == "0 12 * * 1"
    assert cron_job["spec"]["concurrencyPolicy"] == "Forbid"
    pod_spec = cron_job["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    assert pod_spec["serviceAccountName"] == "robusta-runner-service-account"

    runner_env = get_doc(docs, "Deployment", "robusta-runner")["spec"]["template"]["spec"]["containers"][0]["env"]
    assert {"name": "KRR_CRONJOB_ENABLED", "value": "true"} in runner_env

    created = set()
    for doc in docs:
        if doc["kind"] in ("Role", "ClusterRole") and "runner" in doc["metadata"]["name"]:
            created.update(*(rule["resources"] for rule in doc["rules"] if "create" in rule["verbs"]))
    assert "secrets" not in created


def test_krr_cronjob_disabled():
    docs = render_full_chart(KRR_CRONJOB_DISABLED)
    assert get_doc(docs, "CronJob", "robusta-krr") is None
    env_names = {e["name"] for e in get_doc(docs, "Deployment", "robusta-runner")["spec"]["template"]["spec"]["containers"][0]["env"]}
    assert "KRR_CRONJOB_ENABLED" not in env_names


def test_krr_cronjob_kept_without_runner_role():
    docs = render_full_chart()
    assert get_doc(docs, "CronJob", "robusta-krr") is not None
    assert get_doc(docs, "Role", "runner-local-role") is None


def test_krr_cronjob_follows_platform_playbooks():
    no_platform = ["--set", "enablePlatformPlaybooks=false"]
    assert get_doc(render_full_chart(no_platform), "CronJob", "robusta-krr") is None
    docs = render_full_chart(no_platform + ["--set", "runner.krrCronJob.enabled=true"])
    assert get_doc(docs, "CronJob", "robusta-krr") is not None


def test_krr_cronjob_off_without_runner_role():
    no_create = ["--set", "runner.rbac.disableCreateFromServiceAccount=true"]
    assert get_doc(render_full_chart(no_create), "CronJob", "robusta-krr") is None
    docs = render_full_chart(no_create + ["--set", "runner.krrCronJob.enabled=true"])
    assert get_doc(docs, "CronJob", "robusta-krr") is not None
    assert get_doc(docs, "Role", "runner-local-role") is None


def test_krr_cronjob_default_arguments(tmp_path):
    arguments = krr_arguments(tmp_path)
    assert arguments[:5] == [
        "krr.py",
        "simple",
        "--publish_scan_url=http://robusta-runner.default.svc.cluster.local/api/trigger",
        "--scan_id=generated",
        "--start_time=generated",
    ]
    assert arguments[5:] == ["--named_sinks=robusta_ui_sink", "--max-workers", "3", "-f", "json", "--width", "2048"]


SCHEDULED_KRR_PLAYBOOK = [
    "--set",
    "customPlaybooks[0].triggers[0].on_schedule.fixed_delay_repeat.seconds_delay=3600",
    "--set-json",
    "customPlaybooks[0].actions[0].krr_scan={}",
]


def test_scheduled_krr_playbook_renders_with_cronjob():
    docs = render_full_chart(SCHEDULED_KRR_PLAYBOOK)
    assert get_doc(docs, "CronJob", "robusta-krr") is not None


def test_scheduled_krr_playbook_kept_without_cronjob():
    docs = render_full_chart(KRR_CRONJOB_DISABLED + SCHEDULED_KRR_PLAYBOOK)
    assert get_doc(docs, "CronJob", "robusta-krr") is None


def krr_job_template(extra_args: List[str]) -> dict:
    docs = render_full_chart(extra_args)
    return get_doc(docs, "CronJob", "robusta-krr")["spec"]["jobTemplate"]


def test_krr_cronjob_keeps_job_labels_and_defaults():
    job = krr_job_template([])
    pod = job["spec"]["template"]
    assert job["metadata"]["labels"] == pod["metadata"]["labels"] == {"app": "krr.robusta.dev"}
    assert job["spec"]["backoffLimit"] == 0
    assert job["spec"]["ttlSecondsAfterFinished"] == 43200
    assert job["spec"]["activeDeadlineSeconds"] == 3600
    container = pod["spec"]["containers"][0]
    assert container["image"] == "us-central1-docker.pkg.dev/genuine-flight-317411/robusta/krr:v2.0.0"
    assert container["imagePullPolicy"] == "Always"
    assert container["resources"] == {"requests": {"memory": "2Gi"}, "limits": {"memory": "2Gi"}}
    assert "securityContext" not in container
    assert pod["spec"]["restartPolicy"] == "Never"


def test_krr_cronjob_needs_robusta_sink():
    docs = render_full_chart(["--set", "sinksConfig[0].robusta_sink=null", "--set", "sinksConfig[0].file_sink.name=test"])
    assert get_doc(docs, "CronJob", "robusta-krr") is None


def test_krr_cronjob_follows_disabled_weekly_playbook():
    docs = render_full_chart(["--set", "disabledPlaybooks[0]=WeeklyKRRScan"])
    assert get_doc(docs, "CronJob", "robusta-krr") is None


def test_krr_cronjob_image_pull_secrets():
    runner_secrets = ["--set", "runner.imagePullSecrets[0].name=runner-registry"]
    pod_spec = krr_job_template(runner_secrets)["spec"]["template"]["spec"]
    assert pod_spec["imagePullSecrets"] == [{"name": "runner-registry"}]

    job_spec_secrets = ["--set", "runner.krrCronJob.jobSpec.imagePullSecrets[0].name=krr-registry"]
    pod_spec = krr_job_template(runner_secrets + job_spec_secrets)["spec"]["template"]["spec"]
    assert pod_spec["imagePullSecrets"] == [{"name": "krr-registry"}]

    assert "imagePullSecrets" not in krr_job_template([])["spec"]["template"]["spec"]


def test_scan_actions_not_in_light_actions():
    light_actions = yaml.safe_load((CHART_PATH / "values.yaml").read_text())["lightActions"]
    assert not {"krr_scan", "popeye_scan"} & set(light_actions)


def test_krr_cronjob_own_settings(tmp_path):
    extra_args = [
        "--set", "globalConfig.prometheus_url=http://prometheus:9090",
        "--set", "runner.krrCronJob.strategy=simple_limit",
        "--set", "runner.krrCronJob.timeout=600",
        "--set", "runner.krrCronJob.image=registry.example/krr:v1",
        "--set", "runner.krrCronJob.memoryLimit=3Gi",
        "--set", "runner.krrCronJob.jobSpec.nodeSelector.pool=scans",
        "--set", "runner.krrCronJob.annotations.team=test",
        "--set", "runner.krrCronJob.serviceAccountName=krr-scan",
        "--set", "runner.krrCronJob.additional_env_vars[0].name=PROMETHEUS_TOKEN",
        "--set", "runner.krrCronJob.additional_env_vars[0].valueFrom.secretKeyRef.name=prometheus",
        "--set", "runner.krrCronJob.additional_env_vars[0].valueFrom.secretKeyRef.key=token",
        "--set", "runner.krrCronJob.additional_env_froms[0].secretRef.name=krr-env",
        "--set-string", 'runner.krrCronJob.krrArgs=--allow-hpa --prometheus-auth-header "Bearer $PROMETHEUS_TOKEN"',
    ]
    arguments = krr_arguments(tmp_path, extra_args, env={"PROMETHEUS_TOKEN": "example-token"})
    assert arguments[1] == "simple_limit"
    assert flag_values(arguments, "-p") == ["http://prometheus:9090"]
    assert flag_values(arguments, "--prometheus-auth-header") == ["Bearer example-token"]
    assert "--allow-hpa" in arguments

    job = krr_job_template(extra_args)
    pod_spec = job["spec"]["template"]["spec"]
    container = pod_spec["containers"][0]
    assert job["spec"]["activeDeadlineSeconds"] == 600
    assert pod_spec["nodeSelector"] == {"pool": "scans"}
    assert pod_spec["serviceAccountName"] == "krr-scan"
    assert job["metadata"]["annotations"] == job["spec"]["template"]["metadata"]["annotations"] == {"team": "test"}
    assert container["image"] == "registry.example/krr:v1"
    assert container["resources"] == {"requests": {"memory": "2Gi"}, "limits": {"memory": "3Gi"}}
    assert [var["name"] for var in container["env"]] == ["RUNNER_API_KEY", "RUNNER_API_AUTH_CHECKSUM", "PROMETHEUS_TOKEN"]
    assert container["envFrom"] == [{"secretRef": {"name": "krr-env"}}]


def test_krr_cronjob_uses_only_prometheus_url_from_other_settings(tmp_path):
    other_settings = [
        "--set", "globalConfig.prometheus_url=http://prometheus:9090",
        "--set", "globalConfig.prometheus_auth=Bearer example-token",
        "--set", "globalConfig.prometheus_additional_headers.X-Scope-OrgID=1",
        "--set", "globalConfig.prometheus_additional_labels.cluster=test",
        "--set", "globalConfig.krr_args=--allow-hpa",
        "--set", "globalConfig.krr_job_spec.nodeSelector.pool=scans",
        "--set", "globalConfig.custom_annotations.team=test",
        "--set", "globalConfig.strategy=simple_limit",
        "--set", "globalConfig.max_workers=1",
        "--set", "globalConfig.timeout=60",
        "--set", "openshift.enabled=true",
        "--set", "runner.additional_env_vars[0].name=KRR_MEMORY_LIMIT",
        "--set", "runner.additional_env_vars[0].value=5Gi",
        "--set", "runner.additional_env_froms[0].secretRef.name=runner-env",
    ]
    default_job = krr_job_template(["--set", "globalConfig.prometheus_url=http://prometheus:9090"])
    assert krr_job_template(other_settings) == default_job
    assert flag_values(krr_arguments(tmp_path, other_settings), "-p") == ["http://prometheus:9090"]
    assert not [doc for doc in render_full_chart(other_settings) if "krr-prometheus" in doc["metadata"]["name"]]


def test_command_actions_value_reaches_the_runner_config():
    assert runner_config()["command_actions"] == []
    platform = ["--set", "enablePlatformPlaybooks=true"]
    assert runner_config(platform)["command_actions"] == []
    assert runner_config(platform + ["--set", "commandActions={http_get}"])["command_actions"] == ["http_get"]
    enabled = runner_config(["--set", "commandActions={http_post,http_get}"])
    assert enabled["command_actions"] == ["http_post", "http_get"]


CUSTOM_PLAYBOOK = ["--set", "customPlaybooks[0].name=base"]
NAMED_PLAYBOOKS = [
    "--set",
    "namedCustomPlaybooks.team-a[0].name=team-a",
    "--set",
    "namedCustomPlaybooks.team-b[0].name=team-b",
    # A later values file drops a named entry by setting it to null.
    "--set-json",
    "namedCustomPlaybooks.team-c=null",
]


@pytest.mark.parametrize(
    "values, names",
    [
        (CUSTOM_PLAYBOOK, ["base"]),
        (NAMED_PLAYBOOKS, ["team-a", "team-b"]),
        (CUSTOM_PLAYBOOK + NAMED_PLAYBOOKS, ["base", "team-a", "team-b"]),
    ],
)
def test_custom_and_named_playbooks_reach_the_runner_config(values, names):
    default_names = playbook_names()
    playbooks = [p.get("name") for p in runner_config(values)["active_playbooks"]]
    assert [name for name in playbooks if name not in default_names] == names


def test_openshift_scc_rendering():
    retired_values = "openshift.createPrivilegedScc=true,openshift.privilegedSccName=privileged"
    docs = render_full_chart(["--set", f"openshift.enabled=true,openshift.createScc=true,{retired_values}"])
    assert [doc["metadata"]["name"] for doc in docs if doc["kind"] == "SecurityContextConstraints"] == ["robusta-scc"]
    assert "privileged" not in yaml.safe_dump(get_doc(docs, "ClusterRole", "runner-cluster-role"))


ON_PREM_TOKEN = base64.b64encode(b'{"store_url": "http://platform.example.com:8000"}').decode()
NETWORK_POLICY_ARGS = ["-s", "templates/runner-networkpolicy.yaml"]
BUNDLED_CALLERS = [
    {"podSelector": {"matchExpressions": [{"key": "app", "operator": "In", "values": ["release-name-forwarder", "krr.robusta.dev"]}]}},
    {"podSelector": {"matchExpressions": [{"key": "app.kubernetes.io/name", "operator": "In", "values": ["alertmanager", "prometheus"]}]}},
]


def test_network_policy_can_be_disabled():
    assert get_doc(render_full_chart(["--set", "runner.networkPolicy.enabled=false"]), "NetworkPolicy") is None


def test_basic_network_policy_restricts_only_ingress():
    policy = get_doc(render_chart(NETWORK_POLICY_ARGS), "NetworkPolicy")
    assert policy["spec"]["policyTypes"] == ["Ingress"]
    assert policy["spec"]["ingress"] == [{"ports": [{"port": 5000, "protocol": "TCP"}], "from": BUNDLED_CALLERS}]


def test_strict_network_policy_restricts_egress():
    policy = get_doc(render_chart(NETWORK_POLICY_ARGS + ["--set", "runner.networkPolicy.strict=true"]), "NetworkPolicy")
    egress_ports = {rule["port"] for rule in policy["spec"]["egress"][1]["ports"]}
    assert policy["spec"]["policyTypes"] == ["Ingress", "Egress"]
    assert policy["spec"]["ingress"][0]["from"] == BUNDLED_CALLERS
    assert policy["spec"]["egress"][0]["to"] == [{"podSelector": {}}]
    assert egress_ports == {53, 5353, 443, 6443}


def strict_network_policy(extra_args: List[str]) -> dict:
    return get_doc(render_chart(NETWORK_POLICY_ARGS + ["--set", "runner.networkPolicy.strict=true"] + extra_args), "NetworkPolicy")["spec"]


def namespace_peer(namespace: str) -> dict:
    return {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": namespace}}}


@pytest.mark.parametrize(
    "values,peer",
    [
        ("runner.networkPolicy.allowedCidrs[0]=10.0.0.5/32", {"ipBlock": {"cidr": "10.0.0.5/32"}}),
        ("kube-prometheus-stack.namespaceOverride=monitoring", namespace_peer("monitoring")),
        ("kube-prometheus-stack.alertmanager.namespaceOverride=alerting", namespace_peer("alerting")),
        ("kube-prometheus-stack.grafana.namespaceOverride=dashboards", namespace_peer("dashboards")),
        ("globalConfig.prometheus_url=http://prometheus.monitoring.svc.cluster.local:9090", namespace_peer("monitoring")),
        ("globalConfig.alertmanager_url=http://alertmanager.alerting.svc:9093", namespace_peer("alerting")),
        ("globalConfig.prometheus_url=http://prometheus.true.svc:9090", namespace_peer("true")),
    ],
)
def test_strict_network_policy_peers_allowed_both_ways(values, peer):
    spec = strict_network_policy(["--set", values])
    assert peer in spec["ingress"][0]["from"]
    assert peer in spec["egress"][0]["to"]
    assert {rule["port"] for rule in spec["egress"][1]["ports"]} == {53, 5353, 443, 6443}


@pytest.mark.parametrize(
    "values,ports",
    [
        ("globalConfig.prometheus_url=https://prometheus.example.com:9090", {9090}),
        ("globalConfig.prometheus_url=http://prometheus.example.com", {80}),
        ("globalConfig.prometheus_url=https://prometheus.example.com", set()),
        ("globalConfig.alertmanager_url=https://alertmanager.example.com:9093", {9093}),
        (f"sinksConfig[1].robusta_sink.token={ON_PREM_TOKEN}", {8000}),
    ],
)
def test_strict_network_policy_egress_ports_follow_configuration(values, ports):
    egress_ports = {rule["port"] for rule in strict_network_policy(["--set-string", values])["egress"][1]["ports"]}
    assert egress_ports == {53, 5353, 443, 6443} | ports


def test_strict_network_policy_keeps_extra_rules():
    extra_rule = "ports[0].port=8428"
    extra_args = ["--set", f"runner.networkPolicy.extraIngress[0].{extra_rule},runner.networkPolicy.extraEgress[0].{extra_rule}"]
    spec = strict_network_policy(extra_args)
    assert spec["ingress"][-1] == spec["egress"][-1] == {"ports": [{"port": 8428}]}


def holmes_pod_annotations(extra_args: Optional[List[str]] = None) -> dict:
    cmd = [
        "helm",
        "template",
        str(CHART_PATH),
        "--set",
        "enableHolmesGPT=true",
        "--set",
        "clusterName=test",
        "--set",
        "sinksConfig[0].robusta_sink.name=robusta_ui_sink",
        "--set",
        "sinksConfig[0].robusta_sink.token=token",
        "-s",
        "charts/holmes/templates/holmes.yaml",
    ] + (extra_args or [])
    docs = [doc for doc in yaml.safe_load_all(subprocess.check_output(cmd, text=True)) if doc]
    return get_doc(docs, "Deployment", "holmes")["spec"]["template"]["metadata"]["annotations"]


def robusta_config_checksum(extra_args: Optional[List[str]] = None) -> str:
    return holmes_pod_annotations(extra_args)["checksum/robusta-config"]


def test_holmes_rolls_when_its_robusta_config_changes():
    baseline = robusta_config_checksum()
    assert robusta_config_checksum(["--set", "clusterName=renamed"]) != baseline
    assert robusta_config_checksum(["--set", "globalConfig.cluster_name=renamed"]) != baseline
    assert robusta_config_checksum(["--set", "sinksConfig[0].robusta_sink.token=rotated"]) != baseline


def test_holmes_rolls_when_the_legacy_robusta_api_key_changes():
    # A robustaApiKey replaces sinksConfig in the rendered config.
    legacy = ["--set", "robustaApiKey=token"]
    assert robusta_config_checksum(legacy) != robusta_config_checksum(legacy + ["--set", "robustaApiKey=rotated"])


def test_holmes_ignores_robusta_config_it_does_not_read():
    baseline = robusta_config_checksum()
    assert robusta_config_checksum(["--set", "clusterZone=zone"]) == baseline
    assert robusta_config_checksum(["--set", "disabledPlaybooks[0]=WeeklyKRRScan"]) == baseline


def test_holmes_robusta_config_checksum_keeps_user_pod_annotations():
    annotations = holmes_pod_annotations(["--set", "holmes.podAnnotations.team=sre"])
    assert annotations["team"] == "sre"
    assert "checksum/robusta-config" in annotations


@pytest.mark.parametrize(
    "values, change",
    [
        # The Holmes-only config ignores globalConfig.cluster_name.
        ("globalConfig.cluster_name=other", "clusterName=renamed"),
        # The Holmes-only config keeps sinksConfig when slackApiKey is set.
        ("slackApiKey=key,slackChannel=channel", "sinksConfig[0].robusta_sink.token=rotated"),
    ],
)
def test_holmes_only_rolls_when_its_robusta_config_changes(values, change):
    args = ["--set", "runner.enabled=false", "--set", values]
    assert robusta_config_checksum(args) != robusta_config_checksum(args + ["--set", change])


@pytest.mark.parametrize("ignored_value", ["slackApiKey=key", "playbooks[0].name=old"])
def test_holmes_only_renders_with_values_it_ignores(ignored_value):
    assert robusta_config_checksum(["--set", "runner.enabled=false", "--set", ignored_value])
