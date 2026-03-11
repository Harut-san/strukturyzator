from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

SeniorityLevel = Literal[
    "Intern",
    "Junior",
    "Mid-Level",
    "Senior",
    "Lead",
    "Staff",
    "Principal",
    "Manager",
    "Director",
    "Executive",
]

SkillName = Literal[
    # Programming Languages
    "Python",
    "R",
    "Java",
    "Scala",
    "C#",
    "C++",
    "JavaScript",
    "TypeScript",
    "SQL",
    "Go",
    "PHP",
    "Shell/Bash",
    "MATLAB",
    "Julia",
    "SAS",
    # ML/AI Libraries
    "PyTorch",
    "TensorFlow",
    "scikit-learn",
    "Keras",
    "XGBoost",
    "LightGBM",
    "CatBoost",
    "Hugging Face Transformers",
    "OpenAI API",
    "LangChain",
    "spaCy",
    "NLTK",
    "OpenCV",
    "JAX",
    "Pandas",
    "NumPy",
    # MLOps Platforms
    "MLflow",
    "Kubeflow",
    "Weights & Biases",
    "SageMaker",
    "Vertex AI",
    "Azure ML",
    "Ray",
    # Cloud Platforms
    "AWS",
    "Azure",
    "GCP",
    # Databases
    "PostgreSQL",
    "MySQL",
    "SQL Server",
    "Oracle",
    "MongoDB",
    "Cassandra",
    "Redis",
    "Neo4j",
    "Elasticsearch",
    "DynamoDB",
    "Cosmos DB",
    "ClickHouse",
    # Data Warehouses & Lakehouses
    "Snowflake",
    "Redshift",
    "BigQuery",
    "Azure Synapse",
    "Databricks",
    "Vertica",
    # Big Data Processing
    "Apache Spark",
    "PySpark",
    "Hadoop",
    "Apache Kafka",
    "Apache Flink",
    "Hive",
    "Presto/Trino",
    "Delta Lake",
    # Data Engineering & ETL
    "Apache Airflow",
    "DBT",
    "Talend",
    "Informatica",
    "SSIS",
    "Fivetran",
    "AWS Glue",
    "Azure Data Factory",
    "Google Dataflow",
    "Apache NiFi",
    # BI & Visualization
    "Tableau",
    "Power BI",
    "Looker",
    "Apache Superset",
    "Grafana",
    "D3.js",
    "Plotly",
    "Metabase",
    "QlikView/Qlik Sense",
    # DevOps, Infra & Version Control
    "Docker",
    "Kubernetes",
    "Terraform",
    "Ansible",
    "Jenkins",
    "GitLab CI",
    "GitHub Actions",
    "TeamCity",
    "Helm",
    "CloudFormation",
    "Prometheus",
    "Git",
    "GitHub",
    "GitLab",
    # Web Frameworks
    "React",
    "Angular",
    "Vue.js",
    "Spring Boot",
    ".NET",
    "Django",
    "Flask",
    "FastAPI",
    "Node.js",
    "Streamlit",
    # Messaging & Streaming
    "RabbitMQ",
    "Amazon Kinesis",
    "Amazon SQS",
    "Google Pub/Sub",
    # Other Tools
    "Jira",
    "Confluence",
    "Excel",
    "SSRS",
    "Great Expectations",
    "Collibra",
    # ML/AI Concepts
    "Machine Learning",
    "Deep Learning",
    "Natural Language Processing",
    "Computer Vision",
    "Generative AI",
    "Large Language Models",
    "Reinforcement Learning",
    "Recommendation Systems",
    "Time Series Analysis",
    "Anomaly Detection",
    "Transfer Learning",
    "Fine-Tuning",
    "RAG",
    "Embeddings",
    "Prompt Engineering",
    "Feature Engineering",
    # Data Engineering Concepts
    "Data Modeling",
    "ETL/ELT",
    "Data Governance",
    "Data Quality Management",
    "Data Warehousing",
    "Data Lake/Lakehouse",
    "Stream Processing",
    "Data Pipeline Design",
    "API Design",
    "Microservices Architecture",
    "Distributed Systems",
    # Analytics Concepts
    "Statistical Analysis",
    "A/B Testing",
    "Causal Inference",
    "Optimization",
    "Geospatial Analysis",
    # Methodologies
    "Agile",
    "Scrum",
    "Kanban",
    "TDD",
    "DevOps",
    "MLOps",
    "DataOps",
    "CI/CD",
    # Fallback
    "Other",
]

SkillCategory = Literal[
    "programming_language",
    "ml_ai_library",
    "mlops_platform",
    "cloud_platform",
    "database",
    "data_warehouse",
    "big_data_processing",
    "data_engineering_tool",
    "bi_visualization",
    "devops_infra",
    "web_framework",
    "messaging_streaming",
    "other_tool",
    "concept_ml_ai",
    "concept_data_engineering",
    "concept_analytics",
    "methodology",
    "other",
]

SalaryPeriod = Literal["hour", "month", "year"]
RemoteMode = Literal["onsite", "hybrid", "remote", "unknown"]

SKILL_CATEGORY_MAP: dict[str, SkillCategory] = {}

for _skill in [
    "Python",
    "R",
    "Java",
    "Scala",
    "C#",
    "C++",
    "JavaScript",
    "TypeScript",
    "SQL",
    "Go",
    "PHP",
    "Shell/Bash",
    "MATLAB",
    "Julia",
    "SAS",
]:
    SKILL_CATEGORY_MAP[_skill] = "programming_language"

for _skill in [
    "PyTorch",
    "TensorFlow",
    "scikit-learn",
    "Keras",
    "XGBoost",
    "LightGBM",
    "CatBoost",
    "Hugging Face Transformers",
    "OpenAI API",
    "LangChain",
    "spaCy",
    "NLTK",
    "OpenCV",
    "JAX",
    "Pandas",
    "NumPy",
]:
    SKILL_CATEGORY_MAP[_skill] = "ml_ai_library"

for _skill in [
    "MLflow",
    "Kubeflow",
    "Weights & Biases",
    "SageMaker",
    "Vertex AI",
    "Azure ML",
    "Ray",
]:
    SKILL_CATEGORY_MAP[_skill] = "mlops_platform"

for _skill in ["AWS", "Azure", "GCP"]:
    SKILL_CATEGORY_MAP[_skill] = "cloud_platform"

for _skill in [
    "PostgreSQL",
    "MySQL",
    "SQL Server",
    "Oracle",
    "MongoDB",
    "Cassandra",
    "Redis",
    "Neo4j",
    "Elasticsearch",
    "DynamoDB",
    "Cosmos DB",
    "ClickHouse",
]:
    SKILL_CATEGORY_MAP[_skill] = "database"

for _skill in [
    "Snowflake",
    "Redshift",
    "BigQuery",
    "Azure Synapse",
    "Databricks",
    "Vertica",
]:
    SKILL_CATEGORY_MAP[_skill] = "data_warehouse"

for _skill in [
    "Apache Spark",
    "PySpark",
    "Hadoop",
    "Apache Kafka",
    "Apache Flink",
    "Hive",
    "Presto/Trino",
    "Delta Lake",
]:
    SKILL_CATEGORY_MAP[_skill] = "big_data_processing"

for _skill in [
    "Apache Airflow",
    "DBT",
    "Talend",
    "Informatica",
    "SSIS",
    "Fivetran",
    "AWS Glue",
    "Azure Data Factory",
    "Google Dataflow",
    "Apache NiFi",
]:
    SKILL_CATEGORY_MAP[_skill] = "data_engineering_tool"

for _skill in [
    "Tableau",
    "Power BI",
    "Looker",
    "Apache Superset",
    "Grafana",
    "D3.js",
    "Plotly",
    "Metabase",
    "QlikView/Qlik Sense",
]:
    SKILL_CATEGORY_MAP[_skill] = "bi_visualization"

for _skill in [
    "Docker",
    "Kubernetes",
    "Terraform",
    "Ansible",
    "Jenkins",
    "GitLab CI",
    "GitHub Actions",
    "TeamCity",
    "Helm",
    "CloudFormation",
    "Prometheus",
    "Git",
    "GitHub",
    "GitLab",
]:
    SKILL_CATEGORY_MAP[_skill] = "devops_infra"

for _skill in [
    "React",
    "Angular",
    "Vue.js",
    "Spring Boot",
    ".NET",
    "Django",
    "Flask",
    "FastAPI",
    "Node.js",
    "Streamlit",
]:
    SKILL_CATEGORY_MAP[_skill] = "web_framework"

for _skill in ["RabbitMQ", "Amazon Kinesis", "Amazon SQS", "Google Pub/Sub"]:
    SKILL_CATEGORY_MAP[_skill] = "messaging_streaming"

for _skill in ["Jira", "Confluence", "Excel", "SSRS", "Great Expectations", "Collibra"]:
    SKILL_CATEGORY_MAP[_skill] = "other_tool"

for _skill in [
    "Machine Learning",
    "Deep Learning",
    "Natural Language Processing",
    "Computer Vision",
    "Generative AI",
    "Large Language Models",
    "Reinforcement Learning",
    "Recommendation Systems",
    "Time Series Analysis",
    "Anomaly Detection",
    "Transfer Learning",
    "Fine-Tuning",
    "RAG",
    "Embeddings",
    "Prompt Engineering",
    "Feature Engineering",
]:
    SKILL_CATEGORY_MAP[_skill] = "concept_ml_ai"

for _skill in [
    "Data Modeling",
    "ETL/ELT",
    "Data Governance",
    "Data Quality Management",
    "Data Warehousing",
    "Data Lake/Lakehouse",
    "Stream Processing",
    "Data Pipeline Design",
    "API Design",
    "Microservices Architecture",
    "Distributed Systems",
]:
    SKILL_CATEGORY_MAP[_skill] = "concept_data_engineering"

for _skill in ["Statistical Analysis", "A/B Testing", "Causal Inference", "Optimization", "Geospatial Analysis"]:
    SKILL_CATEGORY_MAP[_skill] = "concept_analytics"

for _skill in ["Agile", "Scrum", "Kanban", "TDD", "DevOps", "MLOps", "DataOps", "CI/CD"]:
    SKILL_CATEGORY_MAP[_skill] = "methodology"

SKILL_CATEGORY_MAP["Other"] = "other"

SKILL_NAME_CANONICAL = {name.lower(): name for name in SKILL_CATEGORY_MAP.keys()}


class InputJob(BaseModel):
    raw_title: str = ""
    raw_description: str = ""
    source: str = ""
    source_url: str | None = None

    @field_validator("raw_title", "raw_description", mode="before")
    @classmethod
    def _ensure_str(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()


class LLMJobExtraction(BaseModel):
    raw_title: str = Field(default="")
    normalized_title: str = Field(default="")
    seniority_level: str | None = Field(default=None)
    is_management: bool = Field(default=False)
    is_research: bool = Field(default=False)
    is_consulting: bool = Field(default=False)
    is_operations: bool = Field(default=False)
    is_contractor: bool = Field(default=False)
    salary_min: float | None = Field(default=None)
    salary_max: float | None = Field(default=None)
    salary_currency: str | None = Field(default=None)
    salary_period: str | None = Field(default=None)
    city: str | None = Field(default=None)
    country: str | None = Field(default=None)
    remote_mode: str | None = Field(default="unknown")
    skills: list[str] = Field(default_factory=list)


class JobStructured(BaseModel):
    title: str
    seniority_level: SeniorityLevel | None
    normalized_title: str
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: SalaryPeriod | None
    city: str | None
    country: str | None
    remote_mode: RemoteMode
    is_management: bool
    is_research: bool
    is_consulting: bool
    is_operations: bool
    is_contractor: bool
    skills: list[SkillName]
    skill_categories: list[SkillCategory]
    source: str = ""
    source_url: str | None = None
    error: str | None = None


class BatchOutput(BaseModel):
    source: str
    model: str
    total: int
    success_count: int
    fallback_count: int
    items: list[JobStructured]


def normalize_skill_name(skill: str) -> SkillName:
    if not skill:
        return "Other"
    canonical = SKILL_NAME_CANONICAL.get(skill.strip().lower())
    if canonical:
        return canonical  # type: ignore[return-value]
    return "Other"


def map_skill_to_category(skill: SkillName) -> SkillCategory:
    return SKILL_CATEGORY_MAP.get(skill, "other")


def normalize_seniority_level(value: str | None) -> SeniorityLevel | None:
    lowered = (value or "").strip().lower()
    if not lowered:
        return None
    exact_map = {
        "intern": "Intern",
        "junior": "Junior",
        "mid": "Mid-Level",
        "mid-level": "Mid-Level",
        "senior": "Senior",
        "lead": "Lead",
        "staff": "Staff",
        "principal": "Principal",
        "manager": "Manager",
        "director": "Director",
        "executive": "Executive",
    }
    if lowered in exact_map:
        return exact_map[lowered]  # type: ignore[return-value]

    if any(k in lowered for k in ["vp", "chief", "c-level", "executive", "president"]):
        return "Executive"
    if any(k in lowered for k in ["director", "head"]):
        return "Director"
    if "manager" in lowered:
        return "Manager"
    if "principal" in lowered:
        return "Principal"
    if "staff" in lowered:
        return "Staff"
    if "lead" in lowered:
        return "Lead"
    if any(k in lowered for k in ["senior", "sr"]):
        return "Senior"
    if "mid" in lowered:
        return "Mid-Level"
    if any(k in lowered for k in ["junior", "jr", "associate", "entry"]):
        return "Junior"
    if any(k in lowered for k in ["intern", "trainee", "student"]):
        return "Intern"
    return None


def normalize_salary_value(value: float | int | str | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def normalize_currency(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip().upper()
    if not text:
        return None
    return text


def normalize_salary_period(value: str | None) -> SalaryPeriod | None:
    lowered = (value or "").strip().lower()
    if not lowered:
        return None
    if lowered in {"hour", "hourly", "hr", "/h", "per hour"}:
        return "hour"
    if lowered in {"month", "monthly", "/m", "per month"}:
        return "month"
    if lowered in {"year", "yearly", "annual", "/y", "per year"}:
        return "year"
    return None


def normalize_remote_mode(value: str | None) -> RemoteMode:
    lowered = (value or "").strip().lower()
    if lowered in {"onsite", "on-site", "office"}:
        return "onsite"
    if lowered in {"hybrid"}:
        return "hybrid"
    if lowered in {"remote", "fully-remote", "work from home", "wfh"}:
        return "remote"
    return "unknown"


def normalize_location_text(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None
