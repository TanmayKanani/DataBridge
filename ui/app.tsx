import { useState, useEffect, ReactNode } from "react";
import { createRoot } from "react-dom/client";
type Pattern = {
  column: string;
  excel: string;
  sql: string;
  inputs: string[];
  reason: string;
  count: number;
  constants: string[];
};
type Source = {
  name: string;
  version: number;
  sha: string;
  category: string;
  suggestion: string;
  evidence: string[];
  validated?: string;
  meta: Record<string, string>;
  links: string[];
  consumed_by: string[];
  advice: string[];
  issues: string[];
  score: Record<string, number>;
  names: Record<string, string>;
  sheets: {
    sheet: string;
    hidden: boolean;
    rows: number;
    duplicates: number;
    missing: number;
    patterns: Pattern[];
    columns: {
      name: string;
      type: string;
      missing: number;
      distinct: number;
      sample: string[];
    }[];
  }[];
};
type Run = {
  id: number;
  name: string;
  version: number;
  status: string;
  engine: string;
  time: string;
  sql: string;
  table: string;
  passed: boolean;
  injected: boolean;
  variance: string;
  checks: {
    metric: string;
    expected: string;
    actual: string;
    passed: boolean;
  }[];
  exceptions: {
    order: string;
    row: number;
    expected: string[];
    actual: string[];
  }[];
};
type State = {
  files: Record<string, Source>;
  runs: Run[];
  graph: { cycles: string[][]; order: string[] };
  categories: string[];
  history: Record<string, string>[];
  live: Record<string, number[]>;
  cloud: boolean;
};
const pages = [
  "Reconciliation",
  "Catalogue",
  "Formula logic",
  "Lineage",
  "Releases",
  "Audit trail",
];
const title = (n: string) => n.replace(/_/g, " ").replace(/\.(xlsx|csv)$/i, "");
const money = (v: string) =>
  v == null
    ? "—"
    : "₹" + Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 });
const score = (f: Source) => Object.values(f.score).reduce((a, b) => a + b, 0);
function Table({ labels, rows }: { labels: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-auto max-h-96">
      <table>
        <thead>
          <tr>
            {labels.map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((x, j) => (
                <td key={j}>{x}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Badge({ ok, label }: { ok: boolean; label: string }) {
  return <span className={ok ? "good" : "bad"}>{label}</span>;
}
function App() {
  const [data, set] = useState<State>(),
    [page, go] = useState(0),
    [id, pick] = useState(0),
    [name, choose] = useState("Distributor_Pricing.xlsx"),
    [query, search] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState(false),
    [actor, identify] = useState(""),
    [key, secret] = useState(""),
    [offset, move] = useState(0),
    [ref, attach] = useState<File>(),
    [cloud, useCloud] = useState(false);
  async function refresh() {
    let res = await fetch("/api");
    if (!res.ok) throw Error(await res.text());
    set(await res.json());
  }
  useEffect(() => {
    refresh().catch((e) => warn(String(e)));
  }, []);
  async function post(path: string, body?: FormData | string) {
    wait(true);
    warn("");
    try {
      let headers: Record<string, string> = {};
      if (typeof body === "string")
        headers["Content-Type"] = "application/json";
      if (path.startsWith("decision")) headers["X-Role-Key"] = key;
      let res = await fetch("/api/" + path, { method: "POST", body, headers });
      if (!res.ok) throw Error(await res.text());
      await refresh();
      if (path.startsWith("run") || path.startsWith("repeat")) {
        pick(0);
        move(0);
        go(0);
      }
      if (path.startsWith("decision")) {
        secret("");
        identify("");
      }
    } catch (e) {
      warn(String(e));
    } finally {
      wait(false);
    }
  }
  if (!data) return <main>{error || "Loading workspace…"}</main>;
  const files = Object.values(data.files),
    f = data.files[name],
    r = data.runs.find((x) => x.id === id) || data.runs[0],
    active = data.live[r.name] || [];
  const run = (n: string, inject = false, ledger?: File) => {
    let body = new FormData();
    if (ledger) body.append("ledger", ledger);
    post(
      "run?" +
        new URLSearchParams({
          name: n,
          inject: String(inject),
          cloud: String(cloud),
        }),
      body,
    );
  };
  const show = (n: string, p: number) => {
    choose(n);
    go(p);
    search("");
    attach(undefined);
  };
  const sourcePicker = (
    <select
      aria-label="Source"
      value={name}
      onChange={(e) => show(e.target.value, page)}
    >
      {files.map((x) => (
        <option key={x.name}>{x.name}</option>
      ))}
    </select>
  );
  const selector = (
    <select
      aria-label="Run"
      value={r.id}
      onChange={(e) => {
        pick(+e.target.value);
        move(0);
      }}
    >
      {data.runs.map((x) => (
        <option key={x.id} value={x.id}>
          Run #{x.id} · {title(x.name)} · {x.status}
        </option>
      ))}
    </select>
  );
  const count = r.exceptions.length;
  const checkTable = (
    <Table
      labels={["Control", "Reference", "SQL", "Result"]}
      rows={r.checks.map((c) => [
        c.metric,
        c.expected,
        c.actual,
        <Badge ok={c.passed} label={c.passed ? "Match" : "Review"} />,
      ])}
    />
  );
  return (
    <>
      <header>
        <div className="flex items-center gap-3">
          <svg width="33" height="33" viewBox="0 0 32 32">
            <path
              fill="none"
              stroke="#78e0c6"
              strokeWidth="4"
              d="M4 27V14a12 12 0 0 1 24 0v13M12 27V14a4 4 0 0 1 8 0v13"
            />
          </svg>
          <strong>DataBridge</strong>
          <span className="hidden md:inline text-slate-300 ml-4">
            Master data workspace
          </span>
        </div>
        <a href="/api/report">↓ &nbsp; Export Excel</a>
      </header>
      <nav>
        {pages.map((x, i) => (
          <button
            key={x}
            className={page === i ? "on" : ""}
            onClick={() => {
              go(i);
              warn("");
              search("");
            }}
          >
            {x}
          </button>
        ))}
      </nav>
      <main>
        {error && (
          <div role="alert" className="alert">
            {error}
          </div>
        )}
        {busy && <div role="status">Processing…</div>}
        <fieldset disabled={busy}>
          {page === 0 && (
            <>
              <div className="row">
                <div>
                  <small>
                    Migration review &nbsp; / &nbsp; {r.engine} · v{r.version}
                  </small>
                  <h1>{title(r.name)}</h1>
                </div>
                {selector}
              </div>
              <section className="grid md:grid-cols-4 grid-cols-2 gap-3 my-5">
                {[
                  "Reference revenue",
                  "SQL revenue",
                  "Revenue variance",
                  "Orders to review",
                ].map((x, i) => (
                  <article key={x}>
                    <label>{x}</label>
                    <h2 className={i >= 2 && count ? "loss" : ""}>
                      {
                        [
                          money(r.checks[10].expected),
                          money(r.checks[10].actual),
                          money(r.variance),
                          count + " / " + r.checks[0].expected,
                        ][i]
                      }
                    </h2>
                  </article>
                ))}
              </section>
              <div className={"row " + (r.passed ? "success" : "alert")}>
                <div>
                  <b>
                    {r.injected
                      ? "Test fault · discount applied twice"
                      : r.passed
                        ? "All checks passed"
                        : "Review required"}
                  </b>
                  <p>
                    {r.injected
                      ? "The SQL multiplies the discount by 2. Publication is blocked."
                      : r.passed
                        ? "Review the validated output in Releases."
                        : "Inspect the order differences below."}
                  </p>
                </div>
                {r.injected ? (
                  <button
                    className="primary"
                    onClick={() => post("repeat?id=" + r.id)}
                  >
                    Remove extra discount &amp; rerun →
                  </button>
                ) : (
                  <button className="primary" onClick={() => go(4)}>
                    Open releases →
                  </button>
                )}
              </div>
              <div className="grid lg:grid-cols-[1.25fr_1fr] gap-5 mt-5">
                <article>
                  <div className="row">
                    <h3>{count ? "Order exceptions" : "Validation checks"}</h3>
                    <Badge
                      ok={r.passed}
                      label={
                        r.checks.filter((c) => c.passed).length +
                        " of 12 passed"
                      }
                    />
                  </div>
                  {count ? (
                    <>
                      <Table
                        labels={[
                          "Order",
                          "Row",
                          "Reference ₹",
                          "SQL ₹",
                          "Delta ₹",
                        ]}
                        rows={r.exceptions
                          .slice(offset, offset + 7)
                          .map((e) => [
                            e.order,
                            e.row ?? "—",
                            money(e.expected[2]),
                            money(e.actual[2]),
                            <span className="loss">
                              {money(
                                String(
                                  Number(e.actual[2] || 0) -
                                    Number(e.expected[2] || 0),
                                ),
                              )}
                            </span>,
                          ])}
                      />
                      <div className="row mt-4">
                        <span>
                          {offset + 1}–{Math.min(offset + 7, count)} of {count}
                        </span>
                        <div>
                          <button
                            disabled={!offset}
                            onClick={() => move(offset - 7)}
                          >
                            ←
                          </button>{" "}
                          <button
                            disabled={offset + 7 >= count}
                            onClick={() => move(offset + 7)}
                          >
                            →
                          </button>
                        </div>
                      </div>
                    </>
                  ) : (
                    checkTable
                  )}
                </article>
                <article>
                  <h3>Calculation trace</h3>
                  <small>Excel · first data row</small>
                  <pre>
                    {(r as Run & { formulas: string[] }).formulas.join("\n")}
                  </pre>
                  <small>BigQuery SQL · run #{r.id}</small>
                  <pre className="dark">{r.sql}</pre>
                  <button onClick={() => show(r.name, 2)}>
                    Inspect source logic ↗
                  </button>
                </article>
              </div>
              {!!count && (
                <article className="mt-5">
                  <h3>Validation checks</h3>
                  {checkTable}
                </article>
              )}
            </>
          )}
          {page === 1 && (
            <>
              <div className="row">
                <h1>Source catalogue</h1>
                <label className="primary cursor-pointer">
                  + Import Excel / CSV
                  <input
                    hidden
                    type="file"
                    multiple
                    accept=".xlsx,.csv"
                    onChange={(e) => {
                      let body = new FormData();
                      Array.from(e.target.files || []).forEach((x) =>
                        body.append("files", x),
                      );
                      post("upload", body);
                      e.target.value = "";
                    }}
                  />
                </label>
              </div>
              <input
                className="w-full my-4"
                placeholder="Search files, categories or columns"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
              <article>
                <Table
                  labels={[
                    "Source",
                    "Category",
                    "Owner",
                    "Readiness",
                    "Status",
                  ]}
                  rows={files
                    .filter((x) =>
                      [
                        x.name,
                        x.category,
                        ...x.sheets.flatMap((s) =>
                          s.columns.map((c) => c.name),
                        ),
                      ]
                        .join(" ")
                        .toLowerCase()
                        .includes(query.toLowerCase()),
                    )
                    .map((x) => [
                      <button
                        className={name === x.name ? "primary" : ""}
                        onClick={() => show(x.name, 1)}
                      >
                        {x.name}
                      </button>,
                      x.category,
                      x.meta.owner || "Unassigned",
                      score(x) + "/100",
                      <Badge
                        ok={!x.issues.length}
                        label={x.issues.length ? "Review" : "Profiled"}
                      />,
                    ])}
                />
              </article>
              <article className="mt-5" key={name + f.version}>
                <div className="row">
                  <h3>
                    {name} · v{f.version}
                  </h3>
                  <button onClick={() => go(2)}>View formulas →</button>
                </div>
                <p>
                  Suggested {f.suggestion} ·{" "}
                  {f.evidence.join(", ") || "No rule matched"} · Last pass{" "}
                  {f.validated || "—"}
                </p>
                <p>
                  {Object.entries(f.score)
                    .map(([k, v]) => k + " " + v)
                    .join(" · ")}
                </p>
                {f.issues.map((x) => (
                  <p className="loss" key={x}>
                    {x}
                  </p>
                ))}
                {f.advice.map((x) => (
                  <p key={x}>{x}</p>
                ))}
                <form
                  className="grid md:grid-cols-3 gap-3 my-5"
                  onSubmit={(e) => {
                    e.preventDefault();
                    let v = Object.fromEntries(
                      new FormData(e.currentTarget),
                    ) as Record<string, string>;
                    let { category, actor, links, ...meta } = v;
                    post(
                      "catalog",
                      JSON.stringify({
                        name,
                        category,
                        actor,
                        meta,
                        links: links
                          .split(",")
                          .map((k) => k.trim())
                          .filter(Boolean),
                      }),
                    );
                  }}
                >
                  {Object.entries(f.meta).map(([k, v]) => (
                    <label key={k}>
                      {k}
                      <input name={k} defaultValue={v} />
                    </label>
                  ))}
                  <label>
                    Category
                    <select name="category" defaultValue={f.category}>
                      {data.categories.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Upstream files (comma separated)
                    <input name="links" defaultValue={f.links.join(", ")} />
                  </label>
                  <label>
                    Reviewer
                    <input name="actor" required />
                  </label>
                  <button className="primary self-end">Save metadata</button>
                </form>
                {f.sheets.map((s) => (
                  <div key={s.sheet}>
                    <h3>
                      {s.sheet} {s.hidden ? "· hidden" : ""}
                    </h3>
                    <p>
                      {s.rows} rows · {s.missing} blanks · {s.duplicates}{" "}
                      duplicates
                    </p>
                    <Table
                      labels={[
                        "Column",
                        "Type",
                        "Distinct",
                        "Missing",
                        "Sample",
                      ]}
                      rows={s.columns.map((c) => [
                        c.name,
                        c.type,
                        c.distinct,
                        c.missing,
                        c.sample.join(", "),
                      ])}
                    />
                  </div>
                ))}
                <pre>
                  SHA-256 {f.sha}
                  {"\n"}Named ranges {JSON.stringify(f.names)}
                </pre>
              </article>
            </>
          )}
          {page === 2 && (
            <>
              <div className="row">
                <h1>Formula logic</h1>
                {sourcePicker}
              </div>
              {f.sheets.map((s) => (
                <article key={s.sheet} className="mt-5">
                  <h3>{s.sheet}</h3>
                  {!s.patterns.length && "No formula cells."}
                  {s.patterns.map((p, i) => (
                    <section key={i}>
                      <b>
                        {p.inputs.join(" + ")} → {p.column}
                      </b>{" "}
                      · {p.count} cells · constants{" "}
                      {p.constants.join(", ") || "—"}
                      <div className="grid md:grid-cols-2 gap-3">
                        <pre>{p.excel}</pre>
                        <pre className="dark">{p.sql || p.reason}</pre>
                      </div>
                    </section>
                  ))}
                </article>
              ))}
              <article className="mt-5">
                <h3>Validate pricing workbook</h3>
                <p>
                  Reference CSV with order_id, quantity, discount and revenue.
                  The sample includes its own ledger.
                </p>
                <input
                  type="file"
                  key={name}
                  accept=".csv"
                  onChange={(e) => attach(e.target.files?.[0])}
                />
                {data.cloud && (
                  <label>
                    <input
                      type="checkbox"
                      checked={cloud}
                      onChange={(e) => useCloud(e.target.checked)}
                    />{" "}
                    Use BigQuery
                  </label>
                )}
                <button
                  className="primary"
                  onClick={() => run(name, false, ref)}
                >
                  Validate
                </button>{" "}
                <button onClick={() => run(name, true, ref)}>
                  Simulate double discount
                </button>
              </article>
            </>
          )}
          {page === 3 && (
            <>
              <h1>Dependency order</h1>
              <article className="my-5">
                <p>
                  Declared workbook links · eligible sources in migration order
                </p>
                {data.graph.order.map((n, i) => (
                  <div key={n} className="row border-b py-3">
                    <span>
                      {i + 1} &nbsp;{" "}
                      {data.files[n].links.map(title).join(" + ") || "Source"} →{" "}
                      <b>{title(n)}</b>
                    </span>
                    <button onClick={() => show(n, 2)}>Column logic ↗</button>
                  </div>
                ))}
              </article>
              <article>
                <h3>Blocked sources</h3>
                {files
                  .filter((x) => !data.graph.order.includes(x.name))
                  .map((x) => (
                    <p key={x.name}>
                      {x.name} · {x.issues.join(", ")}
                    </p>
                  ))}
                {data.graph.cycles.map((c) => (
                  <p key={c.join()}>Cycle · {c.join(" → ")}</p>
                ))}
              </article>
            </>
          )}
          {page === 4 && (
            <>
              <div className="row">
                <h1>Release history</h1>
                {selector}
              </div>
              <article className="my-5">
                <h3>
                  {r.name} · {r.status}
                </h3>
                <p>
                  {r.time} · {r.engine} · {r.table}
                </p>
                {active.length > 0 && (
                  <a href={"/api/live?name=" + encodeURIComponent(r.name)}>
                    Download active release #{active.at(-1)} ↓
                  </a>
                )}
                <div className="flex gap-3 flex-wrap my-4">
                  <input
                    placeholder="Reviewer or publisher"
                    value={actor}
                    onChange={(e) => identify(e.target.value)}
                  />
                  <input
                    type="password"
                    placeholder="Role key if configured"
                    value={key}
                    onChange={(e) => secret(e.target.value)}
                  />
                  {["Approve", "Reject", "Publish", "Rollback"].map((x, i) => (
                    <button
                      className="primary"
                      key={x}
                      disabled={
                        !actor.trim() ||
                        r.injected ||
                        !(i < 2
                          ? r.status === "Pending"
                          : i === 2
                            ? r.status === "Approved"
                            : active.length > 1 && active.at(-1) === r.id)
                      }
                      onClick={() =>
                        post(
                          "decision?" +
                            new URLSearchParams({
                              action: x,
                              actor,
                              id: String(r.id),
                            }),
                        )
                      }
                    >
                      {x}
                    </button>
                  ))}
                </div>
                <p>
                  Approval and publication require different names. Local demo
                  identities are self-reported.
                </p>
              </article>
              <article>
                <Table
                  labels={["Run", "Source", "Engine", "Status", "Variance", ""]}
                  rows={data.runs.map((x) => [
                    x.id,
                    x.name,
                    x.engine,
                    x.status,
                    money(x.variance),
                    <button
                      onClick={() => {
                        pick(x.id);
                        go(0);
                        move(0);
                      }}
                    >
                      Review →
                    </button>,
                  ])}
                />
              </article>
            </>
          )}
          {page === 5 && (
            <>
              <h1>Audit trail</h1>
              <article className="mt-5">
                <Table
                  labels={["UTC", "Actor", "Event", "Subject"]}
                  rows={data.history.map((a) => Object.values(a))}
                />
              </article>
            </>
          )}
        </fieldset>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
