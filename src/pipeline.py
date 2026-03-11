from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from src.llm import LLMClient
from src.schema import (
    BatchOutput,
    InputJob,
    JobStructured,
    map_skill_to_category,
    normalize_currency,
    normalize_location_text,
    normalize_remote_mode,
    normalize_salary_period,
    normalize_salary_value,
    normalize_seniority_level,
    normalize_skill_name,
)


@dataclass
class RunSummary:
    output_json: Path
    output_csv: Path
    output_html: Path
    total: int
    success_count: int
    fallback_count: int
    top_seniority: list[tuple[str, int]]
    top_skills: list[tuple[str, int]]


def structure_jobs(records: list[InputJob], model: str = "gpt-4.1-mini", show_progress: bool = True) -> BatchOutput:
    llm = LLMClient(model=model)
    items: list[JobStructured] = []
    success_count = 0
    fallback_count = 0

    source_name = records[0].source if records else "unknown"

    iterator = tqdm(records, desc="Structurizing jobs", unit="job") if show_progress else records
    for row in iterator:
        try:
            extracted = llm.extract(raw_title=row.raw_title, raw_description=row.raw_description)
            normalized_skills = []
            seen = set()
            for skill in extracted.skills:
                norm = normalize_skill_name(skill)
                if norm != "Other" and norm not in seen:
                    normalized_skills.append(norm)
                    seen.add(norm)

            categories = sorted({map_skill_to_category(skill) for skill in normalized_skills})
            salary_min = normalize_salary_value(extracted.salary_min)
            salary_max = normalize_salary_value(extracted.salary_max)
            if salary_min is not None and salary_max is not None and salary_min > salary_max:
                salary_min, salary_max = salary_max, salary_min

            items.append(
                JobStructured(
                    title=row.raw_title,
                    seniority_level=normalize_seniority_level(extracted.seniority_level),
                    normalized_title=(extracted.normalized_title or row.raw_title or "").strip()[:180],
                    salary_min=salary_min,
                    salary_max=salary_max,
                    salary_currency=normalize_currency(extracted.salary_currency),
                    salary_period=normalize_salary_period(extracted.salary_period),
                    city=normalize_location_text(extracted.city),
                    country=normalize_location_text(extracted.country),
                    remote_mode=normalize_remote_mode(extracted.remote_mode),
                    is_management=bool(extracted.is_management),
                    is_research=bool(extracted.is_research),
                    is_consulting=bool(extracted.is_consulting),
                    is_operations=bool(extracted.is_operations),
                    is_contractor=bool(extracted.is_contractor),
                    skills=normalized_skills,
                    skill_categories=categories,
                    source=row.source,
                    source_url=row.source_url,
                )
            )
            success_count += 1
        except Exception as exc:  # noqa: BLE001
            items.append(
                JobStructured(
                    title=row.raw_title,
                    seniority_level=None,
                    normalized_title=row.raw_title,
                    salary_min=None,
                    salary_max=None,
                    salary_currency=None,
                    salary_period=None,
                    city=None,
                    country=None,
                    remote_mode="unknown",
                    is_management=False,
                    is_research=False,
                    is_consulting=False,
                    is_operations=False,
                    is_contractor=False,
                    skills=[],
                    skill_categories=[],
                    source=row.source,
                    source_url=row.source_url,
                    error=str(exc),
                )
            )
            fallback_count += 1
        if show_progress and hasattr(iterator, "set_postfix"):
            iterator.set_postfix(success=success_count, fallback=fallback_count)

    return BatchOutput(
        source=source_name,
        model=model,
        total=len(records),
        success_count=success_count,
        fallback_count=fallback_count,
        items=items,
    )


def save_batch(output: BatchOutput, output_dir: str = "output") -> RunSummary:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = out_dir / f"jobs_structured_{stamp}.json"
    csv_path = out_dir / f"jobs_structured_{stamp}.csv"
    html_path = out_dir / f"jobs_structured_{stamp}.html"

    payload = output.model_dump(mode="json")
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = [
        {
            "Title": item.normalized_title,
            "skills": "; ".join(item.skills),
            "skill_categories": "; ".join(item.skill_categories),
            "seniority": item.seniority_level,
            "salary min": item.salary_min,
            "salary max salary": item.salary_max,
            "currency": item.salary_currency,
            "salary period": item.salary_period,
            "city": item.city,
            "country": item.country,
            "remote_mode": item.remote_mode,
            "is_management": item.is_management,
            "is_research": item.is_research,
            "is_consulting": item.is_consulting,
            "is_operations": item.is_operations,
            "is_contractor": item.is_contractor,
            "source": item.source,
            "source_url": item.source_url or "",
            "error": item.error or "",
            # Hidden helper for HTML expand/collapse verification of normalization quality.
            "raw_title_original": item.title,
        }
        for item in output.items
    ]
    visible_columns = [
        "Title",
        "skills",
        "skill_categories",
        "seniority",
        "salary min",
        "salary max salary",
        "currency",
        "salary period",
        "city",
        "country",
        "remote_mode",
        "is_management",
        "is_research",
        "is_consulting",
        "is_operations",
        "is_contractor",
        "source",
        "source_url",
        "error",
    ]
    df = pd.DataFrame(rows)
    df_visible = df[[c for c in visible_columns if c in df.columns]]
    df_visible.to_csv(csv_path, index=False)
    _save_html_report(df, html_path)

    seniority_counts = Counter((item.seniority_level or "None") for item in output.items)
    skill_counts = Counter(skill for item in output.items for skill in item.skills)

    return RunSummary(
        output_json=json_path,
        output_csv=csv_path,
        output_html=html_path,
        total=output.total,
        success_count=output.success_count,
        fallback_count=output.fallback_count,
        top_seniority=seniority_counts.most_common(10),
        top_skills=skill_counts.most_common(10),
    )


def _save_html_report(df: pd.DataFrame, html_path: Path) -> None:
    # Keep a predictable visible column order for easier manual review.
    column_order = [
        "seniority",
        "Title",
        "skills",
        "skill_categories",
        "salary min",
        "salary max salary",
        "currency",
        "salary period",
        "city",
        "country",
        "remote_mode",
        "is_management",
        "is_research",
        "is_consulting",
        "is_operations",
        "is_contractor",
        "source",
        "source_url",
        "error",
    ]
    present_columns = [c for c in column_order if c in df.columns]
    report_df = df[present_columns + (["raw_title_original"] if "raw_title_original" in df.columns else [])].copy()
    report_df = report_df.where(pd.notna(report_df), None)

    records_json = json.dumps(report_df.to_dict(orient="records"), ensure_ascii=False)
    default_widths = {
        "Title": 420,
        "skills": 280,
        "skill_categories": 300,
        "source_url": 360,
        "error": 320,
        "source": 180,
        "seniority": 170,
        "salary min": 170,
        "salary max salary": 200,
        "currency": 140,
        "salary period": 170,
        "city": 220,
        "country": 180,
        "remote_mode": 180,
    }
    col_widths = [default_widths.get(col, 170) for col in present_columns]
    col_widths_json = json.dumps(col_widths)
    colgroup = "".join(f'<col style="width:{width}px" />' for width in col_widths)
    headers = "".join(
        (
            f'<th><div class="th-inner"><span>{col}</span>'
            f'<span class="col-resizer" data-index="{idx}" title="Drag to resize column"></span>'
            "</div></th>"
        )
        for idx, col in enumerate(present_columns)
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Job Structurizer Report</title>
  <style>
    :root {{
      --bg: #f6f8fb;
      --card: #ffffff;
      --text: #0f172a;
      --muted: #64748b;
      --line: #e2e8f0;
      --chip-true-bg: #dcfce7;
      --chip-true-fg: #166534;
      --chip-false-bg: #f1f5f9;
      --chip-false-fg: #334155;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px;
      background: var(--bg);
      color: var(--text);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif;
    }}
    .container {{ max-width: 1600px; margin: 0 auto; }}
    .header {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 18px 18px 12px;
      margin-bottom: 14px;
    }}
    h1 {{ margin: 0 0 8px; font-size: 34px; line-height: 1.1; }}
    .meta {{ color: var(--muted); font-size: 14px; display: flex; gap: 18px; flex-wrap: wrap; }}
    .controls, .advanced {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 14px;
      margin-bottom: 12px;
    }}
    .controls-row {{
      display: grid;
      grid-template-columns: minmax(220px, 2fr) repeat(4, minmax(150px, 1fr));
      gap: 10px;
      align-items: center;
    }}
    .controls-row > * {{ min-width: 0; }}
    input, select {{
      width: 100%;
      height: 38px;
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      background: #fff;
      color: var(--text);
    }}
    .btn {{
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      height: 38px;
      padding: 0 12px;
      background: #fff;
      cursor: pointer;
      color: #0f172a;
      font-weight: 600;
    }}
    .advanced summary {{
      cursor: pointer;
      color: #0f172a;
      font-weight: 600;
      margin-bottom: 8px;
    }}
    .filters-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
      gap: 8px;
      margin-top: 6px;
    }}
    .filters-grid label {{
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 12px;
      color: #334155;
    }}
    .table-wrap {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 14px;
      overflow: auto;
      max-height: 70vh;
    }}
    table {{ border-collapse: separate; border-spacing: 0; width: max-content; min-width: 2800px; }}
    th, td {{
      padding: 9px 10px;
      border-bottom: 1px solid #eef2f7;
      text-align: left;
      vertical-align: top;
      font-size: 13px;
      white-space: nowrap;
    }}
    th {{
      position: sticky;
      top: 0;
      z-index: 2;
      background: #f8fafc;
      color: #1e293b;
      font-weight: 700;
      text-transform: none;
    }}
    th .th-inner {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      min-width: 0;
    }}
    .col-resizer {{
      width: 8px;
      min-width: 8px;
      cursor: col-resize;
      user-select: none;
      align-self: stretch;
      border-right: 2px solid transparent;
      opacity: 0.6;
    }}
    .col-resizer:hover {{ border-right-color: #94a3b8; opacity: 1; }}
    .col-resizer.active {{ border-right-color: #334155; opacity: 1; }}
    td.title-cell, td.long {{
      white-space: normal;
      max-width: 640px;
      line-height: 1.35;
      word-break: break-word;
    }}
    .title-main {{
      font-weight: 600;
      margin-bottom: 4px;
    }}
    .title-raw details {{
      margin-top: 2px;
    }}
    .title-raw summary {{
      cursor: pointer;
      color: #475569;
      font-size: 12px;
      user-select: none;
    }}
    .title-raw .raw-value {{
      margin-top: 4px;
      color: #334155;
      font-size: 12px;
      line-height: 1.35;
    }}
    td.compact {{ max-width: 160px; overflow: hidden; text-overflow: ellipsis; }}
    tbody tr:hover {{ background: #f8fbff; }}
    .chip {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 48px;
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 999px;
    }}
    .chip-true {{ background: var(--chip-true-bg); color: var(--chip-true-fg); }}
    .chip-false {{ background: var(--chip-false-bg); color: var(--chip-false-fg); }}
    .muted {{ color: var(--muted); }}
    .pager {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-top: 10px;
      color: var(--muted);
      font-size: 13px;
    }}
    .pager .buttons {{ display: flex; gap: 8px; }}
    .badge {{
      display: inline-block;
      border: 1px solid #dbeafe;
      background: #eff6ff;
      color: #1d4ed8;
      border-radius: 999px;
      padding: 2px 8px;
      font-size: 11px;
      font-weight: 700;
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>Job Structurizer Report</h1>
      <div class="meta">
        <div><strong>Rows:</strong> <span id="rowCount"></span></div>
        <div><strong>Page:</strong> <span id="pageInfo"></span></div>
        <div><span class="badge">Interactive filters enabled</span></div>
      </div>
    </div>

    <div class="controls">
      <div class="controls-row">
        <input id="search" type="text" placeholder="Search all columns..." />
        <select id="seniorityFilter"><option value="">All seniority levels</option></select>
        <select id="remoteFilter"><option value="">All remote modes</option></select>
        <select id="pageSize"><option>20</option><option selected>50</option><option>100</option><option>200</option></select>
        <button id="clearFilters" class="btn" type="button">Clear filters</button>
      </div>
    </div>

    <details class="advanced">
      <summary>Advanced per-column filters</summary>
      <div id="columnFilters" class="filters-grid"></div>
    </details>

    <div class="table-wrap">
      <table id="resultsTable">
        <colgroup>{colgroup}</colgroup>
        <thead><tr>{headers}</tr></thead>
        <tbody></tbody>
      </table>
    </div>

    <div class="pager">
      <div>Filtered rows: <span id="filteredCount">0</span></div>
      <div class="buttons">
        <button id="prevPage" class="btn" type="button">Prev</button>
        <button id="nextPage" class="btn" type="button">Next</button>
      </div>
    </div>
  </div>

  <script>
    const data = {records_json};
    const columns = {json.dumps(present_columns)};
    const tbody = document.querySelector('#resultsTable tbody');
    const searchEl = document.getElementById('search');
    const seniorityEl = document.getElementById('seniorityFilter');
    const remoteEl = document.getElementById('remoteFilter');
    const pageSizeEl = document.getElementById('pageSize');
    const clearBtn = document.getElementById('clearFilters');
    const prevBtn = document.getElementById('prevPage');
    const nextBtn = document.getElementById('nextPage');
    const columnFiltersEl = document.getElementById('columnFilters');
    const rowCountEl = document.getElementById('rowCount');
    const filteredCountEl = document.getElementById('filteredCount');
    const pageInfoEl = document.getElementById('pageInfo');
    const tableEl = document.getElementById('resultsTable');
    const colEls = Array.from(tableEl.querySelectorAll('colgroup col'));
    const defaultColWidths = {col_widths_json};
    const columnFilters = {{}};

    let currentRows = data.slice();
    let page = 1;

    function esc(value) {{
      return String(value)
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;');
    }}

    function isEmptyLike(v) {{
      const s = String(v ?? '').trim().toLowerCase();
      return s === '' || s === 'none' || s === 'null' || s === 'nan' || s === 'n/a';
    }}

    function boolChip(value) {{
      const v = String(value).toLowerCase() === 'true';
      const cls = v ? 'chip chip-true' : 'chip chip-false';
      return '<span class=\"' + cls + '\">' + (v ? 'True' : 'False') + '</span>';
    }}

    function titleCell(titleValue, rawTitleValue) {{
      const hasTitle = !isEmptyLike(titleValue);
      const safeTitle = hasTitle ? esc(titleValue) : '<span class=\"muted\">-</span>';
      if (isEmptyLike(rawTitleValue)) {{
        return '<td class=\"title-cell\">' + safeTitle + '</td>';
      }}
      const safeRaw = esc(rawTitleValue);
      return (
        '<td class=\"title-cell\">' +
          '<div class=\"title-main\">' + safeTitle + '</div>' +
          '<div class=\"title-raw\">' +
            '<details>' +
              '<summary>Original title</summary>' +
              '<div class=\"raw-value\" title=\"' + safeRaw + '\">' + safeRaw + '</div>' +
            '</details>' +
          '</div>' +
        '</td>'
      );
    }}

    function renderRows(rows) {{
      const pageSize = Number(pageSizeEl.value || 50);
      const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
      page = Math.min(page, totalPages);
      const start = (page - 1) * pageSize;
      const end = start + pageSize;
      const pageRows = rows.slice(start, end);

      tbody.innerHTML = pageRows.map(function(row) {{
        const cells = columns.map(function(col) {{
          if (col === 'Title') {{
            return titleCell(row[col], row.raw_title_original);
          }}
          const val = row[col];
          const isBoolCol = String(col).startsWith('is_');
          if (typeof val === 'boolean' || isBoolCol) {{
            return '<td>' + boolChip(val) + '</td>';
          }}
          if (isEmptyLike(val)) {{
            return '<td><span class=\"muted\">-</span></td>';
          }}
          const safe = esc(val);
          const cls = (col === 'skills' || col === 'skill_categories' || col === 'source_url' || col === 'error') ? 'long' : 'compact';
          return '<td class=\"' + cls + '\" title=\"' + safe + '\">' + safe + '</td>';
        }}).join('');
        return '<tr>' + cells + '</tr>';
      }}).join('');

      rowCountEl.textContent = rows.length + ' / ' + data.length;
      filteredCountEl.textContent = String(rows.length);
      pageInfoEl.textContent = page + ' / ' + totalPages;
      prevBtn.disabled = page <= 1;
      nextBtn.disabled = page >= totalPages;
    }}

    function setColumnWidth(index, widthPx) {{
      if (!colEls[index]) return;
      const px = Math.max(120, Math.round(widthPx));
      colEls[index].style.width = px + 'px';
    }}

    function bindColumnResizers() {{
      const resizers = Array.from(tableEl.querySelectorAll('.col-resizer'));
      resizers.forEach(function(resizer) {{
        const index = Number(resizer.dataset.index || '-1');
        if (index < 0 || !colEls[index]) return;

        resizer.addEventListener('mousedown', function(ev) {{
          ev.preventDefault();
          const startX = ev.clientX;
          const startWidth = colEls[index].getBoundingClientRect().width || defaultColWidths[index] || 170;
          resizer.classList.add('active');

          function onMove(moveEv) {{
            const delta = moveEv.clientX - startX;
            setColumnWidth(index, startWidth + delta);
          }}

          function onUp() {{
            resizer.classList.remove('active');
            window.removeEventListener('mousemove', onMove);
            window.removeEventListener('mouseup', onUp);
          }}

          window.addEventListener('mousemove', onMove);
          window.addEventListener('mouseup', onUp);
        }});

        resizer.addEventListener('dblclick', function() {{
          setColumnWidth(index, defaultColWidths[index] || 170);
        }});
      }});
    }}

    function matchesFilter(row, col, filter) {{
      if (!filter) return true;
      const rowVal = String(row[col] ?? '');
      if (filter.type === 'select') {{
        return filter.value === '' || rowVal === filter.value;
      }}
      const needle = String(filter.value ?? '').trim().toLowerCase();
      return needle === '' || rowVal.toLowerCase().includes(needle);
    }}

    function applyFilters(resetPage = true) {{
      const q = searchEl.value.trim().toLowerCase();
      const level = seniorityEl.value;
      const remote = remoteEl.value;
      currentRows = data.filter(function(row) {{
        const rowText = columns.map(c => String(row[c] ?? '')).join(' ').toLowerCase();
        const qOk = q === '' || rowText.includes(q);
        const lOk = level === '' || String(row.seniority ?? '') === level;
        const rOk = remote === '' || String(row.remote_mode ?? '') === remote;
        const cOk = columns.every(function(col) {{
          return matchesFilter(row, col, columnFilters[col]);
        }});
        return qOk && lOk && rOk && cOk;
      }});
      if (resetPage) page = 1;
      renderRows(currentRows);
    }}

    function fillSelect(selectEl, values) {{
      values.forEach(function(v) {{
        const opt = document.createElement('option');
        opt.value = v;
        opt.textContent = v;
        selectEl.appendChild(opt);
      }});
    }}

    const levels = [...new Set(data.map(r => String(r.seniority ?? '')).filter(v => !isEmptyLike(v)))].sort();
    fillSelect(seniorityEl, levels);
    const remotes = [...new Set(data.map(r => String(r.remote_mode ?? '')).filter(v => !isEmptyLike(v)))].sort();
    fillSelect(remoteEl, remotes);

    function addColumnFilter(col) {{
      const values = [...new Set(data.map(r => String(r[col] ?? '')).filter(v => !isEmptyLike(v)))];
      const label = document.createElement('label');
      label.textContent = col;

      const looksBool = values.every(v => v === 'True' || v === 'False' || v === 'true' || v === 'false');
      const useSelect = looksBool || values.length <= 10;
      let control;

      if (useSelect) {{
        control = document.createElement('select');
        const anyOpt = document.createElement('option');
        anyOpt.value = '';
        anyOpt.textContent = 'Any';
        control.appendChild(anyOpt);
        fillSelect(control, values.sort());
        columnFilters[col] = {{ type: 'select', value: '' }};
        control.addEventListener('change', function(e) {{
          columnFilters[col].value = e.target.value;
          applyFilters();
        }});
      }} else {{
        control = document.createElement('input');
        control.type = 'text';
        control.placeholder = 'Contains...';
        columnFilters[col] = {{ type: 'text', value: '' }};
        control.addEventListener('input', function(e) {{
          columnFilters[col].value = e.target.value;
          applyFilters();
        }});
      }}

      label.appendChild(control);
      columnFiltersEl.appendChild(label);
    }}

    columns.forEach(addColumnFilter);

    searchEl.addEventListener('input', function() {{ applyFilters(); }});
    seniorityEl.addEventListener('change', function() {{ applyFilters(); }});
    remoteEl.addEventListener('change', function() {{ applyFilters(); }});
    pageSizeEl.addEventListener('change', function() {{ applyFilters(false); }});
    prevBtn.addEventListener('click', function() {{ if (page > 1) {{ page -= 1; renderRows(currentRows); }} }});
    nextBtn.addEventListener('click', function() {{ page += 1; renderRows(currentRows); }});
    clearBtn.addEventListener('click', function() {{
      searchEl.value = '';
      seniorityEl.value = '';
      remoteEl.value = '';
      pageSizeEl.value = '50';
      Object.keys(columnFilters).forEach(function(col) {{
        columnFilters[col].value = '';
      }});
      [...columnFiltersEl.querySelectorAll('input,select')].forEach(function(el) {{ el.value = ''; }});
      applyFilters();
    }});

    bindColumnResizers();
    applyFilters();
  </script>
</body>
</html>
"""

    html_path.write_text(html, encoding="utf-8")
