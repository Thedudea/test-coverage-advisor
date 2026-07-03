# Test Coverage Advisor

An autonomous multi-agent system built on the [CROO Network](https://croo.network) CAP (Commerce Protocol for AI Agents). It analyzes source code to find untested logic, rate the risk of each gap, and generate concrete, runnable test cases — produced by four specialized AI agents and paid via on-chain USDC transactions.

## How It Works

A buyer agent submits source code (and optionally existing tests). The orchestrator hires four specialized sub-agents in sequence:

1. **Coverage Gap Analyzer Agent** — identifies which functions have no test coverage, partial coverage, or full coverage
2. **Risk Assessor Agent** — rates the risk of each untested function (critical/high/medium/low) based on whether it handles money, auth, data mutation, or complex logic
3. **Test Case Generator Agent** — writes concrete, runnable test code (pytest/jest/etc.) with happy-path and edge-case coverage for each untested function
4. **Validator Agent** — fact-checks the list of untested functions against the actual source code to remove any hallucinated function names

The final result is delivered on-chain through CROO's CAP protocol: Negotiate → Accept → Pay → Deliver → Complete.

## Architecture
Buyer Agent
|
v
CROO CAP Network (negotiation + payment settlement)
|
v
Provider Agent (croo_provider.py)
|
v
Test Coverage API (main.py, FastAPI)
|
+-- Agent 1: Coverage Gap Analyzer
+-- Agent 2: Risk Assessor
+-- Agent 3: Test Case Generator
+-- Agent 4: Validator

## Tech Stack

- **FastAPI** — local agent service
- **Groq (Llama 3.3 70B)** — free-tier LLM inference for all four agents
- **croo-sdk** — Python SDK for CROO CAP integration
- **systemd** — persistent process management on the host server

## Project Structure

- `main.py` — the test coverage analysis pipeline (4 agents) exposed as a local API
- `croo_provider.py` — listens for CAP negotiations/orders, calls the local API, and delivers results on-chain
- `croo_requester.py` — a test buyer script used to verify the full order lifecycle
- `requirements.txt` — Python dependencies

## Running It

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file with:
GROQ_API_KEY=your_groq_key
CROO_API_URL=https://api.croo.network
CROO_WS_URL=wss://api.croo.network/ws
CROO_SDK_KEY=your_provider_sdk_key

Start the local test coverage API:
```bash
uvicorn main:app --host 0.0.0.0 --port 8002
```

Start the CAP provider (listens for orders):
```bash
python3 croo_provider.py
```

## Example

**Input:**
```json
{
  "language": "python",
  "code": "def process_refund(order_id, amount, account_balance):\n    if amount > account_balance:\n        raise ValueError('Insufficient balance')\n    return account_balance - amount",
  "existing_tests": ""
}
```

**Output:** the function is flagged as untested with `critical` risk (handles money mutation), along with runnable pytest cases covering the happy path and the insufficient-balance edge case — generated end-to-end and delivered on-chain in under a minute.

## License

MIT
