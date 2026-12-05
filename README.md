# CritiGuard AI
Criticality-aware automation analysis for the Prompt Automation Challenge (Gemini + LangChain).

## Quick start
- **Windows:** double-click `start.bat`
- **Mac/Linux:** `./start.sh`

First run: it creates a virtual environment, installs dependencies, asks for your free Gemini key
(https://aistudio.google.com, saved only to the local `.env`), runs the tests, checks the Gemini
connection, then opens the app at http://localhost:8501 (API docs at http://localhost:8000/docs).
Press Enter at the key prompt to run in offline demo mode.

## How it works
sanitize (length, control chars, PII masking, injection flags) -> deterministic criticality rules
(the LLM can only raise the level; floors: e-commerce medium, medical high) -> LangChain chain
`ChatPromptTemplate | ChatGoogleGenerativeAI.with_structured_output(Schema, method="json_schema")`
-> Pydantic validation (exactly 5 pros/5 cons; 5 points x 3 levels, no repeated points, valid
knowledge-base ids) with bounded retries and repair hints -> code-level safety policy (clinical
decisions are always `not_safe_to_automate`) -> report. If Gemini fails (for example a 503), the
API returns a degraded, rule-based answer instead of an error.

## Judging criteria
| Criterion | Where |
|---|---|
| Coding style | modular `src/critiguard/`, type hints, ruff-clean, docstrings |
| Error handling | `exceptions.py`, `llm.py` (bounded retry, error mapping), `orchestrator.py` (degrade) |
| LangChain usage | `llm.py`: `ChatPromptTemplate`, LCEL `|`, `with_structured_output` |
| Secure coding | `.env` keys, `safety.py` (PII, injection), rate limit, safe errors, no tools for the model |

## Tested live (Gemini)
E-commerce, medical administrative, medical clinical (refused as not safe to automate), quantum
comparison, PII masking and prompt-injection flagging all produced valid reports. `pytest`: all
tests pass offline.

## Known limitations (honest)
- Quantum knowledge-base entries are marked `needs_verification`; verify their sources.
- Gemini can still add details beyond the knowledge base; the prompt forbids it but code cannot fully check it.
- Not built: SQLite history, promptfoo suite, Presidio (regex PII masking is used), LLM second-opinion classifier.
- Educational tool. Not medical advice, not a certified medical device. Free-tier Gemini can return temporary 503 errors.
