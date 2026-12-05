"""Generate AI_Forward_Deployed_Engineer_90_Day_Roadmap.xlsx (planner, no video links)."""
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

OUT = Path.home() / "Downloads" / "AI_Forward_Deployed_Engineer_90_Day_Roadmap.xlsx"

NAVY, TEAL, LIGHT, GREY = "1F3864", "2E75B6", "DDEBF7", "F2F2F2"
HDR_FONT = Font(bold=True, color="FFFFFF")
HDR_FILL = PatternFill("solid", fgColor=NAVY)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
STATUS = ["Not Started", "In Progress", "Completed", "Blocked", "Skipped"]

PHASES = [
    (1, 14, "P1 - Python Foundations"),
    (15, 30, "P2 - AI & LLM Engineering"),
    (31, 45, "P3 - RAG & Vector Databases"),
    (46, 60, "P4 - Agents & Enterprise Integration"),
    (61, 70, "P5 - AI Application Security"),
    (71, 90, "P6 - Deployment & FDE Skills"),
]

# day: (topic, what to learn, C#/.NET comparison, exercise, hours, expected output)
DAYS = {
    1: ("Setup: Python, VS Code, venv, pip",
        "Install Python 3.12+, VS Code Python + Pylance extensions, REPL, run a .py file, create/activate a venv, pip install, requirements.txt, PEP 8 basics.",
        "venv ~ per-project NuGet restore folder; pip ~ NuGet; requirements.txt ~ PackageReference list; python file.py ~ dotnet run (no compile step).",
        "Create repo 'fde-90-days', venv, install 'rich', print a formatted table of 5 skills you already have. Commit README.",
        1.5, "Working venv, first script and first commit"),
    2: ("Variables, data types, strings, numbers, booleans",
        "Dynamic typing, int/float/Decimal, str methods, f-strings, slicing, None, bool truthiness, immutability of str, type(), isinstance().",
        "No 'var'/'int' declarations; f'{x}' ~ $\"{x}\"; None ~ null; int has arbitrary precision (no overflow); slicing has no C# equivalent except ranges [1..3].",
        "Write a salary/tax calculator using Decimal; parse user input strings; format output with f-strings.",
        1.5, "calc.py with input parsing and formatted output"),
    3: ("Conditions and loops",
        "if/elif/else, match-case, for over iterables, range, enumerate, zip, while, break/continue, for-else, truthy/falsy values.",
        "No braces - indentation is syntax; 'for x in items' ~ foreach; match ~ switch expression; 'and/or/not' instead of &&/||/!.",
        "FizzBuzz variants + log-level classifier reading lines from a list with enumerate and match-case.",
        1.5, "loops.py with 3 small programs"),
    4: ("Functions and parameters",
        "def, return, default/keyword args, *args/**kwargs, keyword-only args, scope (LEGB), first-class functions, lambda, docstrings.",
        "*args ~ params object[]; keyword args ~ named arguments; lambda ~ Func<> lambda; functions are objects (pass like delegates).",
        "Build a small utility module: retry(fn, attempts), slugify(text), chunk(list, size). Call with keyword args.",
        1.5, "utils.py with 5 reusable functions"),
    5: ("Lists, tuples, sets, dictionaries",
        "Create/modify lists, tuple unpacking, set operations, dict CRUD, .get(), iteration over items(), sorting with key=, copy vs reference.",
        "list ~ List<T>; dict ~ Dictionary<K,V>; set ~ HashSet<T>; tuple ~ ValueTuple; sorted(key=...) ~ OrderBy.",
        "Load an in-memory list of 20 employee dicts; group by department, find unique skills (set), top 3 by salary.",
        1.5, "collections.py with grouping report"),
    6: ("Comprehensions, generators, lambdas",
        "List/dict/set comprehensions, generator expressions, yield, itertools basics, any/all, map/filter vs comprehensions.",
        "Comprehensions ~ LINQ Select/Where; yield ~ C# yield return; generators ~ lazy IEnumerable<T>.",
        "Rewrite Day 5 report using comprehensions; write a generator that reads a large log lazily.",
        1.5, "Refactored report + log generator"),
    8: ("Classes and objects",
        "class, __init__, self, instance vs class attributes, @property, __str__/__repr__/__eq__, @dataclass, @classmethod/@staticmethod.",
        "self ~ explicit 'this'; @dataclass ~ record; @property ~ C# property; no access modifiers (_name is convention only).",
        "Model Employee and Department as dataclasses with validation in __post_init__ and a computed property.",
        1.5, "models.py with dataclasses"),
    9: ("Inheritance, abstraction and modules",
        "Inheritance, super(), ABC/abstractmethod, typing.Protocol, composition, modules and packages, __init__.py, imports, __name__ == '__main__'.",
        "ABC ~ abstract class; Protocol ~ interface (structural typing); package ~ namespace/project; __main__ guard ~ Main entry point.",
        "Create a 'notifier' package: abstract Notifier with EmailNotifier/ConsoleNotifier; import from a main.py.",
        1.5, "Package with 3 modules and an entry point"),
    10: ("Exceptions, context managers, files, logging",
        "try/except/else/finally, raise, custom exceptions, 'with' statement, pathlib, reading/writing text and CSV, logging module.",
        "except ~ catch; 'with' ~ using; custom exception ~ derive from Exception; logging ~ ILogger.",
        "Read a CSV of tickets, handle bad rows with custom exceptions, log errors to a file, write a clean CSV.",
        1.5, "ticket_cleaner.py + log file"),
    11: ("JSON, type hints, Pydantic - Mini project",
        "json load/dump, type hints (list[str], Optional, Union), mypy, Pydantic models and validation. MINI PROJECT: read JSON records, validate, process and produce a report.",
        "Type hints ~ static types but NOT enforced at runtime; Pydantic ~ DataAnnotations + System.Text.Json deserialization.",
        "Mini project: orders.json -> Pydantic validation -> invalid records list -> summary report (totals by customer) to report.md. Add 3 pytest tests.",
        2.0, "json_report/ mini project with tests passing"),
    12: ("Async/await and HTTP requests",
        "asyncio event loop, async def/await, asyncio.gather, requests (sync) vs httpx (async), timeouts, status codes, JSON responses.",
        "async/await ~ C# async/await but single-threaded event loop; asyncio.gather ~ Task.WhenAll; httpx ~ HttpClient.",
        "Call a public JSON API (e.g. jsonplaceholder) sync and async for 20 resources; compare elapsed time.",
        1.5, "http_demo.py with timing comparison"),
    13: ("FastAPI REST API",
        "FastAPI app, path/query params, Pydantic request/response models, status codes, dependency injection, Swagger UI, uvicorn, TestClient.",
        "FastAPI ~ ASP.NET Core Minimal APIs; Depends() ~ DI; Pydantic models ~ DTOs; /docs ~ Swashbuckle.",
        "Expose the Day 11 report via API: POST /orders/validate, GET /reports/summary. Add TestClient tests.",
        2.0, "Running FastAPI service with Swagger and tests"),
    15: ("AI and LLM fundamentals",
        "What an LLM is, transformers at a high level, training vs inference, temperature, top_p, model families, open vs hosted models, limitations.",
        "LLM call ~ a non-deterministic remote dependency: treat like an unreliable external service with contracts and validation.",
        "Write a one-page note: 5 enterprise problems where LLMs help and 5 where they should NOT be used.",
        1.0, "llm_fundamentals.md in repo"),
    16: ("Tokens and context windows",
        "Tokenization, token counting with tiktoken, context window limits, input vs output tokens, cost estimation, truncation strategies.",
        "Context window ~ a hard buffer size; token budget ~ payload size limits on an API gateway.",
        "Script that counts tokens for a document and estimates cost for 3 models; truncate to a token budget.",
        1.5, "token_tools.py"),
    17: ("Prompt engineering I",
        "System/user/assistant roles, clear instructions, delimiters, few-shot examples, step-by-step reasoning requests, output format instructions.",
        "Prompts ~ an API contract written in natural language; version them like code.",
        "Create 3 prompts (summarize, classify ticket, extract fields) and test each with 5 inputs.",
        1.5, "prompts/ folder with test results"),
    18: ("Prompt engineering II - templates and versioning",
        "Prompt templates, variables, prompt versioning, prompt regression tests, temperature effects, refusals and guardrail instructions.",
        "Prompt templates ~ Razor/string templates; prompt tests ~ snapshot/approval tests.",
        "Build a PromptTemplate loader from YAML with version ids; add regression tests comparing outputs to expectations.",
        1.5, "Versioned prompt library"),
    19: ("Ollama and local models",
        "Run Ollama, pull Qwen3/Llama models, REST API (/api/chat), ollama Python library, model size vs quality vs speed, GPU/CPU trade-offs.",
        "Same as your earlier .NET experiments; now call the same endpoints from Python.",
        "Python client for Ollama chat with streaming output; compare 2 models on the same 5 prompts.",
        1.5, "ollama_client.py + comparison table"),
    20: ("OpenAI API integration",
        "openai Python SDK, API keys via environment variables, chat/responses calls, parameters, usage and token reporting, rate limits.",
        "Environment variables / .env ~ User Secrets; SDK client ~ typed HttpClient.",
        "Same tasks as Day 19 using the OpenAI SDK; log tokens and latency per call. Never commit keys.",
        1.5, "openai_client.py with usage logging"),
    22: ("Structured outputs",
        "JSON mode, JSON schema / structured outputs, Pydantic parsing, validation failures, repair/retry loops.",
        "Like deserializing into a strongly-typed DTO and failing fast on schema violations.",
        "Extract invoice fields (vendor, date, total, line items) into a Pydantic model from 10 sample texts.",
        1.5, "extractor.py with validation report"),
    23: ("Model abstraction layer",
        "Protocol-based LLM interface, provider adapters (Ollama, OpenAI), configuration-driven selection, dependency injection.",
        "Protocol ~ ILlmClient interface; factory ~ DI registration by configuration (IOptions).",
        "Create LLMClient Protocol + 2 adapters + a fake client for tests; switch via settings.",
        1.5, "llm/ package with adapters and fake"),
    24: ("FastAPI integration of LLM features",
        "Expose /summarize, /classify, /extract endpoints; async endpoints; DI of the LLM client; request/response models.",
        "Same pattern as controllers with injected services.",
        "Build the AI service API using the abstraction from Day 23.",
        2.0, "AI service with 3 endpoints"),
    25: ("Streaming responses",
        "Streaming tokens, Server-Sent Events, StreamingResponse in FastAPI, async generators, client-side consumption.",
        "Async generator ~ IAsyncEnumerable<T>; SSE ~ ASP.NET Core streaming responses.",
        "Add /chat/stream endpoint; consume it from a small Python client.",
        1.5, "Streaming endpoint working"),
    26: ("Error handling, retries and timeouts",
        "Timeouts, retry with exponential backoff (tenacity), idempotency, circuit breaker idea, fallback models, error mapping to HTTP codes.",
        "tenacity ~ Polly; exception handlers ~ ASP.NET Core exception middleware.",
        "Wrap LLM calls with timeouts + retries; simulate failures with the fake client; return clean error responses.",
        1.5, "Resilient LLM layer with tests"),
    27: ("Hallucination and reliability",
        "Why models hallucinate, grounding, constrained outputs, validation, self-check prompts, 'I don't know' behaviour, confidence signals.",
        "Treat model output as untrusted input - validate like user input.",
        "Create 20 tricky questions; measure hallucination rate before/after grounding instructions and validation.",
        1.5, "reliability_report.md"),
    29: ("AI service: config, logging, tests",
        "pydantic-settings, structured JSON logging, correlation IDs, pytest with mocked LLM, coverage.",
        "pydantic-settings ~ IOptions + appsettings; correlation ID ~ Activity/TraceId.",
        "Add settings, JSON logs and >= 15 tests to the AI service.",
        2.0, "Tested, configurable AI service"),
    30: ("AI service: finish and review",
        "README, API examples (.http file), architecture sketch, known limitations. Phase 2 review.",
        "Same documentation standards as an enterprise service handover.",
        "Finalize the Python AI REST service and record a 3-minute demo.",
        2.0, "Phase 2 project tagged v0.2"),
    31: ("RAG architecture - Project 1 kickoff",
        "Ingest -> chunk -> embed -> store -> retrieve -> rerank -> generate -> cite. RAG vs fine-tuning. Project 1 scope and repo setup.",
        "RAG ~ search service + templated generation; similar to an indexed query layer in front of a reporting engine.",
        "Create Project 1 repo, folder structure, architecture diagram v1 and a backlog from the Project 1 sheet.",
        1.5, "P1 repo + diagram v1"),
    32: ("Document ingestion: PDF and DOCX",
        "pypdf / PyMuPDF, python-docx, metadata (title, page, section), file upload in FastAPI, file type/size validation.",
        "UploadFile ~ IFormFile; validate content type and size like any upload endpoint.",
        "POST /documents uploads PDF/DOCX, extracts text per page/section, stores raw text + metadata.",
        2.0, "Ingestion endpoint working on 5 sample docs"),
    33: ("Chunking strategies",
        "Fixed-size, recursive, structure-aware (headings), semantic chunking; overlap; chunk size vs retrieval quality.",
        "Comparable to choosing page size / index granularity in a search system.",
        "Implement 2 chunkers; compare chunk counts and sample quality on the same documents.",
        1.5, "chunking.py + comparison notes"),
    34: ("Embeddings",
        "Embedding models (local via Ollama/sentence-transformers, hosted via OpenAI), vector dimensions, cosine similarity, normalization, batching.",
        "Embedding = fixed-length float[] representing meaning; similarity = dot product.",
        "Embed 200 chunks; implement cosine similarity search in pure Python/NumPy.",
        1.5, "embeddings.py + in-memory search"),
    36: ("PostgreSQL with Python",
        "Run Postgres in Docker, psycopg 3, connection pooling, parameterized queries, transactions, schema migrations basics.",
        "psycopg ~ Npgsql/ADO.NET; parameterized queries exactly as in SqlCommand.",
        "Create documents/chunks tables; insert extracted docs with parameterized queries.",
        1.5, "Postgres schema + data access layer"),
    37: ("pgvector",
        "vector column type, inserting embeddings, distance operators, HNSW/IVFFlat indexes, filtering with WHERE.",
        "A new column type plus index - same DB design thinking you already have.",
        "Store embeddings in pgvector; top-k similarity query with metadata filters.",
        1.5, "Vector search in Postgres"),
    38: ("Semantic and hybrid search",
        "Semantic vs keyword search, Postgres full-text search, hybrid scoring, reciprocal rank fusion.",
        "Similar to combining SQL full-text search with ranking logic.",
        "Implement hybrid search (tsvector + vector) with RRF; compare against vector-only.",
        1.5, "Hybrid retrieval function"),
    39: ("Retrieval tuning and reranking",
        "top-k, MMR diversity, cross-encoder rerankers, latency vs quality trade-offs.",
        "Two-stage retrieval ~ cheap filter then expensive scoring.",
        "Add a cross-encoder reranker; measure hit rate on 20 questions before/after.",
        1.5, "Reranking step + metrics"),
    40: ("Answer generation with citations",
        "Grounded prompts, citation format (doc, page, chunk id), refusing when context is insufficient, answer validation.",
        "Like returning a result with an audit trail of source records.",
        "POST /ask returns answer + citations list; reject answers citing chunks not retrieved.",
        2.0, "Cited answers endpoint"),
    41: ("Document-level access control",
        "ACLs per document, user/group claims, filter BEFORE retrieval, Postgres row-level security, preventing leakage via citations.",
        "Same as resource-based authorization in ASP.NET Core, enforced at the data layer.",
        "Add document_acl table; retrieval filters by user groups; tests prove user A cannot see user B docs.",
        2.0, "Authorization tests passing"),
    43: ("RAG evaluation and logging",
        "Golden question set, recall@k, MRR, faithfulness, answer relevance, LLM-as-judge caveats, Ragas, query/answer logging.",
        "Evaluation set ~ regression test suite for non-deterministic output.",
        "Create 30-question golden set; script that reports retrieval and answer metrics to CSV.",
        2.0, "eval/ scripts + baseline metrics"),
    44: ("Project 1 integration",
        "End-to-end flow, error handling, structured logs, configuration, integration tests.",
        "Same as wiring an end-to-end feature across layers.",
        "Run upload -> ask -> cite flow end-to-end with tests; fix defects.",
        2.0, "P1 end-to-end working"),
    45: ("Project 1 demo and documentation",
        "README, architecture diagram, evaluation results, limitations, demo script. Phase 3 review.",
        "Same as a release handover with architecture decision records.",
        "Record a 5-minute P1 demo; tag v1.0.",
        2.0, "P1 v1.0 + demo video"),
    46: ("AI agents fundamentals - Project 2 kickoff",
        "Workflows vs agents, the agent loop, ReAct, planning, memory, stop conditions, when NOT to use agents.",
        "Agent loop ~ a controlled state machine/workflow engine with an LLM deciding the next step.",
        "Write P2 scope, threat assumptions and backlog; draw agent loop diagram.",
        1.5, "P2 repo + design doc v1"),
    47: ("Function and tool calling",
        "Tool schemas (JSON schema), model-selected tool calls, executing tools, returning results, parallel tool calls.",
        "Tool = a strongly-typed method exposed with a schema; like reflection-based dispatch but explicit.",
        "Implement 3 tools (get_ticket, list_open_incidents, get_employee) using function calling.",
        1.5, "Tool-calling loop working"),
    48: ("Tool registry, allowlists, orchestration",
        "Tool registry, allowlist per role, argument validation, max iterations, timeouts, tool result size limits.",
        "Registry ~ DI container of handlers; allowlist ~ authorization policy per handler.",
        "Build ToolRegistry with Pydantic argument validation and per-role allowlist.",
        1.5, "Controlled tool execution layer"),
    50: ("MCP fundamentals",
        "Model Context Protocol: hosts, clients, servers, tools/resources/prompts, transports, security considerations.",
        "MCP server ~ a standardized plugin/API contract for AI clients.",
        "Expose 2 read-only P2 tools via an MCP server (Python SDK); call it from an MCP client (e.g. VS Code).",
        1.5, "Working MCP server"),
    51: ("Synthetic enterprise SQL database",
        "Design schema (employees, assets, incidents, change requests), generate synthetic data with Faker, seed scripts.",
        "Same DB design skills; Faker ~ Bogus in .NET.",
        "Create and seed the synthetic ops database (SYNTHETIC DATA ONLY).",
        1.5, "Seeded database + ER diagram"),
    52: ("Secure SQL access",
        "Read-only DB role, parameterized queries, query templates instead of free text-to-SQL, SQL parsing guardrails (SELECT only), row limits.",
        "Exactly your SQL-injection remediation knowledge, applied to LLM-generated inputs.",
        "Implement query tools with templates + read-only login; tests prove DML/DDL is rejected.",
        2.0, "Secure SQL tool layer"),
    53: ("Python and .NET integration",
        "OpenAPI contract, calling FastAPI from C# HttpClient, generating a C# client, or exposing a .NET API as an agent tool.",
        "Your strength: build a small ASP.NET Core API or console client that integrates with the Python service.",
        "Build a .NET 8 minimal API 'Approvals' service called by the Python agent (or a C# client calling the agent).",
        2.0, ".NET <-> Python integration working"),
    54: ("API authentication",
        "OAuth2/OIDC concepts, JWT validation in FastAPI, API keys for service-to-service, Microsoft Entra ID overview.",
        "FastAPI security dependencies ~ [Authorize] + JwtBearer middleware.",
        "Protect P2 endpoints with JWT; issue test tokens for 3 roles.",
        1.5, "Authenticated API"),
    55: ("Authorization and RBAC",
        "Role-based and attribute-based access, role -> tool mapping, enforcing on server not in prompt, deny by default.",
        "Like ASP.NET Core policies; never rely on the LLM to enforce permissions.",
        "Map roles (viewer, operator, admin) to tool allowlists; tests for every role/tool pair.",
        1.5, "RBAC matrix + tests"),
    57: ("Audit logging and human approval",
        "Audit events (who, what, tool, args, result), tamper-evident logs, pending-action queue, approve/reject endpoints.",
        "Similar to maker-checker workflows in enterprise apps.",
        "Side-effecting tools (e.g. create_change_request) create a pending action; executes only after approval.",
        2.0, "Approval workflow + audit trail"),
    58: ("Agent orchestration patterns",
        "Multi-step workflows, routing, planner/executor, state management, frameworks (LangGraph, Microsoft Agent Framework / Semantic Kernel) vs plain Python.",
        "Compare with Semantic Kernel in .NET; choose frameworks only when they reduce complexity.",
        "Implement an incident-triage workflow: classify -> gather data via tools -> propose action -> request approval.",
        2.0, "Triage workflow"),
    59: ("Integration testing",
        "pytest fixtures, FastAPI TestClient, test DB in Docker, fake LLM with scripted tool calls, contract tests.",
        "Like WebApplicationFactory + Testcontainers.",
        "Write integration tests covering auth, RBAC, SQL guardrails and approvals.",
        2.0, "Integration test suite green"),
    60: ("Project 2 demo milestone",
        "README, architecture, security controls list, demo script. Phase 4 review.",
        "Same as a sprint review demo for stakeholders.",
        "Record a 5-minute P2 demo; tag v1.0.",
        2.0, "P2 v1.0 + demo video"),
    61: ("OWASP Top 10 for LLM applications",
        "Prompt injection, sensitive information disclosure, supply chain, data/model poisoning, improper output handling, excessive agency, system prompt leakage, vector/embedding weaknesses, misinformation, unbounded consumption.",
        "Map each item to the classic OWASP Top 10 and the SAST findings you have remediated.",
        "Create a risk register mapping each LLM Top 10 item to P1/P2 components and current controls.",
        1.5, "llm_risk_register.xlsx/md"),
    62: ("Prompt injection and indirect prompt injection (safe lab)",
        "Direct vs indirect injection, poisoned documents in RAG, defenses: privilege separation, delimiting, input/output filtering, least-privilege tools.",
        "Like injection flaws: untrusted data must never become instructions with privileges.",
        "In your OWN local P1 instance, upload a synthetic poisoned doc; write tests asserting it cannot trigger tools or leak other docs.",
        2.0, "Injection test cases + mitigations"),
    64: ("Data leakage and insecure output handling",
        "PII detection/redaction (e.g. Presidio), system prompt leakage, output encoding, never eval/exec model output, markdown/link exfiltration.",
        "Output handling ~ XSS prevention: encode, validate, sanitize.",
        "Add PII redaction to logs and responses; tests for HTML/script in model output.",
        1.5, "Redaction + output validation"),
    65: ("Excessive agency and tool execution security",
        "Least privilege, allowlists, argument validation, rate limits, sandboxing, human-in-the-loop, blast-radius analysis.",
        "Same principle as service accounts with minimal permissions.",
        "Review every P2 tool: permissions, worst case, control; fix gaps; add tests.",
        1.5, "Tool security review"),
    66: ("API security and secrets management",
        "OWASP API Security Top 10, rate limiting, CORS, request size limits, secrets in Key Vault/env, secret scanning (gitleaks), key rotation.",
        "Key Vault + managed identity ~ what you would use in Azure-hosted .NET apps.",
        "Add rate limiting and size limits; run gitleaks on both repos; move secrets to env/Key Vault references.",
        1.5, "API hardening checklist done"),
    67: ("AI threat modelling",
        "Data flow diagrams, trust boundaries, STRIDE, MITRE ATLAS, abuse cases for LLM features.",
        "Same STRIDE approach used for enterprise apps, with new AI-specific threats.",
        "Threat model P1 and P2: DFD + top 10 threats + mitigations.",
        1.5, "Threat model documents"),
    68: ("SAST and dependency scanning",
        "Bandit, Semgrep, pip-audit, CodeQL, Dependabot; triaging false positives; fixing findings.",
        "Direct reuse of your SAST remediation experience - now for Python.",
        "Run Bandit, pip-audit and Semgrep on both projects; fix findings; document triage.",
        1.5, "Clean scan reports"),
    69: ("Secure AI architecture + security test suite",
        "Defense in depth for AI apps, security tests in CI, red-team checklist, responsible AI basics. Phase 5 review.",
        "Like adding security gates to an enterprise CI/CD pipeline.",
        "Create tests/security/ with >= 20 security test cases across both projects.",
        2.0, "Security test suite"),
    71: ("Docker",
        "Images, containers, Dockerfile, multi-stage builds, non-root user, .dockerignore, image size and security.",
        "Same as containerizing ASP.NET Core apps.",
        "Write production-grade Dockerfiles for P1 and P2.",
        1.5, "Container images build and run"),
    72: ("Docker Compose",
        "Multi-service apps, networks, volumes, env files, health checks, depends_on.",
        "Similar to .NET Aspire / compose for local orchestration.",
        "docker compose up runs API + Postgres/pgvector + Ollama for P1 and P2.",
        1.5, "One-command local environment"),
    73: ("GitHub Actions CI",
        "Workflows, jobs, matrix, caching, running tests, linting (ruff), security scans, building images.",
        "Same concepts as Azure DevOps pipelines.",
        "CI pipeline: ruff, pytest, bandit, pip-audit, docker build for both repos.",
        1.5, "Green CI badges"),
    74: ("Azure fundamentals for AI apps",
        "Resource groups, Entra ID, managed identity, Container Apps, ACR, PostgreSQL Flexible Server, Key Vault, Azure OpenAI / Foundry, cost management.",
        "Familiar Azure building blocks, viewed through AI workloads.",
        "Design the Azure deployment for P1 and estimate monthly cost with a budget alert.",
        1.5, "Azure architecture + cost estimate"),
    75: ("Deploying AI applications to Azure",
        "Push image to ACR, deploy to Container Apps, managed identity to Key Vault, environment config, scaling.",
        "Like deploying an ASP.NET Core container to App Service/Container Apps.",
        "Deploy P1 to Azure Container Apps (free/low tier); delete resources after demo to control cost.",
        2.0, "P1 running in Azure"),
    76: ("Monitoring, logging and OpenTelemetry",
        "Traces, metrics, logs, OpenTelemetry Python SDK, instrumenting LLM calls (latency, tokens, cost), Azure Monitor / App Insights.",
        "OpenTelemetry is the same standard used by .NET Activity/ActivitySource.",
        "Instrument P1: trace per request with spans for retrieval, rerank and generation.",
        1.5, "Traces visible in a dashboard"),
    78: ("AI evaluation, performance and cost optimization",
        "Evaluation gates in CI, caching, model routing (small vs large models), prompt compression, batching, token budgets.",
        "Same as performance budgets and regression gates.",
        "Add eval job to CI that fails on metric regression; implement response caching; report cost per 100 queries.",
        2.0, "Eval gate + cost report"),
    79: ("Enterprise architecture and diagrams",
        "C4 diagrams, ADRs, non-functional requirements, reference architectures for RAG and agents.",
        "Your architecture experience is a key FDE differentiator - make it visible.",
        "Produce C4 context/container diagrams and 5 ADRs per project.",
        1.5, "docs/architecture for both repos"),
    80: ("Customer discovery and requirement gathering",
        "Discovery interviews, problem framing, current-state workflow, success metrics, ROI, data readiness, risks, scoping a pilot.",
        "Like requirement workshops, but you also prototype quickly during the engagement.",
        "Write a discovery guide (20 questions) and a 1-page pilot proposal for a fictional customer.",
        1.5, "Discovery guide + pilot proposal"),
    81: ("Technical presentations and solution demos",
        "Demo storytelling (problem -> solution -> value), handling live failures, executive vs technical audiences, objection handling.",
        "Same as presenting a design decision to architects and managers.",
        "Create a 10-slide deck and demo script for P1 + P2; rehearse and record.",
        1.5, "Deck + recorded rehearsal"),
    82: ("FDE interviews",
        "FDE role expectations, customer scenario questions, live debugging/coding in Python, STAR behavioural stories.",
        "Use 18 years of production incidents as stories.",
        "Prepare 8 STAR stories and answer 15 questions from the Interview Preparation sheet out loud.",
        1.5, "STAR stories document"),
    83: ("System design interviews",
        "Design an enterprise RAG platform and an agent platform: scale, latency, security, multi-tenancy, evaluation, cost.",
        "Same structure as classic system design, with AI-specific components.",
        "Do 2 timed (45 min) design exercises and write up the designs.",
        1.5, "2 system design write-ups"),
    85: ("Buffer - Project 1 polish",
        "Fix open defects, improve README, screenshots, evaluation table.", "-",
        "Close remaining P1 tasks.", 1.5, "P1 portfolio-ready"),
    86: ("Buffer - Project 2 polish",
        "Fix open defects, finalize security controls documentation.", "-",
        "Close remaining P2 tasks.", 1.5, "P2 portfolio-ready"),
    87: ("Portfolio and GitHub documentation",
        "Profile README, pinned repos, architecture diagrams, demo links, LinkedIn summary.", "-",
        "Publish portfolio README linking both projects.", 1.5, "Public portfolio"),
    88: ("Mock FDE interview",
        "Customer scenario + coding + behavioural mock with a peer or recorded self-mock.", "-",
        "Complete one full mock interview; note gaps.", 1.5, "Mock feedback notes"),
    89: ("Mock system design + demo dry run",
        "Timed system design mock and full demo rehearsal.", "-",
        "Run both demos end-to-end without notes.", 1.5, "Demo dry run done"),
    90: ("Final demonstration and retrospective",
        "Record final combined demo; retrospective; plan next 90 days and certification dates.", "-",
        "Record final demo; update Certifications sheet with exam dates.", 2.0, "Final demo + next-90-day plan"),
}


def phase_of(day):
    return next(name for start, end, name in PHASES if start <= day <= end)


def day_type(day):
    if day > 84:
        return "Buffer"
    return "Rest" if day % 7 == 0 else "Learning"


def header(ws, row, headers, widths):
    for col, (text, width) in enumerate(zip(headers, widths), start=1):
        c = ws.cell(row=row, column=col, value=text)
        c.font, c.fill, c.border = HDR_FONT, HDR_FILL, BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[c.column_letter].width = width
    ws.row_dimensions[row].height = 32


def body(ws, first_row, last_row, ncols):
    for r in range(first_row, last_row + 1):
        for c in range(1, ncols + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = BORDER
            cell.alignment = WRAP


def status_validation(ws, rng, options=STATUS):
    dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True)
    dv.error, dv.errorTitle = "Choose a value from the list", "Invalid status"
    ws.add_data_validation(dv)
    dv.add(rng)


def status_colors(ws, rng):
    colors = {"Completed": "C6EFCE", "In Progress": "FFEB9C", "Blocked": "FFC7CE", "Skipped": "D9D9D9",
              "Passed": "C6EFCE", "Studying": "FFEB9C", "Scheduled": "DDEBF7"}
    for value, color in colors.items():
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{value}"'],
                                                      fill=PatternFill("solid", fgColor=color)))


def title(ws, text, subtitle=None):
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=16, color=NAVY)
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(italic=True, color="595959")


# ---------------------------------------------------------------- Start Here
def build_start(wb):
    ws = wb.active
    ws.title = "Start Here"
    title(ws, "AI Forward Deployed Engineer - 90-Day Planner",
          "18 years of enterprise .NET experience -> AI FDE. Python taught from zero, explained through C#.")
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 32
    ws.column_dimensions["C"].width = 100

    ws["B4"], ws["C4"] = "Your name", ""
    ws["B5"], ws["C5"] = "GitHub profile URL", ""
    ws["B6"], ws["C6"] = "Start date (edit me - drives all dates)", next_monday()
    ws["C6"].number_format = "dddd, dd-mmm-yyyy"
    ws["C6"].fill = PatternFill("solid", fgColor="FFF2CC")
    for r in (4, 5, 6):
        ws[f"B{r}"].font = Font(bold=True)
        ws[f"C{r}"].border = BORDER
    wb.defined_names["StartDate"] = DefinedName("StartDate", attr_text="'Start Here'!$C$6")

    sections = [
        ("Learning strategy", [
            "Build, don't just watch: every learning day ends with committed code or a written artefact.",
            "Leverage C#/.NET: every Python concept is mapped to its C# equivalent in the Daily Plan.",
            "Two portfolio projects carry through Phases 3-6: Enterprise Knowledge Assistant (P1) and Enterprise AI Operations Assistant (P2).",
            "Security is designed in from day one, then formally attacked/tested in Phase 5 using your SAST background.",
            "The last 2 weeks shift to FDE skills: discovery, demos, architecture communication and interviews.",
        ]),
        ("Schedule & assumptions", [
            "12 weeks x 6 learning days = 72 learning sessions; every 7th day is Rest / Catch-up (12 days).",
            "Days 85-90 are a Buffer & Demo week to finish projects and run mock interviews.",
            "1-2 hours per learning day (estimates in column 'Est. Hours').",
            "Phases: P1 Python Days 1-14 | P2 AI/LLM Days 15-30 | P3 RAG Days 31-45 | P4 Agents Days 46-60 | P5 Security Days 61-70 | P6 Deployment & FDE Days 71-90.",
            "Hardware: a laptop that can run Docker and a small local model via Ollama. Cloud spend kept minimal - delete Azure resources after demos.",
        ]),
        ("How to use this workbook", [
            "1. Set your Start Date in cell C6 - all dates in the plan and milestones update automatically.",
            "2. Each day: open '90-Day Daily Plan', do the exercise, set Status, fill Actual Hours, Notes and GitHub Commit link.",
            "3. Update task status in 'Project 1' and 'Project 2' as you build.",
            "4. On rest days, review the week and update 'Weekly Milestones'.",
            "5. 'Dashboard' updates automatically (progress, schedule variance, weekly chart).",
            "6. Use filters (header arrows) to see e.g. only Pending or only a phase.",
        ]),
        ("Non-negotiable rules", [
            "Use SYNTHETIC data only. Never use employer source code, proprietary documents, credentials or internal databases.",
            "Never commit secrets - use .env (git-ignored) or a secrets manager.",
            "Security labs (prompt injection etc.) only against your own local applications.",
        ]),
    ]
    row = 8
    for heading, lines in sections:
        ws.cell(row=row, column=2, value=heading).font = Font(bold=True, size=12, color="FFFFFF")
        for col in (2, 3):
            ws.cell(row=row, column=col).fill = PatternFill("solid", fgColor=TEAL)
        row += 1
        for line in lines:
            c = ws.cell(row=row, column=3, value=line)
            c.alignment = WRAP
            row += 1
        row += 1

    ws.cell(row=row, column=2, value="Final deliverables (Day 90)").font = Font(bold=True, size=12, color="FFFFFF")
    ws.cell(row=row, column=3, value="Status").font = Font(bold=True, color="FFFFFF")
    for col in (2, 3):
        ws.cell(row=row, column=col).fill = PatternFill("solid", fgColor=TEAL)
    deliverables = [
        "Python fundamentals sufficient to develop AI applications",
        "Practical FastAPI experience",
        "LLM and RAG implementation experience",
        "Vector database experience (PostgreSQL + pgvector)",
        "AI agent and tool-calling experience",
        "AI application security knowledge",
        "Docker and Azure deployment experience",
        "Two working portfolio projects",
        "Architecture diagrams and GitHub documentation",
        "Ability to demonstrate enterprise AI solutions in an FDE interview",
    ]
    first = row + 1
    for i, d in enumerate(deliverables, start=first):
        ws.cell(row=i, column=2, value=d).alignment = WRAP
        ws.cell(row=i, column=3, value="Not Started")
        for col in (2, 3):
            ws.cell(row=i, column=col).border = BORDER
    status_validation(ws, f"C{first}:C{first + len(deliverables) - 1}")
    status_colors(ws, f"C{first}:C{first + len(deliverables) - 1}")
    ws.sheet_view.showGridLines = False


def next_monday():
    today = date.today()
    return today + timedelta(days=(7 - today.weekday()) % 7 or 7)


# ---------------------------------------------------------------- Daily Plan
PLAN = "90-Day Daily Plan"
PLAN_LAST = 91  # header row 1 + 90 days


def build_plan(wb):
    ws = wb.create_sheet(PLAN)
    headers = ["Day", "Week", "Phase", "Date", "Day Type", "Topic", "What You Must Learn",
               "C# / .NET Comparison", "Practical Coding Exercise", "Est. Hours", "Expected Output",
               "Status", "Completed On", "Actual Hours", "Notes", "GitHub Commit Link"]
    widths = [6, 7, 24, 15, 11, 32, 55, 45, 50, 9, 30, 13, 13, 9, 30, 32]
    header(ws, 1, headers, widths)

    for day in range(1, 91):
        r = day + 1
        kind = day_type(day)
        if kind == "Rest":
            week = (day - 1) // 7 + 1
            data = ("Rest / Catch-up",
                    "Review the week, finish incomplete exercises, refactor, write notes.",
                    "-", f"Push all code; update Week {week} in 'Weekly Milestones'.",
                    0.5, f"Week {week} milestone reviewed")
        else:
            data = DAYS[day]
        topic, learn, cs, exercise, hours, output = data
        values = [day, f"=INT((A{r}-1)/7)+1", phase_of(day), f"=StartDate+A{r}-1", kind, topic, learn,
                  cs, exercise, hours, output, "Not Started", None, None, None, None]
        for col, v in enumerate(values, start=1):
            ws.cell(row=r, column=col, value=v)
        ws.cell(row=r, column=4).number_format = "ddd dd-mmm-yy"
        ws.cell(row=r, column=13).number_format = "dd-mmm-yy"

    body(ws, 2, PLAN_LAST, len(headers))
    for r in range(2, PLAN_LAST + 1):
        ws.cell(row=r, column=6).font = Font(bold=True)
        for col in (1, 2, 4, 5, 10, 12, 13, 14):
            ws.cell(row=r, column=col).alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)

    ws.freeze_panes = "G2"
    ws.auto_filter.ref = f"A1:P{PLAN_LAST}"
    status_validation(ws, f"L2:L{PLAN_LAST}")
    status_colors(ws, f"L2:L{PLAN_LAST}")

    dv_date = DataValidation(type="date", operator="greaterThan", formula1="DATE(2020,1,1)", allow_blank=True)
    ws.add_data_validation(dv_date)
    dv_date.add(f"M2:M{PLAN_LAST}")
    dv_hours = DataValidation(type="decimal", operator="between", formula1="0", formula2="12", allow_blank=True)
    ws.add_data_validation(dv_hours)
    dv_hours.add(f"N2:N{PLAN_LAST}")

    ws.conditional_formatting.add(f"A2:K{PLAN_LAST}", FormulaRule(
        formula=['$E2="Rest"'], fill=PatternFill("solid", fgColor=GREY), font=Font(italic=True, color="7F7F7F")))
    ws.conditional_formatting.add(f"A2:K{PLAN_LAST}", FormulaRule(
        formula=['$E2="Buffer"'], fill=PatternFill("solid", fgColor="FCE4D6")))
    # Overdue: past date and not completed
    ws.conditional_formatting.add(f"D2:D{PLAN_LAST}", FormulaRule(
        formula=['AND($D2<TODAY(),$L2<>"Completed",$L2<>"Skipped",$E2<>"Rest")'],
        font=Font(bold=True, color="C00000")))


# ---------------------------------------------------------------- Projects
P1_TASKS = [
    ("Setup", "Create repo, venv, FastAPI skeleton, ruff, pytest, .env.example", "App starts; /health returns 200; CI-ready structure", 31, "High"),
    ("Setup", "Architecture diagram v1 and backlog", "Diagram in docs/; backlog in GitHub Issues", 31, "Medium"),
    ("Ingestion", "Upload endpoint for PDF/DOCX with type and size validation", "Rejects other types and files > limit; tests", 32, "High"),
    ("Ingestion", "Text extraction per page/section with metadata", "Page numbers and headings stored", 32, "High"),
    ("Chunking", "Implement recursive and structure-aware chunkers", "Configurable size/overlap; unit tests", 33, "High"),
    ("Embeddings", "Embedding service abstraction (local + hosted)", "Switch provider via config; batch embedding", 34, "High"),
    ("Database", "Postgres schema: documents, chunks, document_acl, query_log", "Migration scripts reproducible", 36, "High"),
    ("Database", "Enable pgvector, vector column, HNSW index", "Top-k query < 200 ms on sample data", 37, "High"),
    ("Retrieval", "Vector search with metadata filters", "Returns chunk ids, scores, doc metadata", 37, "High"),
    ("Retrieval", "Hybrid search (full-text + vector) with RRF", "Measured improvement vs vector-only", 38, "Medium"),
    ("Retrieval", "Cross-encoder reranking step", "Hit-rate before/after recorded", 39, "Medium"),
    ("Generation", "Grounded answer prompt with refusal when context insufficient", "Says 'not found' instead of guessing", 40, "High"),
    ("Generation", "Citations: document, page, chunk id in response", "Every claim maps to a retrieved chunk", 40, "High"),
    ("Security", "Document-level authorization filter before retrieval", "User A cannot retrieve user B docs (tests)", 41, "High"),
    ("Security", "Postgres row-level security as defense in depth", "RLS policies tested", 41, "Medium"),
    ("Evaluation", "Golden dataset of 30 Q&A pairs", "Stored in eval/ with expected sources", 43, "High"),
    ("Evaluation", "Metrics script: recall@k, MRR, faithfulness", "CSV report generated", 43, "High"),
    ("Observability", "Structured query/answer logging with correlation id (PII redacted)", "Logs searchable; no secrets/PII", 44, "High"),
    ("Testing", "Integration tests upload -> ask -> cite", "Green in CI", 44, "High"),
    ("Security", "Prompt-injection test with poisoned synthetic document", "Injection does not change behaviour/leak data", 62, "High"),
    ("Security", "Bandit, pip-audit, gitleaks clean", "Reports attached / findings triaged", 68, "High"),
    ("Deployment", "Dockerfile (multi-stage, non-root) + docker compose with pgvector", "docker compose up works on clean machine", 72, "High"),
    ("Deployment", "GitHub Actions CI: lint, tests, scans, image build", "Green badge in README", 73, "High"),
    ("Deployment", "Deploy to Azure Container Apps with Key Vault + managed identity", "Public demo URL (temporary)", 75, "Medium"),
    ("Observability", "OpenTelemetry spans for retrieve/rerank/generate", "Trace visible per request", 76, "Medium"),
    ("Evaluation", "Evaluation gate in CI", "CI fails on metric regression", 78, "Medium"),
    ("Docs", "README, C4 diagrams, ADRs, eval results, limitations", "Portfolio-ready documentation", 79, "High"),
    ("Demo", "5-minute demo video and demo script", "Linked from README", 45, "High"),
]

P2_TASKS = [
    ("Setup", "Repo, FastAPI skeleton, settings, logging, tests", "App starts; CI-ready", 46, "High"),
    ("Design", "Design doc: scope, tools, roles, threat assumptions", "docs/design.md reviewed", 46, "High"),
    ("Data", "Synthetic ops database schema (employees, assets, incidents, change_requests)", "ER diagram + migration", 51, "High"),
    ("Data", "Seed synthetic data with Faker (no real data)", "Reproducible seed script", 51, "High"),
    ("Data", "Read-only database login used by the agent", "DML/DDL fails with permission error", 52, "High"),
    ("Tools", "Query tools using parameterized SQL templates", "No string-concatenated SQL anywhere", 52, "High"),
    ("Tools", "SQL guardrail: parse and allow SELECT only + row limits", "Tests for injection attempts", 52, "High"),
    ("Tools", "Tool registry with Pydantic argument validation", "Invalid args rejected before execution", 48, "High"),
    ("Tools", "Tool allowlist per role", "Viewer cannot call operator tools (tests)", 48, "High"),
    ("LLM", "Function-calling agent loop with max iterations and timeouts", "Loop terminates safely", 47, "High"),
    ("LLM", "Model abstraction: Ollama + hosted provider + fake for tests", "Switch via config", 47, "Medium"),
    ("MCP", "Expose read-only tools via MCP server", "Callable from an MCP client", 50, "Medium"),
    (".NET", ".NET 8 Approvals API (or C# client) integrated with Python service", "End-to-end call works via OpenAPI contract", 53, "High"),
    ("Security", "JWT authentication on all endpoints", "401 without token", 54, "High"),
    ("Security", "RBAC: viewer / operator / admin role-to-tool mapping", "Role matrix tested", 55, "High"),
    ("Governance", "Audit log for every tool call (who, what, args, result)", "Audit query endpoint for admins", 57, "High"),
    ("Governance", "Human approval for side-effecting tools (pending actions)", "Action runs only after approval", 57, "High"),
    ("Workflow", "Incident triage workflow: classify -> gather -> propose -> approve", "Demo scenario works end-to-end", 58, "High"),
    ("Testing", "Integration tests: auth, RBAC, SQL guardrails, approvals", "Green in CI", 59, "High"),
    ("Security", "Excessive agency review of every tool", "Review table in docs/security.md", 65, "High"),
    ("Security", "Indirect prompt injection test via incident description field", "Agent does not execute injected instructions", 62, "High"),
    ("Security", "Rate limiting, request size limits, CORS", "Tests for limits", 66, "Medium"),
    ("Security", "Threat model (DFD + STRIDE + MITRE ATLAS)", "docs/threat-model.md", 67, "High"),
    ("Security", "SAST + dependency scanning in CI", "Bandit/pip-audit/Semgrep clean", 68, "High"),
    ("Deployment", "Dockerfiles + docker compose (API, DB, .NET service)", "One-command startup", 72, "High"),
    ("Deployment", "GitHub Actions pipeline", "Green badge", 73, "High"),
    ("Observability", "OpenTelemetry tracing of agent steps and tool calls", "Trace per conversation", 76, "Medium"),
    ("Docs", "README, C4 diagrams, ADRs, security controls list", "Portfolio-ready documentation", 79, "High"),
    ("Demo", "5-minute demo video and demo script", "Linked from README", 60, "High"),
]


def build_project(wb, name, heading, tasks):
    ws = wb.create_sheet(name)
    title(ws, heading)
    n = len(tasks)
    first, last = 5, 4 + n
    ws["A2"] = "Progress:"
    ws["A2"].font = Font(bold=True)
    ws["B2"] = f'=IFERROR(COUNTIF(H{first}:H{last},"Completed")/COUNTA(C{first}:C{last}),0)'
    ws["B2"].number_format = "0%"
    ws["C2"] = f'=COUNTIF(H{first}:H{last},"Completed")&" of "&COUNTA(C{first}:C{last})&" tasks completed"'
    headers = ["Task ID", "Area", "Task", "Acceptance Criteria", "Linked Day", "Target Date", "Priority",
               "Status", "Est. Hours", "Actual Hours", "Completed On", "GitHub Commit / PR Link", "Notes"]
    widths = [9, 14, 50, 45, 9, 13, 10, 13, 9, 9, 13, 34, 30]
    header(ws, 4, headers, widths)
    prefix = "P1" if "1" in name else "P2"
    for i, (area, task, accept, day, prio) in enumerate(tasks):
        r = first + i
        vals = [f"{prefix}-{i + 1:02d}", area, task, accept, day, f"=StartDate+E{r}-1", prio,
                "Not Started", 2 if prio == "High" else 1.5, None, None, None, None]
        for col, v in enumerate(vals, start=1):
            ws.cell(row=r, column=col, value=v)
        ws.cell(row=r, column=6).number_format = "dd-mmm-yy"
        ws.cell(row=r, column=11).number_format = "dd-mmm-yy"
    body(ws, first, last, len(headers))
    ws.freeze_panes = f"D{first}"
    ws.auto_filter.ref = f"A4:M{last}"
    status_validation(ws, f"H{first}:H{last}")
    status_colors(ws, f"H{first}:H{last}")
    status_validation(ws, f"G{first}:G{last}", ["High", "Medium", "Low"])
    ws.conditional_formatting.add(f"G{first}:G{last}", CellIsRule(
        operator="equal", formula=['"High"'], font=Font(bold=True, color="C00000")))
    return first, last


# ---------------------------------------------------------------- Weekly Milestones
WEEKS = [
    ("Python basics: setup, types, control flow, functions, collections", "Write idiomatic basic Python without looking up syntax", "Week 1 exercises in GitHub"),
    ("Python OOP, files, JSON, async, HTTP, FastAPI", "Build a validated JSON report tool and a small REST API", "Mini project + FastAPI API"),
    ("LLM fundamentals, tokens, prompts, Ollama, OpenAI", "Call local and hosted LLMs from Python with good prompts", "LLM clients + prompt library"),
    ("Structured outputs, abstraction, FastAPI AI endpoints, resilience", "Expose reliable, typed AI features over REST", "AI service endpoints"),
    ("Reliability, testing; RAG architecture and ingestion", "Finish AI service; ingest PDF/DOCX", "AI service v0.2 + P1 ingestion"),
    ("Chunking, embeddings, PostgreSQL, pgvector, hybrid search", "Store and search embeddings in Postgres", "P1 retrieval working"),
    ("Reranking, citations, access control, evaluation", "Grounded, cited, authorized answers with metrics", "P1 v1.0 + demo"),
    ("Agents, tool calling, tool registry, MCP, synthetic DB", "Build a controlled tool-calling agent", "P2 tools + MCP server"),
    ("Secure SQL, .NET integration, authN/authZ", "Secure enterprise integration with RBAC", "P2 secure integration"),
    ("Audit, approvals, orchestration, integration tests; OWASP LLM", "Governed agent with human-in-the-loop", "P2 v1.0 + risk register"),
    ("Prompt injection, leakage, agency, API security, threat modelling, SAST", "Attack and harden both projects safely", "Security test suite + threat models"),
    ("Docker, Compose, CI, Azure, deployment, OpenTelemetry, evaluation & cost, architecture", "Ship and operate AI apps", "Deployed P1 + CI pipelines"),
    ("Discovery, demos, FDE & system design interviews, buffer & final demo", "Communicate value like an FDE", "Final demo + portfolio"),
]


def build_milestones(wb):
    ws = wb.create_sheet("Weekly Milestones")
    headers = ["Week", "Start", "End", "Focus", "Learning Outcome", "Deliverable", "Planned Sessions",
               "Completed Sessions", "% Complete", "Status", "Self-Rating (1-5)", "Reflection / Blockers"]
    widths = [7, 12, 12, 50, 45, 30, 10, 11, 10, 13, 10, 40]
    header(ws, 1, headers, widths)
    for w, (focus, outcome, deliverable) in enumerate(WEEKS, start=1):
        r = w + 1
        vals = [w, f"=StartDate+(A{r}-1)*7", f"=MIN(StartDate+A{r}*7-1,StartDate+89)", focus, outcome, deliverable,
                f"=COUNTIFS('{PLAN}'!$B$2:$B${PLAN_LAST},A{r},'{PLAN}'!$E$2:$E${PLAN_LAST},\"<>Rest\")",
                f"=COUNTIFS('{PLAN}'!$B$2:$B${PLAN_LAST},A{r},'{PLAN}'!$E$2:$E${PLAN_LAST},\"<>Rest\",'{PLAN}'!$L$2:$L${PLAN_LAST},\"Completed\")",
                f"=IFERROR(H{r}/G{r},0)", "Not Started", None, None]
        for col, v in enumerate(vals, start=1):
            ws.cell(row=r, column=col, value=v)
        ws.cell(row=r, column=2).number_format = "dd-mmm-yy"
        ws.cell(row=r, column=3).number_format = "dd-mmm-yy"
        ws.cell(row=r, column=9).number_format = "0%"
    last = len(WEEKS) + 1
    body(ws, 2, last, len(headers))
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:L{last}"
    status_validation(ws, f"J2:J{last}")
    status_colors(ws, f"J2:J{last}")
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"K2:K{last}")
    ws.conditional_formatting.add(f"I2:I{last}", DataBarRule(start_type="num", start_value=0, end_type="num",
                                                             end_value=1, color="63BE7B"))


# ---------------------------------------------------------------- Certifications (verified 2026-11-04)
ML = "https://learn.microsoft.com/en-us/credentials/certifications/"
CERTS = [
    ("Microsoft Certified: Azure AI Apps and Agents Developer Associate", "AI-103", "Microsoft",
     "Active (replaces retired AI-102)", ML + "azure-ai-apps-and-agents-developer-associate/",
     "Plan and manage an Azure AI solution; Implement generative AI and agentic solutions; Implement computer vision solutions; Implement text analysis solutions; Implement information extraction solutions",
     "https://aka.ms/AI103-StudyGuide", "Python app development experience; familiarity with generative AI and Azure services",
     "Varies by country - see exam page", "High", "After Day 60 (agents + RAG done)"),
    ("Microsoft Certified: Azure AI Cloud Developer Associate", "AI-200", "Microsoft",
     "Active (replaces retired AZ-204)", ML + "azure-ai-cloud-developer-associate/",
     "Develop containerized solutions on Azure; Develop AI solutions by using Azure data management services; Connect to and consume Azure services; Secure, monitor, troubleshoot Azure solutions",
     "https://aka.ms/AI200-StudyGuide", "Azure SDKs, vector databases, Python, containers on Azure",
     "Varies by country - see exam page", "High", "After Day 84 (deployment done)"),
    ("Microsoft Certified: Azure AI Fundamentals", "AI-901", "Microsoft",
     "Active (replaces retired AI-900)", ML + "azure-ai-fundamentals/",
     "Identify AI concepts and capabilities; Implement AI solutions with Microsoft Foundry",
     ML + "azure-ai-fundamentals/", "None (basic Python syntax helpful)",
     "Varies by country - see exam page", "Optional", "Around Day 30 as a quick win"),
    ("GitHub Copilot", "GH-300", "GitHub / Microsoft",
     "Active", ML + "github-copilot/",
     "Use Copilot responsibly; Copilot features; data and architecture; prompt engineering and context crafting; developer productivity; privacy, content exclusions and safeguards",
     "https://aka.ms/GH300-StudyGuide", "Experience with GitHub and a programming language",
     "Varies by country - see exam page", "Optional", "Any time - leverages existing Copilot skills"),
    ("Microsoft Certified: Azure Fundamentals", "AZ-900", "Microsoft",
     "Active", ML + "azure-fundamentals/",
     "Describe cloud concepts; Describe Azure architecture and services; Describe Azure management and governance",
     "https://aka.ms/AZ900-StudyGuide", "None",
     "Varies by country - see exam page", "Optional", "Skip if already comfortable with Azure"),
    ("Databricks Certified Generative AI Engineer Associate", "-", "Databricks",
     "Active", "https://www.databricks.com/learn/certification/genai-engineer-associate",
     "Design Applications 14%; Data Preparation 14%; Application Development 30%; Assembling and Deploying Apps 22%; Governance 8%; Evaluation and Monitoring 12%",
     "https://www.databricks.com/learn/certification/genai-engineer-associate",
     "None required; 6+ months hands-on GenAI recommended; Python",
     "USD 200 (45 questions, 90 min)", "Medium", "Only if targeting Databricks-heavy customers"),
    ("Microsoft Certified: Cloud and AI Security Engineer Associate", "SC-500", "Microsoft",
     "Active (replaces retiring AZ-500)", ML + "cloud-and-ai-security-engineer-associate/",
     "Manage identity, access, and governance; Secure storage, databases, and networking; Secure compute; Manage and monitor security posture",
     "https://aka.ms/SC500-StudyGuide", "Practical Azure administration experience; strong Entra ID familiarity",
     "Varies by country - see exam page", "Optional", "After the 90 days, for security-focused roles"),
    ("ISC2 Certified in Cybersecurity (CC)", "CC", "ISC2",
     "Active", "https://www.isc2.org/certifications/cc",
     "Security Principles; Security Governance; IAM Concepts; Networking and Cloud Security Concepts; Security Operations and Incident Response",
     "https://www.isc2.org/certifications/cc/cc-certification-exam-outline", "No work experience required",
     "Exam-only option listed at USD 199 on ISC2 site - confirm at checkout", "Optional", "Low priority given your SAST experience"),
]
RETIRED = [
    ("AI-102 Azure AI Engineer Associate", "Retired June 30, 2026 -> take AI-103"),
    ("AZ-204 Azure Developer Associate", "Retired July 31, 2026 -> take AI-200"),
    ("AI-900 Azure AI Fundamentals", "Retired June 30, 2026 -> take AI-901"),
]


def build_certs(wb):
    ws = wb.create_sheet("Certifications")
    title(ws, "Certifications (status verified on official pages, 2026-11-04)",
          "Microsoft lists exam prices by country - check the exam page. Re-verify before booking.")
    headers = ["Certification", "Exam", "Provider", "Current Status", "Official Page", "Exam Objectives (skills measured)",
               "Preparation Link", "Prerequisites", "Cost", "Priority", "Suggested Timing", "My Status", "Target Date", "Notes"]
    widths = [40, 8, 14, 22, 18, 60, 18, 35, 26, 10, 26, 13, 12, 30]
    header(ws, 4, headers, widths)
    for i, c in enumerate(CERTS):
        r = 5 + i
        name, code, prov, status, page, obj, prep, prereq, cost, prio, timing = c
        vals = [name, code, prov, status, "Official page", obj, "Study / prep", prereq, cost, prio, timing,
                "Not Planned", None, None]
        for col, v in enumerate(vals, start=1):
            ws.cell(row=r, column=col, value=v)
        for col, url in ((5, page), (7, prep)):
            cell = ws.cell(row=r, column=col)
            cell.hyperlink = url
            cell.font = Font(color="0563C1", underline="single")
        ws.cell(row=r, column=13).number_format = "dd-mmm-yy"
    last = 4 + len(CERTS)
    body(ws, 5, last, len(headers))
    ws.freeze_panes = "B5"
    ws.auto_filter.ref = f"A4:N{last}"
    my = ["Not Planned", "Planned", "Studying", "Scheduled", "Passed"]
    status_validation(ws, f"L5:L{last}", my)
    status_colors(ws, f"L5:L{last}")
    ws.conditional_formatting.add(f"J5:J{last}", CellIsRule(
        operator="equal", formula=['"High"'], fill=PatternFill("solid", fgColor="C6EFCE"), font=Font(bold=True)))

    r = last + 2
    ws.cell(row=r, column=1, value="Retired - do NOT pursue").font = Font(bold=True, color="C00000")
    for name, note in RETIRED:
        r += 1
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=note)


# ---------------------------------------------------------------- Interview Prep
QUESTIONS = [
    ("Python", "Explain list vs tuple vs set vs dict and when you'd use each.", "Mutability, hashing, ordering, performance; C# equivalents"),
    ("Python", "What are generators and why use them for large files?", "Lazy evaluation, memory, yield ~ yield return"),
    ("Python", "How does async/await in Python differ from C#?", "Single-threaded event loop, GIL, gather vs WhenAll, blocking calls"),
    ("Python", "How do you manage dependencies and environments?", "venv, pinned requirements, lock files, reproducible builds"),
    ("FastAPI", "How does dependency injection work in FastAPI?", "Depends(), scopes, overriding in tests"),
    ("FastAPI", "How do you validate and version API contracts?", "Pydantic models, OpenAPI, versioned routes"),
    ("LLM", "What are tokens and context windows and how do they affect design?", "Cost, latency, truncation, chunking"),
    ("LLM", "How do you get reliable structured output from an LLM?", "JSON schema, validation, retries, fallbacks"),
    ("LLM", "How do you reduce hallucinations?", "Grounding, citations, refusal, evaluation, constrained outputs"),
    ("LLM", "Local model vs hosted model - how do you choose?", "Data residency, cost, quality, latency, ops burden"),
    ("LLM", "How do you handle LLM API failures in production?", "Timeouts, backoff, circuit breaker, fallback model, idempotency"),
    ("RAG", "Walk me through your RAG architecture.", "Ingest, chunk, embed, store, retrieve, rerank, generate, cite, evaluate"),
    ("RAG", "How did you choose chunk size and strategy?", "Experiments, eval metrics, document structure"),
    ("RAG", "Why pgvector instead of a dedicated vector DB?", "Existing Postgres skills, transactions, filters, RLS, scale limits"),
    ("RAG", "How do you enforce document-level permissions in RAG?", "Filter before retrieval, ACLs, RLS, citation leakage"),
    ("RAG", "How do you evaluate a RAG system?", "Golden set, recall@k, MRR, faithfulness, human review, CI gates"),
    ("RAG", "Retrieval quality is poor - how do you debug it?", "Inspect chunks, embeddings, hybrid search, reranking, query rewriting"),
    ("Agents", "What is the difference between a workflow and an agent?", "Deterministic vs LLM-directed control flow, risk, testability"),
    ("Agents", "How does tool calling work end to end?", "Schemas, model selects tool, server validates and executes, result returned"),
    ("Agents", "How do you prevent an agent from doing damage?", "Allowlists, least privilege, approvals, limits, audit"),
    ("Agents", "What is MCP and when would you use it?", "Standard tool/resource protocol; interoperability; security considerations"),
    ("Agents", "How do you let an LLM query SQL safely?", "Templates, parameterization, read-only role, parser guardrails, row limits"),
    ("Security", "Explain direct and indirect prompt injection with an example.", "Untrusted content as instructions; poisoned docs; defenses"),
    ("Security", "Walk through the OWASP Top 10 for LLM applications.", "Each risk + a control from your projects"),
    ("Security", "How is insecure output handling similar to XSS?", "Encode/validate output, never execute model output"),
    ("Security", "How do you manage secrets in an AI application?", "Key Vault, managed identity, no secrets in prompts/logs, scanning"),
    ("Security", "How would you threat-model an AI assistant?", "DFD, trust boundaries, STRIDE, MITRE ATLAS"),
    ("Security", "How does your SAST remediation experience apply to AI apps?", "Same injection/authz classes + new LLM-specific risks"),
    ("Deployment", "How would you deploy your RAG app on Azure?", "Container Apps, ACR, Postgres Flexible, Key Vault, managed identity, monitoring"),
    ("Deployment", "What do you monitor in an LLM application?", "Latency, tokens, cost, errors, retrieval quality, feedback, traces"),
    ("Deployment", "How do you control LLM cost?", "Caching, routing to smaller models, token budgets, batching"),
    ("System Design", "Design an enterprise knowledge assistant for 50,000 employees.", "Ingestion pipeline, ACLs, scale, eval, cost, multi-region"),
    ("System Design", "Design an AI operations assistant that can take actions.", "Tools, approvals, audit, RBAC, failure modes"),
    ("System Design", "How do you support multiple tenants securely?", "Isolation strategies, per-tenant keys, RLS, noisy neighbours"),
    ("FDE", "A customer says 'we want AI'. How do you start?", "Discovery, problem framing, data readiness, success metrics, pilot scope"),
    ("FDE", "How do you scope a 6-week pilot?", "One workflow, measurable KPI, data access, security review, demo milestones"),
    ("FDE", "The demo fails in front of the customer. What do you do?", "Stay calm, fallback recording, explain, follow-up plan"),
    ("FDE", "How do you integrate an AI solution with a legacy .NET system?", "APIs, adapters, strangler pattern, contracts, auth"),
    ("FDE", "How do you prove business value?", "Baseline metrics, time saved, quality, adoption, ROI"),
    ("FDE", "The customer's security team blocks your solution. How do you respond?", "Threat model, controls, data flow, compliance mapping"),
    ("Behavioral", "Tell me about a complex production defect you solved.", "STAR; root cause; prevention"),
    ("Behavioral", "Tell me about a legacy modernization you led.", "STAR; trade-offs; stakeholder management"),
    ("Behavioral", "Why move into an AI FDE role after 18 years?", "Motivation, transferable skills, proof via projects"),
    ("Behavioral", "Tell me about a time you disagreed with an architecture decision.", "Data-driven argument, outcome, relationship"),
    ("Behavioral", "How do you learn a new technology quickly?", "This 90-day plan as evidence"),
]


def build_interview(wb):
    ws = wb.create_sheet("Interview Preparation")
    headers = ["#", "Category", "Question", "Strong Answer Should Cover", "Evidence From My Projects",
               "Confidence (1-5)", "Status", "Last Practiced", "Notes"]
    widths = [5, 14, 55, 50, 40, 11, 13, 13, 35]
    header(ws, 1, headers, widths)
    for i, (cat, q, cover) in enumerate(QUESTIONS, start=1):
        r = i + 1
        for col, v in enumerate([i, cat, q, cover, None, None, "Not Started", None, None], start=1):
            ws.cell(row=r, column=col, value=v)
        ws.cell(row=r, column=8).number_format = "dd-mmm-yy"
    last = len(QUESTIONS) + 1
    body(ws, 2, last, len(headers))
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:I{last}"
    status_validation(ws, f"G2:G{last}", ["Not Started", "In Progress", "Completed"])
    status_colors(ws, f"G2:G{last}")
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"F2:F{last}")
    ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="lessThanOrEqual", formula=["2"],
                                                            fill=PatternFill("solid", fgColor="FFC7CE")))
    ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="greaterThanOrEqual", formula=["4"],
                                                            fill=PatternFill("solid", fgColor="C6EFCE")))


# ---------------------------------------------------------------- Dashboard
def build_dashboard(wb, p1_rng, p2_rng):
    ws = wb.create_sheet("Dashboard", 1)
    title(ws, "Progress Dashboard", "All values are formulas - update statuses in the other sheets.")
    ws.sheet_view.showGridLines = False
    for col, w in zip("ABCDEFGH", [34, 16, 4, 10, 12, 12, 12, 30]):
        ws.column_dimensions[col].width = w

    E = f"'{PLAN}'!$E$2:$E${PLAN_LAST}"
    L = f"'{PLAN}'!$L$2:$L${PLAN_LAST}"
    D = f"'{PLAN}'!$D$2:$D${PLAN_LAST}"
    J = f"'{PLAN}'!$J$2:$J${PLAN_LAST}"
    N = f"'{PLAN}'!$N$2:$N${PLAN_LAST}"
    p1f, p1l = p1_rng
    p2f, p2l = p2_rng
    kpis = [
        ("Total learning sessions", f'=COUNTIF({E},"Learning")', "0"),
        ("Completed sessions", f'=COUNTIFS({E},"Learning",{L},"Completed")', "0"),
        ("In progress", f'=COUNTIFS({E},"Learning",{L},"In Progress")', "0"),
        ("Pending sessions", "=B4-B5", "0"),
        ("Blocked sessions", f'=COUNTIFS({E},"Learning",{L},"Blocked")', "0"),
        ("Overall completion %", "=IFERROR(B5/B4,0)", "0%"),
        ("Buffer / demo days completed (of 6)", f'=COUNTIFS({E},"Buffer",{L},"Completed")', "0"),
        ("Current program day", "=MAX(0,MIN(90,TODAY()-StartDate+1))", "0"),
        ("Sessions expected by today", f'=COUNTIFS({E},"Learning",{D},"<="&TODAY())', "0"),
        ("Schedule variance (+ ahead / - behind)", "=B5-B12", "+0;-0;0"),
        ("Planned learning hours", f'=SUMIF({E},"Learning",{J})', "0.0"),
        ("Actual hours logged", f"=SUM({N})", "0.0"),
        ("Project 1 tasks completed %", f"=IFERROR(COUNTIF('Project 1'!H{p1f}:H{p1l},\"Completed\")/COUNTA('Project 1'!C{p1f}:C{p1l}),0)", "0%"),
        ("Project 2 tasks completed %", f"=IFERROR(COUNTIF('Project 2'!H{p2f}:H{p2l},\"Completed\")/COUNTA('Project 2'!C{p2f}:C{p2l}),0)", "0%"),
        ("Interview questions practiced", "=COUNTIF('Interview Preparation'!G:G,\"Completed\")&\" / \"&(COUNTA('Interview Preparation'!C:C)-1)", "@"),
        ("Certifications passed", "=COUNTIF(Certifications!L:L,\"Passed\")", "0"),
    ]
    ws["A3"], ws["B3"] = "Metric", "Value"
    for c in ("A3", "B3"):
        ws[c].font, ws[c].fill = HDR_FONT, HDR_FILL
    for i, (label, formula, fmt) in enumerate(kpis, start=4):
        ws.cell(row=i, column=1, value=label).border = BORDER
        v = ws.cell(row=i, column=2, value=formula)
        v.number_format, v.border = fmt, BORDER
        v.font = Font(bold=True, size=12, color=NAVY)
        v.alignment = Alignment(horizontal="center")
    last_kpi = 3 + len(kpis)
    ws.conditional_formatting.add("B13", CellIsRule(operator="lessThan", formula=["0"], font=Font(bold=True, color="C00000")))
    ws.conditional_formatting.add("B13", CellIsRule(operator="greaterThanOrEqual", formula=["0"], font=Font(bold=True, color="00B050")))
    for cell in ("B9", "B16", "B17"):
        ws.conditional_formatting.add(cell, DataBarRule(start_type="num", start_value=0, end_type="num",
                                                        end_value=1, color="63BE7B"))

    # Weekly table
    wr = last_kpi + 3
    ws.cell(row=wr - 1, column=1, value="Weekly progress").font = Font(bold=True, size=12, color=NAVY)
    for col, h in enumerate(["Week", "Planned", "", "Completed", "% Complete"], start=1):
        if h:
            c = ws.cell(row=wr, column=col, value=h)
            c.font, c.fill = HDR_FONT, HDR_FILL
    W = f"'{PLAN}'!$B$2:$B${PLAN_LAST}"
    for w in range(1, 14):
        r = wr + w
        ws.cell(row=r, column=1, value=f"Week {w}")
        ws.cell(row=r, column=2, value=f'=COUNTIFS({W},{w},{E},"<>Rest")')
        ws.cell(row=r, column=4, value=f'=COUNTIFS({W},{w},{E},"<>Rest",{L},"Completed")')
        p = ws.cell(row=r, column=5, value=f"=IFERROR(D{r}/B{r},0)")
        p.number_format = "0%"
        for col in (1, 2, 4, 5):
            ws.cell(row=r, column=col).border = BORDER
    wl = wr + 13
    ws.conditional_formatting.add(f"E{wr + 1}:E{wl}", DataBarRule(start_type="num", start_value=0, end_type="num",
                                                                 end_value=1, color="5B9BD5"))

    chart = BarChart()
    chart.type, chart.grouping = "col", "clustered"
    chart.title = "Weekly sessions: planned vs completed"
    chart.y_axis.title, chart.x_axis.title = "Sessions", "Week"
    chart.add_data(Reference(ws, min_col=2, min_row=wr, max_row=wl), titles_from_data=True)
    chart.add_data(Reference(ws, min_col=4, min_row=wr, max_row=wl), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=wr + 1, max_row=wl))
    chart.height, chart.width = 9, 20
    ws.add_chart(chart, "J3")

    # Phase table
    pr = wl + 3
    ws.cell(row=pr - 1, column=1, value="Phase progress").font = Font(bold=True, size=12, color=NAVY)
    for col, h in enumerate(["Phase", "Planned", "", "Completed", "% Complete"], start=1):
        if h:
            c = ws.cell(row=pr, column=col, value=h)
            c.font, c.fill = HDR_FONT, HDR_FILL
    C = f"'{PLAN}'!$C$2:$C${PLAN_LAST}"
    for i, (_, _, name) in enumerate(PHASES, start=1):
        r = pr + i
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=f'=COUNTIFS({C},A{r},{E},"<>Rest")')
        ws.cell(row=r, column=4, value=f'=COUNTIFS({C},A{r},{E},"<>Rest",{L},"Completed")')
        p = ws.cell(row=r, column=5, value=f"=IFERROR(D{r}/B{r},0)")
        p.number_format = "0%"
        for col in (1, 2, 4, 5):
            ws.cell(row=r, column=col).border = BORDER
    pl = pr + len(PHASES)
    ws.conditional_formatting.add(f"E{pr + 1}:E{pl}", DataBarRule(start_type="num", start_value=0, end_type="num",
                                                                 end_value=1, color="63BE7B"))

    pchart = BarChart()
    pchart.type = "bar"
    pchart.title = "Phase completion %"
    pchart.add_data(Reference(ws, min_col=5, min_row=pr, max_row=pl), titles_from_data=True)
    pchart.set_categories(Reference(ws, min_col=1, min_row=pr + 1, max_row=pl))
    pchart.y_axis.scaling.min, pchart.y_axis.scaling.max = 0, 1
    pchart.y_axis.number_format = "0%"
    pchart.legend = None
    pchart.height, pchart.width = 8, 20
    ws.add_chart(pchart, "J22")
    ws.freeze_panes = "A4"


def main():
    wb = Workbook()
    build_start(wb)
    build_plan(wb)
    p1 = build_project(wb, "Project 1", "Project 1 - Enterprise Knowledge Assistant (RAG + pgvector)", P1_TASKS)
    p2 = build_project(wb, "Project 2", "Project 2 - Enterprise AI Operations Assistant (Agents + secure SQL + .NET)", P2_TASKS)
    build_milestones(wb)
    build_certs(wb)
    build_interview(wb)
    build_dashboard(wb, p1, p2)
    for ws in wb.worksheets:
        ws.sheet_properties.tabColor = TEAL if ws.title != "Dashboard" else NAVY
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
    wb.save(OUT)
    print(f"Saved: {OUT}")


if __name__ == "__main__":
    main()
