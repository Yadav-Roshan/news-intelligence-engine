# NewsShorts — Strategic Intelligence Engine

![NewsShorts](https://img.shields.io/badge/Status-Phase%201%20Live-success)
![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)

A "Zero-Noise" Business Intelligence Aggregator built specifically for Indian consultancies. It monitors 18+ high-signal data sources, filters out irrelevant news, enforces strict quantitative data extraction via LLM, and orchestrates daily personalized briefings.

## 🏗️ Technical System Architecture

```mermaid
flowchart TB
    subgraph Schedule["Cron/Execution Layer (scheduler.py / main.py)"]
        Cron[Schedule Loop]
        CLI[Main CLI args]
    end

    subgraph Ingestion["Ingestion Layer (src.ingestion)"]
        Sources_RSS[feedparser: Direct RSS]
        Sources_HTTP[httpx + bs4: Target Scrapers]
        Dedup[DeduplicationEngine: SHA-256 + RapidFuzz 70% threshold]
        RegEx[prefilter.py: Regex Pattern Tagging]
    end

    subgraph Extraction["LLM Extraction Layer (src.extraction)"]
        Batcher[extractor.py: Batch Orchestrator]
        HttpOpenR[httpx POST: api/v1/chat/completions]
        Pydantic[schemas.py: Pydantic v2 Validate]
        Prompts[prompts.py: System Constraints]
    end
    
    subgraph Storage["Storage Layer (src.storage)"]
        SQLite[(SQLite: intelligence.db)]
        JSONL[(JSONLines Archival)]
    end

    subgraph Comm["Notification Layer (src.notification)"]
        Jinja[Jinja2 HTML Templating]
        SMTP[smtplib: Gmail port 587]
    end

    Cron -->|Triggers| Ingestion
    CLI -->|Manual Trigger| Ingestion

    Sources_RSS --> Dedup
    Sources_HTTP --> Dedup
    Dedup --> RegEx
    RegEx -->|Passes valid dicts| Batcher
    
    Batcher -->|Formats strict prompt| HttpOpenR
    Prompts -->|Injected Schema| HttpOpenR
    HttpOpenR -->|LLM JSON Array| Pydantic
    
    Pydantic -->|Valid Objects| Storage
    Storage --> SQLite
    Storage --> JSONL
    
    SQLite -->|Indexed DB Query| Jinja
    Jinja --> SMTP
```

---

## 🚀 Phase 1 Engineering Specs

We have completely laid down the **Phase 1** infrastructure mapping the end-to-end ingestion, filtering, deterministic extraction, and notification paths.

### 1. Ingestion Pipelines (`src.ingestion.sources`)
*   **RSS Parser (feedparser):** Non-blocking extraction of 10 official regulatory feeds alongside 8 parametrically injected Google News Boolean exact-match queries.
*   **Web Scrapers (BeautifulSoup4 + httpx):** Targeted DOM parsing of SEBI frameworks utilizing standardized User-Agent profiling and explicit rate-limiting logic.

### 2. Heuristic Filter & Deduplication (`src.ingestion.dedup` & `prefilter.py`)
*   **Dual-Layer Hash/Fuzz Engine:** Validates data against a rolling 72-hour `sqlite` lookup table. Level 1 strictly compares absolute `SHA-256` headline matches. Level 2 evaluates Levenshtein token sort ratios via `rapidfuzz` catching >70% similarity vectors on paraphrased network drops.
*   **Computational Prefilter:** A pre-LLM zero-token regex parsing filter. Articles must statically match quantitative boundary qualifiers (`\d+\.?\d*\s*crore`) or hardcoded regulatory dictionaries, explicitly failing out entertainment/social static noise.

### 3. OpenRouter Abstraction & Validation (`src.extraction`)
*   **Model Agnosticism:** Communicates securely with OpenRouter's OpenAI-compatible HTTP interface using chunked payload batches (`LLM_BATCH_SIZE=5`). Defaults strictly to the `qwen/qwen3.6-plus:free` model environment.
*   **Pydantic Enforcement Engine:** Strict validation schema (`src.schemas`). JSON payloads mapped from LLM boundaries are cast against immutable classes tracking `IntelligenceBrief`. Type violations automatically trigger schema crashes protecting downstream data integrity.

### 4. Storage Topography (`src.storage.database`)
*   **Primary DB (SQLite):** Fast retrieval instances structured via `INSERT OR IGNORE`. Queries are highly indexed across `(extraction_date, urgency_score DESC, impact_vector)` drastically speeding up per-user distribution aggregation operations.
*   **Flat Archival (JSONLines):** Appends 1-to-1 data structure dumps mapping back to `.jsonl` schemas per operative date (`data/briefs/YYYY-MM-DD.jsonl`) acting as a portable unmutated fallback cache.

### 5. Configs & Jinja Injection (`src.notification.email`)
*   **Profile Handling:** Orchestrates user distributions via `user_profiles.json` injecting granular filtering loops across nested variables filtering unmapped `impact_vectors`.
*   **Templating & SMTP:** Leverages Jinja2 for responsive DOM encapsulation mapping structured tables. Distributes purely via built-in `smtplib` executing against standard `STARTTLS` port 587 connections on remote domains.

---

## 🛠 Project Structure

```text
news-shorts/
├── pyproject.toml               # Project metadata & dependencies (managed by uv)
├── src/
│   ├── ingestion/               # RSS, scraping, dedup, and tagging
│   ├── extraction/              # OpenRouter API communication
│   ├── storage/                 # JSONL logs + SQLite
│   ├── notification/            # Email rendering & dispatch
│   ├── schemas.py               # Pydantic v2 schemas
│   ├── prompts.py               # SENTINEL instructions
│   ├── pipeline.py              # End-to-end orchestration
│   ├── config.py                # Environment configuration using pydantic-settings
│   └── scheduler.py             # Internal CRON loop
├── templates/                   # Jinja2 (.html) styles and UI design
├── tests/                       # Unit tests
├── main.py                      # Application Entry / CLI
├── user_profiles.json           # Consultant profiles & configurations
└── data/                        # Working directory for JSONL + SQLite
```

## ⚙️ Getting Started

1.  **System Requirements**: Python 3.11+, and [uv](https://docs.astral.sh/uv/) installed.
2.  **Environment Setup**:
    ```bash
    cp .env.example .env
    # Add your OPENROUTER_API_KEY and Gmail credentials to .env
    ```
3.  **Dependency Installation**:
    ```bash
    uv sync
    ```
4.  **Running the System**:

    *   To ingest, extract, and generate one full pipeline sequence explicitly:
        ```bash
        uv run python main.py run
        ```
    *   To start the scheduled loop (Ingests every 4 hrs, Briefs dispatched at 6:30 AM):
        ```bash
        uv run python main.py schedule
        ```
    *   For testing local output visuals via your browser to `data/preview.html`:
        ```bash
        uv run python main.py preview
        ```
