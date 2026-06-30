# Agent Tutorial Web Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Build a complete Chinese AI Agent development tutorial and responsive static documentation website.

**Architecture:** Keep the current Markdown-and-Python tutorial structure. Add a standalone static website with `index.html`, `assets/styles.css`, and `assets/app.js`, using no build tools and no external runtime dependencies.

**Tech Stack:** HTML, CSS, vanilla JavaScript, Markdown, Python unittest.

---

## File Structure

- Create `.gitignore`: exclude `.superpowers/`, Python caches, virtualenvs, and environment files.
- Modify `README.md`: add completeness analysis summary and static website entry instructions.
- Modify `docs/00-学习路线.md`: expand prerequisites, learning outcomes, routes, milestones, and practice plan.
- Modify `docs/01-AI-Agent基础概念.md`: add requirement analysis, model/API choice, prompt/context engineering, and production loop concepts.
- Modify `docs/02-纯Python从零实现Agent.md`: add loop control, error handling, state, and extension guidance.
- Modify `docs/03-DeepSeek-Agent实战.md`: add API configuration, model parameters, tool-call flow, streaming/structured-output notes, and troubleshooting.
- Modify `docs/04-LangChain-Agent实战.md`: add fit/non-fit cases, chain/tool/retriever composition, callbacks, and debugging.
- Modify `docs/05-LangGraph工作流Agent.md`: add state graph design, checkpoints, human approval, recovery, and common patterns.
- Modify `docs/06-工具调用与函数设计.md`: expand schema, validation, permissions, idempotency, audit, retries, and examples.
- Modify `docs/07-记忆系统.md`: expand memory types, storage, read/write policies, privacy, and evaluation.
- Modify `docs/08-RAG知识库Agent.md`: expand chunking, embedding, indexing, reranking, citations, freshness, and metrics.
- Modify `docs/09-多Agent协作.md`: expand collaboration protocols, supervisor/router patterns, conflict handling, and anti-patterns.
- Modify `docs/10-评估调试与安全.md`: expand trace, dataset design, regression tests, prompt injection, sandbox, and release gates.
- Modify `docs/11-部署与工程化.md`: expand architecture, queues, persistence, observability, secrets, cost, scaling, and checklist.
- Create `index.html`: responsive documentation website content.
- Create `assets/styles.css`: visual design and responsive layout.
- Create `assets/app.js`: menu toggle, active section highlighting, progress bar, and back-to-top behavior.

## Task 1: Repository Hygiene

**Files:**
- Create: `.gitignore`

- [x] **Step 1: Add ignore rules**

Create `.gitignore` with:

```gitignore
.superpowers/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.venv/
venv/
.env
.DS_Store
```

- [x] **Step 2: Verify ignored generated files are covered**

Run: `test -f .gitignore && rg -n "\\.superpowers|__pycache__|\\.env" .gitignore`

Expected: the command prints matching ignore rules and exits 0.

## Task 2: Complete Tutorial Markdown

**Files:**
- Modify: `README.md`
- Modify: `docs/00-学习路线.md`
- Modify: `docs/01-AI-Agent基础概念.md`
- Modify: `docs/02-纯Python从零实现Agent.md`
- Modify: `docs/03-DeepSeek-Agent实战.md`
- Modify: `docs/04-LangChain-Agent实战.md`
- Modify: `docs/05-LangGraph工作流Agent.md`
- Modify: `docs/06-工具调用与函数设计.md`
- Modify: `docs/07-记忆系统.md`
- Modify: `docs/08-RAG知识库Agent.md`
- Modify: `docs/09-多Agent协作.md`
- Modify: `docs/10-评估调试与安全.md`
- Modify: `docs/11-部署与工程化.md`

- [x] **Step 1: Expand README**

Add a short completeness analysis, local website instructions, and a production learning map.

- [x] **Step 2: Expand each chapter**

For every `docs/*.md` chapter, add concrete sections, checklists, examples, and production notes matching the file responsibility listed above.

- [x] **Step 3: Verify documentation consistency**

Run: `rg -n "OPENAI_API_KEY|OPENAI_MODEL|Responses API|TBD|TODO" README.md docs || true`

Expected: no `OPENAI_API_KEY`, `OPENAI_MODEL`, `Responses API`, `TBD`, or `TODO` appears in docs.

## Task 3: Build Static Responsive Website

**Files:**
- Create: `index.html`
- Create: `assets/styles.css`
- Create: `assets/app.js`
- Modify: `README.md`

- [x] **Step 1: Create static HTML page**

Create `index.html` with semantic sections:

```html
<main class="layout">
  <aside class="sidebar" aria-label="教程目录"></aside>
  <article class="content">
    <section id="overview"></section>
    <section id="coverage"></section>
    <section id="path"></section>
    <section id="chapters"></section>
    <section id="examples"></section>
    <section id="production"></section>
  </article>
</main>
```

The actual implementation should include complete Chinese content, links to Markdown chapters and examples, and code snippets for setup and running tests.

- [x] **Step 2: Create responsive CSS**

Create `assets/styles.css` with desktop sidebar layout and mobile single-column layout. Use no external fonts or libraries.

- [x] **Step 3: Create light JavaScript**

Create `assets/app.js` for mobile menu, active section links, reading progress, and back-to-top button.

- [x] **Step 4: Verify file references**

Run: `rg -n "assets/styles.css|assets/app.js|id=\"overview\"|id=\"production\"" index.html`

Expected: the command prints all four references.

## Task 4: Verification

**Files:**
- Test: `tests/test_deepseek_migration.py`
- Read: `index.html`

- [x] **Step 1: Run Python tests**

Run: `python -m unittest discover -s tests`

Expected: all tests pass.

- [x] **Step 2: Start a static server**

Run: `python -m http.server 8000`

Expected: server starts and serves `http://localhost:8000/index.html`.

- [x] **Step 3: Inspect the page**

Open `http://localhost:8000/index.html` and check:

- Desktop: sidebar is visible, content is readable, no overlap.
- Mobile viewport: navigation collapses, sections stack vertically, code blocks scroll horizontally.
- Links to `docs/*.md` and `examples/*/README.md` are present.

- [x] **Step 4: Stop the static server**

Stop the server process after inspection.
