# OpenWeaver: Autonomous GitHub Issue Solver and Pull Request Generation System

OpenWeaver is an autonomous software engineering platform that investigates GitHub issues, constructs a repository-aware code knowledge graph, retrieves relevant context using hybrid search, generates and validates patches through a multi-agent workflow, and prepares pull requests with change evaluations.

---

![OpenWeaver Multi-Agent Flow](flow.png)

---

## Technical Features

* **AST-Based Repository Parsing**: Analyzes repository files into Abstract Syntax Trees (AST) using tree-sitter, mapping modules, classes, and function declarations into structural components.
* **Hybrid Vector & Keyword Retrieval**: Executes parallel dense vector similarity searches (using Gemini embeddings) and sparse keyword searches over index tables in PostgreSQL, merging results using Reciprocal Rank Fusion (RRF).
* **Multi-Agent Validation Loop**: Orchestrates code correction using a feedback loop that runs patches in an isolated sandbox, executing unit tests and security scans (`bandit`), then feeds stdout/stderr tracebacks back to the Engineer node on failure.
* **Isolated Sandbox Execution**: Runs tests in an ephemeral workspace using clean virtual environment interpreters, preventing script side-effects and path resolution failures.
* **Browser-Scoped Credential Vault**: Implements a strict Bring Your Own Key (BYOK) architecture where API keys and tokens are stored in the client browser's local storage and sent via request headers, preventing server-side credential persistence.

---

## The LangGraph Swarm Architecture

OpenWeaver orchestrates code correction using a 6-node multi-agent state machine. Agents pass a shared memory state to one another, executing conditional routing based on validation checks:

1. **Planner**: Analyzes the raw GitHub issue and writes a high-level architectural resolution plan.
2. **Retriever**: Translates the plan into database queries, executing the RRF search against Supabase to fetch the exact required code chunks.
3. **Engineer**: Consumes the retrieved context and drafts the Python code patch.
4. **Reviewer**: A senior oversight node that inspects the patch for syntax and logic boundaries. Rejects and routes back to the Engineer if code standards are not met.
5. **Tester**: Creates an ephemeral local environment, writes unit tests for the patch, and executes them live alongside a `bandit` security scan. Feeds raw traceback logs back to the Engineer for self-correction if tests fail.
6. **PR Architect**: Once approved by the Reviewer and Tester, this node uses the GitHub API to create a new branch, commit the patch, and generate a structured Pull Request.

---

## Tech Stack

* **Backend**: Python 3.11+, FastAPI, LangGraph, LangChain, PyGithub, Tree-sitter.
* **Frontend**: Next.js 15 (App Router), Tailwind CSS, TypeScript, Framer Motion, Lucide Icons.
* **Database**: PostgreSQL (Supabase), pgvector.
* **LLM Providers**: Google Generative AI (Gemma models, Gemini embeddings).

---

## Prerequisites

Ensure the following tools are installed locally:

* **Python**: v3.11+
* **Node.js**: v20+
* **Database**: Supabase PostgreSQL database instance with the `vector` extension enabled.

---

## Getting Started

### 1. Database Setup

Ensure you have a Supabase project running. Open your Supabase SQL Editor, read the queries in [schema.sql](schema.sql) at the root of this project, and run them to establish the tables (`repositories`, `files`, `chunks`) and the vector search RPC function (`match_chunks`).

### 2. Start FastAPI Backend

Navigate to the [backend/](backend/) directory, set up your environment, and start the API server:

```bash
cd backend

# Create and activate virtual environment
python -m venv venv

# On Windows:
.\venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate
```

Install backend dependencies mapped inside [requirements.txt](backend/requirements.txt):

```bash
pip install -r requirements.txt
```

Create a `.env` file in the [backend/](backend/) folder with your Supabase credentials:

```env
SUPABASE_URL="https://your-project-id.supabase.co"
SUPABASE_KEY="your-service-role-key"
```

Start the Uvicorn development server from [main.py](backend/app/main.py) (listens on port `8000`):

```bash
uvicorn app.main:app --reload
```

### 3. Start Next.js Frontend

Navigate to the [frontend/](frontend/) directory, install packages, and launch the dev server:

```bash
cd ../frontend
npm install
npm run dev
```

The frontend starts on [http://localhost:3000](http://localhost:3000) and routes backend requests directly to the FastAPI server on port `8000`.

Create a `.env.local` file in the [frontend/](frontend/) folder with your backend server URL if you need to override the default API location.

---

## Directory Architecture

```
openweaver/
├── backend/
│   ├── app/
│   │   ├── agents/      # LangGraph state machine definitions and agent nodes
│   │   ├── api/         # FastAPI endpoint routers and requests controllers
│   │   ├── core/        # Core settings configurations and parser rules
│   │   ├── db/          # Supabase database connections and repository adapters
│   │   └── main.py      # FastAPI entry point
│   ├── tests/           # Integration tests for nodes, APIs, and retrieval logic
│   └── requirements.txt # Python dependency mappings
├── frontend/
│   ├── src/
│   │   ├── app/         # Next.js App Router pages and global layouts
│   │   ├── components/  # Console visualizers and terminal log monitors
│   │   ├── hooks/       # local storage client vault states (useCredentials)
│   │   └── lib/         # API fetch libraries connecting to FastAPI
│   └── package.json     # Node scripts and UI dependencies
├── schema.sql           # Database schema tables and similarity search RPC
└── README.md            # Project documentation
```

You can view the directory structure directly by navigating to:

* [backend/app/agents/](backend/app/agents/) — Agent node logic
* [backend/app/api/](backend/app/api/) — Router and controller endpoints
* [backend/app/db/](backend/app/db/) — Client database integrations
* [backend/tests/](backend/tests/) — Pytest suite integration tests
* [frontend/src/app/](frontend/src/app/) — Next.js layout and pages
* [frontend/src/components/](frontend/src/components/) — Monitor visualizers and components

---

## Security Model (Sandbox & Credential Privacy)

Executing untrusted code and storing developer credentials require strict isolation protocols.

### 1. Sandbox Isolation (Safety & Containment)

* **Ephemeral Environments**: The Tester agent creates a temporary directory for each evaluation run, isolating target files from the parent project.
* **Interpreter Matching**: Test scripts are run using `sys.executable` to guarantee that sandbox code executes inside the active virtual environment rather than the global host space.
* **Conflict Prevention**: Standard library naming conflicts (e.g., a file named `math.py`) are bypassed by loading modules dynamically using `importlib.util` instead of normal Python imports, preventing built-in modules from being hijacked.

### 2. Client-Side BYOK Vault (Zero Server Storage)

* **Local Storage Isolation**: Credentials (Gemini API keys and GitHub personal access tokens) are saved strictly inside the client's browser using local storage.
* **Memory-Only Lifecycle**: The server has no database tables or persistent logs for tokens. The frontend passes these values in the request payload on submission, and the backend utilizes them strictly in memory for the duration of the API call.

---

## Interactive Walkthrough: Running a Test Resolution

Once both backend and frontend servers are running, follow these steps to simulate resolving an issue:

1. **Configure Credentials**: Open the client dashboard at [http://localhost:3000](http://localhost:3000). In the sidebar vault, input your Gemini API Key and GitHub Personal Access Token, then click **Save**.
2. **Submit Target Issue**: Paste the URL of a target GitHub issue (e.g., `https://github.com/owner/repo/issues/1`) along with its title and body, then click **Launch Swarm**.
3. **Monitor State Transition**: Observe the steps changing states in the dashboard console. Watch the terminal logs display the initialization of each phase, starting from the Planner down to the Reviewer.
4. **Observe Test Sandboxing**: When the pipeline enters the Tester phase, the terminal output will print the results of the local unit tests and the `bandit` security scans run inside the temporary directory.
5. **Review the Output**: Once the run completes, scroll down to inspect the proposed code patch diff, the resolution plan, and the link to the opened pull request generated on GitHub.

---

## Limitations & Boundary Conditions

OpenWeaver is an early-stage experimental prototype. Keep the following boundary conditions in mind when running the swarm:

* **Language Scope Constraints**: At this moment, the AST parsing pipelines, test runtime generators, and retrieval heuristics are heavily optimized strictly for Python on the backend and JavaScript/TypeScript (Next.js/React) on the frontend. Running the swarm against compiled languages (like Java, C++, or Go) will result in sandbox execution or retrieval failures.
* **API Rate Limits (429 Exhaustion)**: Because the LangGraph state machine executes multi-turn loops passing heavy token context back and forth between 6 separate agents, running OpenWeaver on Free-Tier API keys (e.g., Gemini Free Tier) will rapidly hit rate limits or exhaustion blocks. A paid-tier API key or higher quota limit is strongly recommended for seamless pipelines.
* **Mandatory Human Review**: OpenWeaver is an autonomous AI assistant, meaning it is still subject to context hallucinations or sandbox edge-case failures. Never auto-merge generated PRs. All pipeline outputs must undergo strict human code review before being integrated into production branches.

---

## About the Project & Contributing

This project was originally built on a trial basis to explore and establish comfort with advanced Agentic AI workflows, LangGraph orchestration, and autonomous CI/CD pipelines.

Because it is in its early stages, community contributions are highly encouraged. If you are interested in extending language support (e.g., adding Rust or Go AST parsers), implementing multi-platform model fallbacks (Claude, OpenAI), or improving the sandbox security via Docker, your pull requests and forks are welcome.