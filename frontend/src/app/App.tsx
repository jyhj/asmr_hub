import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Database,
  Download,
  FolderTree,
  Languages,
  RefreshCw,
  Search,
  Settings,
  ShieldAlert
} from "lucide-react";
import { useEffect, useState } from "react";
import { getJson, patchJson, postJson } from "../api/client";

type Page = "Dashboard" | "Works" | "Work Detail" | "Baidu" | "Downloads" | "Translations" | "Jobs" | "Settings";
type Health = { status: string; service: string };
type HubSettings = Record<string, string>;
type ProjectHealth = Record<string, Record<string, unknown>>;
type Work = {
  id: number;
  product_id: string;
  title: string;
  maker: string;
  release_date: string | null;
  content_type: string;
  dlsite_url: string;
};
type WorkOverview = {
  work: Work;
  summary: {
    source_candidates: number;
    baidu_matches: number;
    downloads: number;
    translations: number;
    needs_review: number;
  };
  sources: SourceCandidate[];
  baidu: { matches: unknown[]; organized: boolean };
  downloads: DownloadTask[];
  translations: unknown[];
  review: unknown[];
};
type SourceCandidate = {
  id: number;
  source: string;
  url: string;
  title: string;
  maker_hint: string;
  score: number;
  status: string;
  requires_login: boolean;
  requires_payment: boolean;
};
type DownloadTask = {
  id: number;
  source: string;
  url: string;
  status: string;
  bytes_total: number;
  bytes_done: number;
  progress: number;
  manifest_json: {
    track_count?: number;
    link_count?: number;
    requires_payment?: boolean;
    download?: {
      summary?: Record<string, number>;
      results?: Array<{ status?: string; target_path?: string; error?: string; reason?: string }>;
    };
  };
};
type Job = {
  id: number;
  job_type: string;
  status: string;
  progress: number;
  error: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};
type BaiduPlan = {
  id: number;
  remote_root: string;
  dry_run: boolean;
  include_non_asmr: boolean;
  status: string;
  summary_json: Record<string, unknown>;
  created_at: string;
  item_count: number;
};
type BaiduPlanItem = {
  id: number;
  source_path: string;
  target_path: string;
  action: string;
  reason: string;
  product_id: string;
  maker: string;
  title: string;
  release_date: string;
};
type BaiduApplyResult = {
  id: number;
  status: string;
  source_path: string;
  target_path: string;
  error: string;
  created_at: string;
};
type BaiduPlanDetail = { plan: BaiduPlan; items: BaiduPlanItem[]; apply_results: BaiduApplyResult[] };

const nav = [
  [Activity, "Dashboard"],
  [Search, "Works"],
  [FolderTree, "Baidu"],
  [Download, "Downloads"],
  [Languages, "Translations"],
  [Database, "Jobs"],
  [Settings, "Settings"]
] as const;

export function App() {
  const [page, setPage] = useState<Page>("Dashboard");
  const [health, setHealth] = useState<Health | null>(null);
  const [settings, setSettings] = useState<HubSettings>({});
  const [productId, setProductId] = useState("RJ01234567");
  const [works, setWorks] = useState<Work[]>([]);
  const [selectedWorkId, setSelectedWorkId] = useState<number | null>(null);
  const [overview, setOverview] = useState<WorkOverview | null>(null);
  const [projectHealth, setProjectHealth] = useState<ProjectHealth | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [downloadTasks, setDownloadTasks] = useState<DownloadTask[]>([]);
  const [baiduPlans, setBaiduPlans] = useState<BaiduPlan[]>([]);
  const [selectedBaiduPlan, setSelectedBaiduPlan] = useState<BaiduPlanDetail | null>(null);
  const [selectedJobLog, setSelectedJobLog] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getJson<Health>("/api/health/").then(setHealth).catch((err) => setError(String(err)));
    refreshSettings();
    refreshWorks();
    refreshJobs();
    refreshDownloadTasks();
    refreshBaiduPlans();
  }, []);

  async function refreshSettings() {
    const result = await getJson<HubSettings>("/api/settings/");
    setSettings(result);
  }

  async function refreshWorks(query = "") {
    const suffix = query ? `?q=${encodeURIComponent(query)}` : "";
    const result = await getJson<Work[]>(`/api/works/${suffix}`);
    setWorks(result);
  }

  async function lookupWork() {
    setBusy(true);
    setError("");
    try {
      const work = await postJson<Work>("/api/works/lookup/", { product_id: productId });
      await refreshWorks();
      await openWork(work.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function openWork(id: number) {
    setSelectedWorkId(id);
    setPage("Work Detail");
    setOverview(null);
    const result = await getJson<WorkOverview>(`/api/works/${id}/overview/`);
    setOverview(result);
  }

  async function checkProjects() {
    setBusy(true);
    try {
      const result = await getJson<ProjectHealth>("/api/settings/check-projects/");
      setProjectHealth(result);
    } finally {
      setBusy(false);
    }
  }

  async function updateSetting(key: string, value: string) {
    const result = await patchJson<{ settings: HubSettings }>("/api/settings/", { [key]: value });
    setSettings(result.settings);
  }

  async function refreshJobs() {
    const result = await getJson<Job[]>("/api/jobs/");
    setJobs(result);
  }

  async function createJob(jobType: string, params: Record<string, unknown> = {}) {
    await postJson<Job>("/api/jobs/create/", { job_type: jobType, params });
    await refreshJobs();
  }

  async function createSourceSearch(source: "asmr-one" | "north-plus", workId: number) {
    const endpoint = source === "asmr-one" ? "/api/sources/search-asmr-one/" : "/api/sources/search-north-plus/";
    await postJson<Job>(endpoint, { work_id: workId });
    await refreshJobs();
    setPage("Jobs");
  }

  async function inspectSource(sourceId: number) {
    await postJson<Job>(`/api/sources/${sourceId}/inspect/`, {});
    await refreshJobs();
    setPage("Jobs");
  }

  async function createDownloadManifest(sourceId: number) {
    await postJson<{ download_task: DownloadTask; job: Job }>("/api/downloads/manifest/", { source_candidate_id: sourceId });
    await refreshJobs();
    setPage("Jobs");
  }

  async function createNorthPlusManifest(sourceId: number) {
    await postJson<{ download_task: DownloadTask }>("/api/downloads/north-plus-manifest/", { source_candidate_id: sourceId });
    if (selectedWorkId) await openWork(selectedWorkId);
  }

  async function executeDownloadTask(taskId: number, limit: number | null = null, confirmText = "") {
    await postJson<{ download_task: DownloadTask; job: Job }>(`/api/downloads/${taskId}/execute/`, { limit, confirm_text: confirmText });
    await refreshJobs();
    await refreshDownloadTasks();
    setPage("Jobs");
  }

  async function retryDownloadTask(taskId: number) {
    await postJson<DownloadTask>(`/api/downloads/${taskId}/retry/`, {});
    await refreshDownloadTasks();
    if (selectedWorkId) await openWork(selectedWorkId);
  }

  async function refreshDownloadTasks() {
    const result = await getJson<DownloadTask[]>("/api/downloads/");
    setDownloadTasks(result);
  }

  async function openJobLog(jobId: number) {
    const result = await getJson<{ log: string }>(`/api/jobs/${jobId}/logs/`);
    setSelectedJobLog(result.log || "");
  }

  async function cancelJob(jobId: number) {
    await postJson<Job>(`/api/jobs/${jobId}/cancel/`, {});
    await refreshJobs();
  }

  async function retryJob(jobId: number) {
    await postJson<Job>(`/api/jobs/${jobId}/retry/`, {});
    await refreshJobs();
  }

  async function refreshBaiduPlans() {
    const result = await getJson<BaiduPlan[]>("/api/baidu/plans/");
    setBaiduPlans(result);
  }

  async function openBaiduPlan(planId: number, action = "", applyStatus = "") {
    const params = new URLSearchParams();
    if (action) params.set("action", action);
    if (applyStatus) params.set("apply_status", applyStatus);
    const suffix = params.toString() ? `?${params.toString()}` : "";
    const result = await getJson<BaiduPlanDetail>(`/api/baidu/plans/${planId}/${suffix}`);
    setSelectedBaiduPlan(result);
  }

  async function createBaiduPlan(params: Record<string, unknown>) {
    await postJson<Job>("/api/baidu/plans/create/", params);
    await refreshJobs();
    setPage("Jobs");
  }

  async function applyBaiduPlan(planId: number, params: Record<string, unknown>) {
    await postJson<{ job: Job; audit_id: number }>(`/api/baidu/plans/${planId}/apply/`, params);
    await refreshJobs();
    await refreshBaiduPlans();
    setPage("Jobs");
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">ASMR Hub</div>
        <nav>
          {nav.map(([Icon, label]) => (
            <button className={page === label ? "navItem active" : "navItem"} key={label} onClick={() => setPage(label)}>
              <Icon size={18} />
              <span>{label}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="main">
        <header className="topbar">
          <div>
            <p className="eyebrow">Local workspace</p>
            <h1>{page}</h1>
          </div>
          <div className={health?.status === "ok" ? "status ok" : "status"}>{health?.status ?? "offline"}</div>
        </header>

        {error ? <pre className="errorBox">{error}</pre> : null}

        {page === "Dashboard" ? (
          <Dashboard
            settings={settings}
            productId={productId}
            setProductId={setProductId}
            lookupWork={lookupWork}
            busy={busy}
            latestWork={overview?.work ?? null}
            openLatest={() => selectedWorkId && openWork(selectedWorkId)}
            worksCount={works.length}
            jobs={jobs}
          />
        ) : null}
        {page === "Works" ? <WorksPage works={works} refreshWorks={refreshWorks} openWork={openWork} /> : null}
        {page === "Work Detail" ? <WorkDetailPage overview={overview} selectedWorkId={selectedWorkId} refresh={() => selectedWorkId && openWork(selectedWorkId)} createSourceSearch={createSourceSearch} inspectSource={inspectSource} createDownloadManifest={createDownloadManifest} createNorthPlusManifest={createNorthPlusManifest} executeDownloadTask={executeDownloadTask} retryDownloadTask={retryDownloadTask} /> : null}
        {page === "Settings" ? (
          <SettingsPage settings={settings} updateSetting={updateSetting} projectHealth={projectHealth} checkProjects={checkProjects} busy={busy} />
        ) : null}
        {page === "Baidu" ? <BaiduPage plans={baiduPlans} selectedPlan={selectedBaiduPlan} refresh={refreshBaiduPlans} openPlan={openBaiduPlan} createPlan={createBaiduPlan} applyPlan={applyBaiduPlan} defaultRemoteRoot={settings.default_remote_root ?? "/同人ASMR"} /> : null}
        {page === "Downloads" ? <DownloadsPage tasks={downloadTasks} refresh={refreshDownloadTasks} retryDownloadTask={retryDownloadTask} executeDownloadTask={executeDownloadTask} /> : null}
        {page === "Translations" ? <Placeholder title="翻译中心" text="等待 WhisperX headless CLI 后接入转写、翻译和字幕输出。" /> : null}
        {page === "Jobs" ? <JobsPage jobs={jobs} refreshJobs={refreshJobs} createJob={createJob} openJobLog={openJobLog} selectedJobLog={selectedJobLog} cancelJob={cancelJob} retryJob={retryJob} /> : null}
      </main>
    </div>
  );
}

function DownloadsPage({
  tasks,
  refresh,
  retryDownloadTask,
  executeDownloadTask
}: {
  tasks: DownloadTask[];
  refresh: () => void;
  retryDownloadTask: (taskId: number) => void;
  executeDownloadTask: (taskId: number, limit?: number | null, confirmText?: string) => void;
}) {
  return (
    <section className="panel tablePanel">
      <div className="toolbar">
        <div><h2>下载中心</h2><p>查看 manifest、执行状态、失败项和重试入口。</p></div>
        <button onClick={refresh}><RefreshCw size={16} />刷新</button>
      </div>
      <table>
        <thead><tr><th>ID</th><th>来源</th><th>状态</th><th>进度</th><th>摘要</th><th>操作</th></tr></thead>
        <tbody>
          {tasks.map((task) => (
            <tr key={task.id}>
              <td>#{task.id}</td>
              <td>{task.source}</td>
              <td>{task.status}</td>
              <td>{formatBytes(task.bytes_done)} / {formatBytes(task.bytes_total)}</td>
              <td>{task.manifest_json.download?.summary ? Object.entries(task.manifest_json.download.summary).map(([key, value]) => `${key}: ${value}`).join(" · ") : `tracks ${task.manifest_json.track_count ?? 0} · links ${task.manifest_json.link_count ?? 0}`}</td>
              <td className="rowActions">
                <button onClick={() => retryDownloadTask(task.id)}>重试</button>
                <button onClick={() => executeDownloadTask(task.id, 0)} disabled={task.status !== "manifest_ready"}>No-op</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function BaiduPage({
  plans,
  selectedPlan,
  refresh,
  openPlan,
  createPlan,
  applyPlan,
  defaultRemoteRoot
}: {
  plans: BaiduPlan[];
  selectedPlan: BaiduPlanDetail | null;
  refresh: () => void;
  openPlan: (planId: number, action?: string, applyStatus?: string) => void;
  createPlan: (params: Record<string, unknown>) => void;
  applyPlan: (planId: number, params: Record<string, unknown>) => void;
  defaultRemoteRoot: string;
}) {
  const [listing, setListing] = useState("");
  const [remoteRoot, setRemoteRoot] = useState(defaultRemoteRoot);
  const [workers, setWorkers] = useState("20");
  const [includeNonAsmr, setIncludeNonAsmr] = useState(false);
  const [actionFilter, setActionFilter] = useState("");
  const [applyStatusFilter, setApplyStatusFilter] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const actionCounts = selectedPlan?.plan.summary_json.summary as Record<string, number> | undefined;
  const applyCounts = selectedPlan?.plan.summary_json.last_apply && typeof selectedPlan.plan.summary_json.last_apply === "object"
    ? (selectedPlan.plan.summary_json.last_apply as { summary?: Record<string, number> }).summary
    : undefined;
  function filterPlan(action: string) {
    if (!selectedPlan) return;
    setActionFilter(action);
    openPlan(selectedPlan.plan.id, action, applyStatusFilter);
  }
  function filterApply(status: string) {
    if (!selectedPlan) return;
    setApplyStatusFilter(status);
    openPlan(selectedPlan.plan.id, actionFilter, status);
  }
  return (
    <div className="detailLayout wideDetail">
      <section className="panel tablePanel">
        <div className="toolbar">
          <div><h2>Baidu 整理计划</h2><p>创建 remote-asmr-plan dry-run 任务，并导入计划条目供 review。</p></div>
          <button onClick={refresh}><RefreshCw size={16} />刷新</button>
        </div>
        <div className="planForm">
          <input value={listing} onChange={(event) => setListing(event.target.value)} placeholder="listing jsonl/txt 路径；留空则扫描远程目录" />
          <input value={remoteRoot} onChange={(event) => setRemoteRoot(event.target.value)} placeholder="远程目录" />
          <input value={workers} onChange={(event) => setWorkers(event.target.value)} placeholder="workers" />
          <label className="checkboxRow"><input type="checkbox" checked={includeNonAsmr} onChange={(event) => setIncludeNonAsmr(event.target.checked)} />包含非 ASMR</label>
          <button onClick={() => createPlan({ listing, remote_root: remoteRoot, workers: Number(workers) || 20, include_non_asmr: includeNonAsmr })}><FolderTree size={16} />创建计划任务</button>
        </div>
        <table>
          <thead><tr><th>ID</th><th>状态</th><th>Root</th><th>条目</th><th>创建时间</th></tr></thead>
          <tbody>
            {plans.map((plan) => (
              <tr key={plan.id} onClick={() => { setActionFilter(""); setApplyStatusFilter(""); openPlan(plan.id); }}>
                <td>#{plan.id}</td><td>{plan.status}</td><td>{plan.remote_root}</td><td>{plan.item_count}</td><td>{formatDate(plan.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <aside className="inspector panel">
        <h2>计划详情</h2>
        {selectedPlan ? (
          <>
            <StatusLine label="Move" value={actionCounts?.move ?? 0} />
            <StatusLine label="Skip" value={actionCounts?.skip ?? 0} />
            <StatusLine label="Review" value={actionCounts?.review ?? 0} warn />
            {applyCounts ? (
              <div className="applySummary">
                <strong>最近 Apply</strong>
                {Object.entries(applyCounts).map(([status, count]) => <span key={status}>{status}: {count}</span>)}
              </div>
            ) : null}
            <div className="segmented">
              {["", "move", "skip", "review"].map((action) => (
                <button key={action || "all"} className={actionFilter === action ? "active" : ""} onClick={() => filterPlan(action)}>{action || "all"}</button>
              ))}
            </div>
            <div className="applyBox">
              <button onClick={() => applyPlan(selectedPlan.plan.id, { execute: false })}>Dry-run apply</button>
              <input value={confirmText} onChange={(event) => setConfirmText(event.target.value)} placeholder={`EXECUTE BAIDU PLAN ${selectedPlan.plan.id}`} />
              <button className="dangerButton" onClick={() => applyPlan(selectedPlan.plan.id, { execute: true, confirm_text: confirmText })}>Execute</button>
            </div>
            <div className="detailTableWrap">
              <table className="compactTable">
                <thead><tr><th>动作</th><th>RJ</th><th>来源</th><th>目标/原因</th></tr></thead>
                <tbody>
                  {selectedPlan.items.map((item) => (
                    <tr key={item.id}>
                      <td>{item.action}</td><td>{item.product_id || "-"}</td><td>{item.source_path}</td><td>{item.target_path || item.reason || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {selectedPlan.apply_results.length ? (
              <div className="detailTableWrap applyResultsWrap">
                <div className="segmented compactSegmented">
                  {["", "failed", "dry_run", "moved", "skipped_exists"].map((status) => (
                    <button key={status || "all"} className={applyStatusFilter === status ? "active" : ""} onClick={() => filterApply(status)}>{status || "all"}</button>
                  ))}
                </div>
                <table className="compactTable">
                  <thead><tr><th>结果</th><th>来源</th><th>目标</th><th>错误</th></tr></thead>
                  <tbody>
                    {selectedPlan.apply_results.map((item) => (
                      <tr key={item.id}>
                        <td>{item.status}</td><td>{item.source_path}</td><td>{item.target_path || "-"}</td><td>{item.error || "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </>
        ) : <p>选择一个计划查看条目。</p>}
      </aside>
    </div>
  );
}

function Dashboard({
  settings,
  productId,
  setProductId,
  lookupWork,
  busy,
  latestWork,
  openLatest,
  worksCount,
  jobs
}: {
  settings: HubSettings;
  productId: string;
  setProductId: (value: string) => void;
  lookupWork: () => void;
  busy: boolean;
  latestWork: Work | null;
  openLatest: () => void;
  worksCount: number;
  jobs: Job[];
}) {
  const runningJobs = jobs.filter((job) => job.status === "running" || job.status === "queued").length;
  const failedJobs = jobs.filter((job) => job.status === "failed").length;
  return (
    <>
      <section className="grid stats">
        <Metric label="作品数" value={String(worksCount)} />
        <Metric label="运行/排队任务" value={String(runningJobs)} />
        <Metric label="失败任务" value={String(failedJobs)} />
        <Metric label="Baidu Root" value={settings.default_remote_root ?? "/同人ASMR"} />
      </section>

      <section className="panel lookupPanel">
        <div className="sectionHeader">
          <div>
            <h2>RJ 查询</h2>
            <p>通过 anime-backup-desktop 查询 DLsite 元数据，并在 ASMR Hub 建立作品记录。</p>
          </div>
        </div>
        <div className="lookupRow">
          <input value={productId} onChange={(event) => setProductId(event.target.value)} />
          <button onClick={lookupWork} disabled={busy}>{busy ? "查询中" : "查询"}</button>
        </div>
        {latestWork ? (
          <button className="workCard asButton" onClick={openLatest}>
            <div>
              <span className="eyebrow">{latestWork.product_id}</span>
              <h3>{latestWork.title}</h3>
              <p>{latestWork.maker || "Unknown maker"}</p>
            </div>
            <ArrowRight size={18} />
          </button>
        ) : null}
      </section>

      <section className="grid roadmap">
        <Roadmap title="Baidu Plan" items={["Scan /同人ASMR", "Import dry-run plan", "Review conflicts", "Execute with confirmation"]} />
        <Roadmap title="Source Discovery" items={["asmr.one lookup", "north-plus search", "Thread inspection", "Candidate ranking"]} />
        <Roadmap title="Translation" items={["Select audio", "Create WhisperX task", "Export subtitles", "Attach outputs to work"]} />
      </section>
    </>
  );
}

function WorksPage({ works, refreshWorks, openWork }: { works: Work[]; refreshWorks: (query?: string) => void; openWork: (id: number) => void }) {
  const [query, setQuery] = useState("");
  return (
    <section className="panel tablePanel">
      <div className="toolbar">
        <div>
          <h2>作品库</h2>
          <p>按 RJ、标题或 maker 搜索已入库作品。</p>
        </div>
        <div className="toolbarActions">
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="RJ / title / maker" />
          <button onClick={() => refreshWorks(query)}><Search size={16} />搜索</button>
        </div>
      </div>
      <table>
        <thead>
          <tr><th>RJ</th><th>标题</th><th>Maker</th><th>发售日</th><th>类型</th></tr>
        </thead>
        <tbody>
          {works.map((work) => (
            <tr key={work.id} onClick={() => openWork(work.id)}>
              <td>{work.product_id}</td><td>{work.title}</td><td>{work.maker || "-"}</td><td>{work.release_date || "-"}</td><td>{work.content_type || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function WorkDetailPage({
  overview,
  selectedWorkId,
  refresh,
  createSourceSearch,
  inspectSource,
  createDownloadManifest,
  createNorthPlusManifest,
  executeDownloadTask,
  retryDownloadTask
}: {
  overview: WorkOverview | null;
  selectedWorkId: number | null;
  refresh: () => void;
  createSourceSearch: (source: "asmr-one" | "north-plus", workId: number) => void;
  inspectSource: (sourceId: number) => void;
  createDownloadManifest: (sourceId: number) => void;
  createNorthPlusManifest: (sourceId: number) => void;
  executeDownloadTask: (taskId: number, limit?: number | null, confirmText?: string) => void;
  retryDownloadTask: (taskId: number) => void;
}) {
  const [downloadConfirm, setDownloadConfirm] = useState("");
  if (!selectedWorkId) return <Placeholder title="未选择作品" text="请从 Dashboard 查询 RJ，或从 Works 列表打开作品。" />;
  if (!overview) return <Placeholder title="加载中" text="正在读取作品聚合状态。" />;
  const { work, summary } = overview;
  return (
    <div className="detailLayout">
      <section className="detailMain panel">
        <div className="toolbar">
          <div><p className="eyebrow">{work.product_id}</p><h2>{work.title}</h2><p>{work.maker || "Unknown maker"}</p></div>
          <div className="toolbarActions">
            <button onClick={() => createSourceSearch("asmr-one", work.id)}><Search size={16} />asmr.one</button>
            <button onClick={() => createSourceSearch("north-plus", work.id)}><Search size={16} />north-plus</button>
            <button onClick={refresh}><RefreshCw size={16} />刷新</button>
          </div>
        </div>
        <dl className="definitionGrid">
          <div><dt>发售日</dt><dd>{work.release_date || "-"}</dd></div>
          <div><dt>内容类型</dt><dd>{work.content_type || "-"}</dd></div>
          <div><dt>DLsite</dt><dd>{work.dlsite_url ? <a href={work.dlsite_url} target="_blank">打开页面</a> : "-"}</dd></div>
        </dl>
        <div className="sourceList">
          <h3>来源候选</h3>
          {overview.sources.length ? overview.sources.map((source) => (
            <div className="sourceItem" key={source.id}>
              <div>
                <strong>{source.source}</strong>
                <a href={source.url} target="_blank">{source.title || source.url}</a>
                <span>{source.status}{source.requires_login ? " · requires login" : ""}{source.requires_payment ? " · requires payment" : ""}</span>
              </div>
              <div className="sourceActions">
                {source.source === "north-plus" ? <button onClick={() => inspectSource(source.id)}><Search size={16} />解析</button> : null}
                {source.source === "north-plus" && ["inspected", "found"].includes(source.status) ? <button onClick={() => createNorthPlusManifest(source.id)}><Download size={16} />资源清单</button> : null}
                {source.source === "asmr.one" ? <button onClick={() => createDownloadManifest(source.id)}><Download size={16} />Manifest</button> : null}
              </div>
            </div>
          )) : <p className="emptyText">暂无来源候选。</p>}
        </div>
        {overview.downloads.length ? (
          <div className="sourceList">
            <h3>下载任务</h3>
            {overview.downloads.map((task) => (
              <div className="sourceItem" key={task.id}>
                <div>
                  <strong>{task.source}</strong>
                  <span>{task.status} · {formatBytes(task.bytes_done)} / {formatBytes(task.bytes_total)} · tracks {task.manifest_json.track_count ?? 0} · links {task.manifest_json.link_count ?? 0}</span>
                  {task.manifest_json.requires_payment ? <span className="dangerText">requires payment authorization</span> : null}
                  {task.manifest_json.download?.summary ? <span>{Object.entries(task.manifest_json.download.summary).map(([key, value]) => `${key}: ${value}`).join(" · ")}</span> : null}
                  <a href={task.url} target="_blank">{task.url}</a>
                  {downloadFailures(task).length ? <span className="dangerText">失败项：{downloadFailures(task).slice(0, 3).map((row) => row.target_path || row.error || row.reason || row.status).join(" / ")}</span> : null}
                </div>
                {task.status === "manifest_ready" ? (
                  <div className="sourceActions">
                    <button onClick={() => executeDownloadTask(task.id, 0)}>No-op</button>
                    <input value={downloadConfirm} onChange={(event) => setDownloadConfirm(event.target.value)} placeholder={`DOWNLOAD ASMR ${task.id}`} />
                    <button onClick={() => executeDownloadTask(task.id, null, downloadConfirm)}><Download size={16} />下载</button>
                  </div>
                ) : <button onClick={() => retryDownloadTask(task.id)}>重试</button>}
              </div>
            ))}
          </div>
        ) : null}
      </section>
      <aside className="inspector panel">
        <h2>聚合状态</h2>
        <StatusLine label="来源候选" value={summary.source_candidates} />
        <StatusLine label="Baidu 匹配" value={summary.baidu_matches} />
        <StatusLine label="下载任务" value={summary.downloads} />
        <StatusLine label="翻译任务" value={summary.translations} />
        <StatusLine label="Review" value={summary.needs_review} warn />
      </aside>
    </div>
  );
}

function SettingsPage({
  settings,
  updateSetting,
  projectHealth,
  checkProjects,
  busy
}: {
  settings: HubSettings;
  updateSetting: (key: string, value: string) => void;
  projectHealth: ProjectHealth | null;
  checkProjects: () => void;
  busy: boolean;
}) {
  const keys = ["anime_backup_root", "crawler_project_root", "whisperx_project_root", "default_remote_root", "north_plus_browser_state"];
  return (
    <section className="panel settingsPanel">
      <div className="toolbar">
        <div><h2>设置</h2><p>本机项目路径和默认远程目录。</p></div>
        <button onClick={checkProjects} disabled={busy}><CheckCircle2 size={16} />检查项目</button>
      </div>
      <div className="settingsList">
        {keys.map((key) => <SettingInput key={key} name={key} value={settings[key] ?? ""} onSave={(value) => updateSetting(key, value)} />)}
      </div>
      {projectHealth ? <pre className="codeBox">{JSON.stringify(projectHealth, null, 2)}</pre> : null}
    </section>
  );
}

function JobsPage({
  jobs,
  refreshJobs,
  createJob,
  openJobLog,
  selectedJobLog,
  cancelJob,
  retryJob
}: {
  jobs: Job[];
  refreshJobs: () => void;
  createJob: (jobType: string, params?: Record<string, unknown>) => void;
  openJobLog: (jobId: number) => void;
  selectedJobLog: string;
  cancelJob: (jobId: number) => void;
  retryJob: (jobId: number) => void;
}) {
  return (
    <div className="detailLayout">
      <section className="panel tablePanel">
        <div className="toolbar">
          <div><h2>任务中心</h2><p>创建轻量任务，使用后端 worker 执行并查看日志。</p></div>
          <div className="toolbarActions">
            <button onClick={() => createJob("project_health")}><CheckCircle2 size={16} />项目检查</button>
            <button onClick={refreshJobs}><RefreshCw size={16} />刷新</button>
          </div>
        </div>
        <table>
          <thead>
            <tr><th>ID</th><th>类型</th><th>状态</th><th>进度</th><th>创建时间</th><th>操作</th></tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id} onClick={() => openJobLog(job.id)}>
                <td>#{job.id}</td><td>{job.job_type}</td><td>{job.status}</td><td>{Math.round(job.progress * 100)}%</td><td>{formatDate(job.created_at)}</td>
                <td className="rowActions">
                  <button onClick={(event) => { event.stopPropagation(); cancelJob(job.id); }} disabled={!['queued', 'running'].includes(job.status)}>取消</button>
                  <button onClick={(event) => { event.stopPropagation(); retryJob(job.id); }}>重试</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <aside className="inspector panel">
        <h2>任务日志</h2>
        <pre className="logBox">{selectedJobLog || "选择一个任务查看日志。Worker 命令：uv run python manage.py run_worker --once"}</pre>
      </aside>
    </div>
  );
}

function SettingInput({ name, value, onSave }: { name: string; value: string; onSave: (value: string) => void }) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  return <label className="settingRow"><span>{name}</span><input value={draft} onChange={(event) => setDraft(event.target.value)} /><button onClick={() => onSave(draft)}>保存</button></label>;
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="metric panel"><span>{label}</span><strong title={value}>{value}</strong></div>;
}

function Roadmap({ title, items }: { title: string; items: string[] }) {
  return <div className="panel roadmapCard"><h2>{title}</h2><ul>{items.map((item) => <li key={item}>{item}</li>)}</ul></div>;
}

function StatusLine({ label, value, warn = false }: { label: string; value: number; warn?: boolean }) {
  return <div className="statusLine"><span>{warn ? <ShieldAlert size={15} /> : null}{label}</span><strong>{value}</strong></div>;
}

function Placeholder({ title, text }: { title: string; text: string }) {
  return <section className="panel placeholder"><h2>{title}</h2><p>{text}</p></section>;
}

function formatDate(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

function formatBytes(value: number) {
  if (!value) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let size = value;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${size.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}

function downloadFailures(task: DownloadTask) {
  return (task.manifest_json.download?.results ?? []).filter((row) => row.status && !["downloaded", "dry_run"].includes(row.status));
}
