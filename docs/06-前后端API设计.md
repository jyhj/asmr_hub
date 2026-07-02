# 前后端 API 设计

## API 原则

- 所有 API 返回 JSON。
- 长任务返回 `job_id`。
- 高风险执行必须带 audit confirmation。
- 错误返回结构化 `error` 和 `detail`。
- 路径类参数要经过后端校验。

## Works API

```text
GET    /api/works/
POST   /api/works/lookup/
GET    /api/works/{id}/
GET    /api/works/{id}/overview/
POST   /api/works/{id}/refresh-dlsite/
POST   /api/works/{id}/search-sources/
PATCH  /api/works/{id}/
```

`overview` 应聚合返回：

- work。
- DLsite metadata。
- Baidu matches。
- local files。
- source candidates。
- download tasks。
- translation tasks。
- review items。

## Sources API

```text
GET    /api/sources/
POST   /api/sources/search-asmr-one/
POST   /api/sources/search-north-plus/
POST   /api/sources/inspect-north-plus-thread/
POST   /api/sources/{id}/accept/
POST   /api/sources/{id}/reject/
POST   /api/sources/{id}/create-download/
```

## Baidu API

```text
GET    /api/baidu/status/
POST   /api/baidu/scan/
GET    /api/baidu/files/
POST   /api/baidu/import-listing/
POST   /api/baidu/organize/plan/
GET    /api/baidu/organize/plans/
GET    /api/baidu/organize/plans/{id}/
POST   /api/baidu/organize/plans/{id}/dry-run/
POST   /api/baidu/organize/plans/{id}/execute/
```

## Downloads API

```text
GET    /api/downloads/
POST   /api/downloads/
GET    /api/downloads/{id}/
POST   /api/downloads/{id}/cancel/
POST   /api/downloads/{id}/retry/
POST   /api/downloads/{id}/import-manifest/
```

## Translations API

```text
GET    /api/translations/
POST   /api/translations/
GET    /api/translations/{id}/
POST   /api/translations/{id}/cancel/
POST   /api/translations/{id}/retry/
POST   /api/translations/{id}/import-output/
```

## Jobs API

```text
GET    /api/jobs/
POST   /api/jobs/
GET    /api/jobs/{id}/
GET    /api/jobs/{id}/logs/
POST   /api/jobs/{id}/cancel/
POST   /api/jobs/{id}/retry/
```

## Settings API

```text
GET    /api/settings/
PATCH  /api/settings/
POST   /api/settings/check-paths/
POST   /api/settings/check-proxy/
POST   /api/settings/check-projects/
```

## Audit API

```text
GET    /api/audit/
POST   /api/audit/confirm/
GET    /api/audit/{id}/
```

## 前端页面

页面：

- Dashboard。
- Works。
- Work Detail。
- Multi-source Search。
- Baidu Browser。
- Organize Plans。
- Downloads。
- Translations。
- Jobs。
- Review。
- Settings。
- Logs。

关键组件：

- `DataTable`。
- `JobStatusBadge`。
- `ConfirmExecuteDialog`。
- `RiskActionButton`。
- `SourceCandidateList`。
- `WorkSummaryPanel`。
- `PlanItemTable`。
- `LogViewer`。
- `ProgressBar`。
- `PathCheckInput`。
