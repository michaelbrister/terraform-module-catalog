"""Read only public GitHub repositories. Never run module code."""
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess
import tempfile

OWNER = "michaelbrister"
CLOUDS = {"azurerm": "Azure", "aws": "AWS", "google": "GCP"}
REPO = re.compile(r"terraform-(azurerm|aws|google)-([a-z0-9][a-z0-9-]*)")


def identity(repo):
    match = REPO.fullmatch(repo)
    if match and match[2] not in {"template", "landing-zones"}:
        return "/".join(match.groups())
    return None


URL = f"https://github.com/{OWNER}/"
TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SOURCE = re.compile(r'(?m)^\s*source\s*=\s*"([^"]+)"')
GIT = re.compile(r"git::https://github\.com/michaelbrister/((?:terraform|tf-module)-(?:azurerm|aws|google)-[a-z0-9-]+)\.git(?:\?ref=([^&]+))?")
GROUPS = {
    "Observability": "monitor- log-analytics application-insights",
    "Identity & security": "key-vault role- user-assigned federated pim- defender sentinel disk-encryption",
    "Governance": "policy- management- subscription consumption-budget resource-group",
    "Data & storage": "storage- cosmosdb mssql mysql postgresql managed-redis",
    "Applications & compute": "automation-account app-service linux- windows- virtual-machine maintenance-",
    "Containers": "container- kubernetes",
    "Integration": "eventgrid eventhub servicebus logic-app api-management",
    "Backup": "backup- recovery-services data-protection",
    "Networking": "application-gateway bastion firewall front-door load-balancer nat- network- private- public-ip route-table subnet virtual-network web-application",
}


EXTRA = {
    "aws": {
        "Networking": "vpc subnet route internet-gateway nat security-group transit-gateway elb alb nlb route53 cloudfront",
        "Data & storage": "s3 rds dynamodb ebs efs aurora elasticache redshift",
        "Identity & security": "iam kms secrets-manager acm waf guardduty",
        "Observability": "cloudwatch cloudtrail xray",
        "Applications & compute": "ec2 lambda autoscaling launch-template",
        "Containers": "ecs eks ecr fargate",
        "Integration": "sns sqs eventbridge api-gateway kinesis",
        "Governance": "organizations account config budgets",
    },
    "google": {
        "Networking": "compute-network compute-subnet compute-router compute-firewall compute-address network vpc dns load-balancer",
        "Data & storage": "storage sql cloud-sql bigquery firestore spanner redis",
        "Identity & security": "iam service-account kms secret-manager",
        "Observability": "logging monitoring",
        "Applications & compute": "compute cloud-functions app-engine",
        "Containers": "container gke cloud-run artifact-registry",
        "Integration": "pubsub scheduler eventarc",
        "Governance": "project folder organization billing",
    },
}


def category(provider, name):
    return next((k for k, v in EXTRA.get(provider, GROUPS).items() if name.startswith(tuple(v.split()))), "Other")


def latest(tags):
    versions = [(tuple(map(int, m.groups())), t) for t in tags if (m := TAG.fullmatch(t))]
    return max(versions, default=((), ""))[1]


def dependencies(text):
    pins = {}
    for source in SOURCE.findall(text):
        match = GIT.fullmatch(source)
        if match:
            repo, pin = match.groups()
            pin = pin or "unpinned"
        elif source.startswith("../terraform-"):
            repo, pin = source[3:], "local"
        elif source.startswith(("./", "hashicorp/", "azure/")):
            continue
        else:
            raise ValueError("Unexpected module/provider source. Review the parser before publishing.")
        name = identity(repo.replace("tf-module-azurerm-", "terraform-azurerm-"))
        if not name:
            raise ValueError("Unexpected module name")
        if name in pins and pins[name] != pin:
            raise ValueError(f"Conflicting pins for {name}")
        pins[name] = pin
    return dict(sorted(pins.items()))


def inspect(key, files, read):
    provider, name = key.split("/", 1)
    ci = read(".github/workflows/ci.yml")
    make = read("Makefile")
    tf = "\n".join(read(f) for f in files if "/" not in f and f.endswith(".tf"))
    checks = {"README": "README.md" in files,
              "Terratest": any(f.startswith("test/") and f.endswith("_test.go") for f in files),
              "Terraform validate": "terraform validate" in make,
              "TFLint": "tflint" in make, "Trivy": "trivy config" in make,
              "Conftest": "conftest.yml@" in ci, "Tagging": "tag-module.yml@" in ci}
    title = read("README.md").split("\n")[0].lstrip("# ").strip() or name
    return dict(id=key, provider=provider, name=name, title=title, category=category(provider, name), checks=checks, deps=dependencies(tf))


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def remote(repo):
    name = identity(repo)
    with tempfile.TemporaryDirectory() as temp:
        command("git", "clone", "--bare", "-q", URL + repo + ".git", temp)

        def git(*args):
            return command("git", "--git-dir", temp, *args)

        tag = latest(git("tag", "--list").splitlines())
        head = git("rev-parse", "HEAD")
        def tree(ref):
            files = set(git("ls-tree", "-r", "--name-only", ref).splitlines())
            return inspect(name, files, lambda f: git("show", ref+":"+f) if f in files else "")
        row = tree(head)
        row["release_deps"] = tree("refs/tags/" + tag)["deps"] if tag else {}
        ci = command("gh", "api", f"repos/{OWNER}/{repo}/actions/runs?event=push&head_sha={head}&per_page=1",
                     "--jq", '.workflow_runs[0] | (.conclusion // .status // "unknown")')
        row.update(repo=URL+repo, version=tag, ci=ci, head=head,
                   tagged_commit_date=git("log", "-1", "--format=%cI", "refs/tags/"+tag) if tag else "")
        return name, row


def discover():
    repos = command("gh", "api", "--paginate", f"users/{OWNER}/repos?type=owner&per_page=100",
                    "--jq", '.[] | select(.visibility=="public" and .fork==false) | .name')
    names = [n for n in repos.splitlines() if identity(n)]
    if not names:
        raise ValueError("Empty public repository list")
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(remote, sorted(names)))


def local(root, rows):
    for d in sorted(root.glob("terraform-*")):
        name = identity(d.name)
        if not d.is_dir() or not name:
            continue
        files = {f.name for f in d.glob("*") if f.is_file()}
        files.update("test/"+f.name for f in (d/"test").glob("*_test.go"))
        row = rows.setdefault(name, dict(repo="", version="", ci="local", release_deps={}))
        row.update(inspect(name, files, lambda f: (d/f).read_text() if (d/f).is_file() else ""))
    return rows


if __name__ == "__main__":
    print(json.dumps(discover(), indent=2))
