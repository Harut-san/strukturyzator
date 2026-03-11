import pandas as pd
from src.pipeline import save_batch, structure_jobs
from src.schema import InputJob, LLMJobExtraction


class FakeLLM:
    def __init__(self, model: str):
        self.model = model

    def extract(self, raw_title: str, raw_description: str = "") -> LLMJobExtraction:
        return LLMJobExtraction(
            raw_title=raw_title,
            normalized_title="Data Engineer",
            seniority_level="Senior",
            salary_min=150000,
            salary_max=120000,
            salary_currency="usd",
            salary_period="yearly",
            city="Warsaw",
            country="Poland",
            remote_mode="hybrid",
            is_management=False,
            is_research=False,
            is_consulting=False,
            is_operations=False,
            is_contractor=False,
            skills=["Python", "AWS", "Unknown Skill"],
        )


def test_pipeline_with_mock_llm(monkeypatch):
    monkeypatch.setattr("src.pipeline.LLMClient", FakeLLM)

    rows = [
        InputJob(raw_title="Senior Data Engineer", raw_description="Python AWS", source="test"),
        InputJob(raw_title="Data Analyst", raw_description="SQL Tableau", source="test"),
    ]

    batch = structure_jobs(rows, model="gpt-4.1-mini", show_progress=False)

    assert batch.total == 2
    assert batch.success_count == 2
    assert batch.fallback_count == 0
    assert batch.items[0].seniority_level == "Senior"
    assert batch.items[0].salary_min == 120000.0
    assert batch.items[0].salary_max == 150000.0
    assert batch.items[0].salary_currency == "USD"
    assert batch.items[0].salary_period == "year"
    assert batch.items[0].city == "Warsaw"
    assert batch.items[0].country == "Poland"
    assert batch.items[0].remote_mode == "hybrid"
    assert "Python" in batch.items[0].skills
    assert "other" not in batch.items[0].skill_categories


def test_save_batch_writes_html(tmp_path, monkeypatch):
    monkeypatch.setattr("src.pipeline.LLMClient", FakeLLM)
    rows = [InputJob(raw_title="Senior Data Engineer", raw_description="Python AWS", source="test")]
    batch = structure_jobs(rows, model="gpt-4.1-mini", show_progress=False)
    summary = save_batch(batch, output_dir=str(tmp_path))

    assert summary.output_json.exists()
    assert summary.output_csv.exists()
    assert summary.output_html.exists()

    expected_columns = [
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
    csv_df = pd.read_csv(summary.output_csv)
    assert list(csv_df.columns) == expected_columns

    html = summary.output_html.read_text(encoding="utf-8")
    assert "Job Structurizer Report" in html
    assert "id=\"search\"" in html
    assert "<th>Title</th>" in html
    assert "<th>seniority</th>" in html
    assert "<th>salary min</th>" in html
    assert "<th>salary max salary</th>" in html
    assert "Original title" in html
    assert "Senior Data Engineer" in html
    assert "seniority_level" not in html
    assert "normalized_title" not in html
    assert "salary_currency" not in html
    assert "remoteFilter" in html
