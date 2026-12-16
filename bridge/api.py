import csv
import json
import hashlib
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import pricing, store
from .catalog import FIELDS, RULES, assess, scan
from .demo import LINKS, generate
from .report import export

DEMO = "Distributor_Pricing.xlsx"


def register(state, name, raw, seed=False):
    if len(raw) > 8000000 or not raw:
        raise ValueError("Expected a non-empty file under 8 MB")
    old = state["files"].get(name)
    sha = hashlib.sha256(raw).hexdigest()
    if old and old["sha"] == sha:
        return
    f = scan(name, raw)
    versions = state["versions"].setdefault(name, [])
    versions.append(sha)
    f.update(version=len(versions), revision=1)
    if seed:
        f["links"] = LINKS.get(name, [])
        f["meta"] = dict(
            zip(
                FIELDS,
                [
                    "Sales Operations" if name == DEMO else "Data Operations",
                    "ERP extract",
                    Path(name).stem.lower(),
                    "Weekly",
                    "Finance, Sales",
                    "Owner review",
                    "12 months",
                ],
            )
        )
    (store.ROOT / sha).write_bytes(raw)
    state["files"][name] = f
    store.audit(
        state,
        "Sample loader" if seed else "Analyst",
        "Registered v" + str(len(versions)),
        name,
    )


def fingerprint(state, name):
    seen = {}

    def visit(n):
        if n in seen or n not in state["files"]:
            return
        f = state["files"][n]
        seen[n] = (f["sha"], f["version"], f["revision"])
        for parent in f["links"]:
            visit(parent)

    visit(name)
    return seen


def validate(state, name, ledger, inject, dataset=None):
    f = state["files"][name]
    if not name.lower().endswith(".xlsx"):
        raise ValueError("Pricing requires an Excel workbook")
    rows, rules = pricing.inputs((store.ROOT / f["sha"]).read_bytes(), f)
    expected = pricing.reference(ledger)
    actual, sql, table = pricing.execute(rows, rules, inject, dataset)
    report = pricing.reconcile(expected, actual)
    run_id = len(state["runs"]) + 1
    path = store.ROOT / f"run-{run_id}.csv"
    with path.open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["order_id", *pricing.METRICS, "source_row"])
        writer.writerows(actual)
    digest = hashlib.sha256(ledger).hexdigest()
    (store.ROOT / digest).write_bytes(ledger)
    status = "Pending" if report["passed"] else "Failed"
    store.audit(state, "Analyst", status, f"{name} • run {run_id}")
    stamp = state["history"][0]["time"]
    if report["passed"]:
        f["validated"] = stamp
    state["runs"].insert(
        0,
        dict(
            id=run_id,
            name=name,
            sql=sql,
            output_hash=hashlib.sha256(path.read_bytes()).hexdigest(),
            formulas=[p["excel"] for p in rules.values()],
            table=table,
            engine="BigQuery" if dataset else "DuckDB",
            time=stamp,
            ledger=digest,
            version=f["version"],
            sources=fingerprint(state, name),
            injected=inject,
            status=status,
            **report,
        ),
    )


@asynccontextmanager
async def lifespan(app):
    with store.workspace() as state:
        if not state["files"]:
            folder = store.ROOT / "samples"
            generate(folder)
            for path in sorted(folder.iterdir()):
                if path.name != "expected.csv":
                    register(state, path.name, path.read_bytes(), True)
            assess(state["files"])
            validate(state, DEMO, (folder / "expected.csv").read_bytes(), True)
    yield


app = FastAPI(title="DataBridge", lifespan=lifespan)


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return Response(str(exc), 422)


@app.get("/api")
def dashboard():
    with store.workspace() as state:
        return dict(
            **state,
            graph=assess(state["files"]),
            categories=list(RULES),
            cloud=bool(os.getenv("BQ_DATASET")),
        )


@app.post("/api/upload")
def upload(files: list[UploadFile]):
    with store.workspace() as state:
        for file in files:
            try:
                register(state, Path(file.filename).name, file.file.read(8000001))
            except Exception as exc:
                raise HTTPException(
                    422, "Cannot import " + file.filename + " • " + str(exc)
                ) from exc
        assess(state["files"])
    return True


class Edit(BaseModel):
    name: str
    category: str
    meta: dict[str, str]
    links: list[str]
    actor: str


@app.post("/api/catalog")
def edit(data: Edit):
    if (
        data.category not in RULES
        or set(data.meta) != set(FIELDS)
        or not data.actor.strip()
    ):
        raise ValueError("Complete classification and reviewer")
    with store.workspace() as state:
        if data.name not in state["files"]:
            raise ValueError("Unknown source")
        f = state["files"][data.name]
        store.audit(
            state, data.actor, f"Updated {f['category']} → {data.category}", data.name
        )
        f.update(
            meta={k: v.strip() for k, v in data.meta.items()},
            links=data.links,
            category=data.category,
            revision=f["revision"] + 1,
        )
        f.pop("validated", None)
        assess(state["files"])
    return True


@app.post("/api/run")
def run(
    name: str = DEMO,
    inject: bool = False,
    ledger: UploadFile | None = None,
    cloud: bool = False,
):
    dataset = os.getenv("BQ_DATASET") if cloud else None
    if cloud and not dataset:
        raise ValueError("Configure BQ_DATASET")
    if name != DEMO and ledger is None:
        raise ValueError("Attach reference CSV")
    raw = (
        ledger.file.read(8000001)
        if ledger
        else (store.ROOT / "samples/expected.csv").read_bytes()
    )
    if len(raw) > 8000000:
        raise ValueError("Reference exceeds 8 MB")
    with store.workspace() as state:
        if name not in state["files"]:
            raise ValueError("Unknown source")
        if not ledger and state["files"][name]["version"] > 1:
            raise ValueError("Attach the updated reference CSV")
        validate(state, name, raw, inject, dataset)
    return True


def verified_output(state, id):
    run = next(r for r in state["runs"] if r["id"] == id)
    path = store.ROOT / f"run-{id}.csv"
    if not path.exists():
        raise ValueError("Candidate missing")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != run["output_hash"]:
        raise ValueError("Candidate changed. Validate again.")
    return raw


@app.post("/api/decision")
def decide(id: int, action: str, actor: str, x_role_key: str = Header("")):
    if action not in ["Approve", "Reject", "Publish", "Rollback"] or not actor.strip():
        raise ValueError("Supply decision and identity")
    review = action in ("Approve", "Reject")
    keys = [os.getenv(k) for k in ("REVIEW_KEY", "PUBLISH_KEY")]
    if any(keys) and (
        not all(keys)
        or keys[0] == keys[1]
        or not secrets.compare_digest(keys[0 if review else 1], x_role_key)
    ):
        raise HTTPException(403, "Invalid role key")
    with store.workspace() as state:
        r = next((x for x in state["runs"] if x["id"] == id), None)
        if not r or not r["passed"] or r["injected"]:
            raise ValueError("Run is blocked")
        name = r["name"]
        live = state["live"].setdefault(name, [])
        if action == "Rollback":
            if len(live) < 2 or live[-1] != id:
                raise ValueError("No prior release")
            verified_output(state, live[-2])
            live.pop()
        else:
            if r["status"] != ("Pending" if review else "Approved"):
                raise ValueError("Invalid transition")

            if (
                json.dumps(r["sources"], sort_keys=True)
                != json.dumps(fingerprint(state, name), sort_keys=True)
                or state["files"][name]["issues"]
            ):
                raise ValueError("Source changed. Validate again.")
            if action != "Reject":
                verified_output(state, id)
            if review:
                r.update(
                    status="Approved" if action == "Approve" else "Rejected",
                    reviewer=actor.strip(),
                )
            else:
                if actor.strip().casefold() == r["reviewer"].casefold():
                    raise ValueError("A different publisher is required")
                r.update(status="Published", publisher=actor.strip())
                live.append(id)
        store.audit(
            state,
            actor,
            action,
            f"{name} • run {id} • active {live[-1] if live else 'none'}",
        )
    return True


@app.get("/api/live")
def live_csv(name: str = DEMO):
    with store.workspace() as state:
        versions = state["live"].get(name)
        if not versions:
            raise HTTPException(404)
        return Response(
            verified_output(state, versions[-1]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=published.csv"},
        )


@app.get("/api/report")
def report():
    with store.workspace() as state:
        return Response(
            export(state),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=DataBridge.xlsx"},
        )


@app.post("/api/repeat")
def repeat(id: int):
    with store.workspace() as state:
        prior = next((r for r in state["runs"] if r["id"] == id), None)
        if not prior or not prior["injected"]:
            raise ValueError("Expected a simulated fault")
        name = prior["name"]
        if prior["version"] != state["files"][name]["version"]:
            raise ValueError("Source changed. Start a new run.")
        dataset = os.getenv("BQ_DATASET") if prior["engine"] == "BigQuery" else None
        if prior["engine"] == "BigQuery" and not dataset:
            raise ValueError("Configure BQ_DATASET")
        validate(
            state, name, (store.ROOT / prior["ledger"]).read_bytes(), False, dataset
        )
    return True


app.mount("/", StaticFiles(directory="ui/dist", html=True, check_dir=False))
