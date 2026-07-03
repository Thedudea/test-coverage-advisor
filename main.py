"""
Test Coverage Advisor
An orchestrator agent that hires four specialized sub-agents to analyze
source code and identify untested logic, suggest concrete test cases,
assess risk, and validate the recommendations against the actual code.
"""

import os
import json
import re
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Test Coverage Advisor")

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "llama-3.3-70b-versatile"


class CodeRequest(BaseModel):
    code: str
    language: str = "python"
    existing_tests: str = ""


def clean_json_string(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines).strip()
    return text


def call_groq(system_prompt: str, user_prompt: str, expect_json: bool = True) -> str:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=1500,
    )
    raw = response.choices[0].message.content
    return clean_json_string(raw) if expect_json else raw.strip()


def dict_to_readable_text(d: dict) -> str:
    lines = []
    for key, value in d.items():
        label = key.replace("_", " ").capitalize()
        if isinstance(value, list):
            if not value:
                continue
            lines.append(f"{label}:")
            for item in value:
                if isinstance(item, dict):
                    item_str = ", ".join(f"{k}: {v}" for k, v in item.items())
                    lines.append(f"  - {item_str}")
                else:
                    lines.append(f"  - {item}")
        else:
            lines.append(f"{label}: {value}")
    return "\n".join(lines) if lines else "No data."


# ---------- Agent 1: Coverage Gap Analyzer ----------
def coverage_gap_agent(code: str, language: str, existing_tests: str) -> dict:
    system = """You are a Coverage Gap Analyzer Agent. Given source code and any existing
    tests, identify which functions/methods have NO corresponding test coverage.
    Only list functions/methods that actually appear in the given code.
    Return ONLY JSON: {"untested_functions": [], "partially_tested_functions": [], "fully_tested_functions": []}"""

    result = call_groq(
        system,
        f"Language: {language}\n\nSource Code:\n{code}\n\nExisting Tests (if any):\n{existing_tests}"
    )
    try:
        return json.loads(result)
    except:
        return {"raw_analysis": result}


# ---------- Agent 2: Risk Assessor ----------
def risk_assessor_agent(code: str, gap_analysis: dict) -> dict:
    system = """You are a Risk Assessor Agent. For each untested function listed, assess
    the risk level of it remaining untested (critical, high, medium, low) based on
    factors like: does it handle money/auth/data mutation, is it complex (branches/loops),
    is it called by other critical code.
    Return ONLY JSON: {"risk_ratings": [{"function": "", "risk_level": "", "reason": ""}]}"""

    result = call_groq(
        system,
        f"Source Code:\n{code}\n\nUntested Functions:\n{json.dumps(gap_analysis.get('untested_functions', []))}"
    )
    try:
        return json.loads(result)
    except:
        return {"raw_risk": result}


# ---------- Agent 3: Test Case Generator (plain text format, not JSON) ----------
def test_generator_agent(code: str, language: str, gap_analysis: dict) -> str:
    system = """You are a Test Case Generator Agent. Write concrete, runnable test code
    (using pytest for Python, jest for JavaScript/TypeScript, or the standard testing
    framework for the given language) for the untested functions listed.
    Include at least one happy-path and one edge-case test per function.

    Format your response EXACTLY like this, with no extra commentary:

    ### FUNCTION: <function_name>
    <test code here>

    ### FUNCTION: <next_function_name>
    <test code here>

    Do not use JSON. Do not use markdown code fences. Just plain text in the format above."""

    untested = gap_analysis.get("untested_functions", [])
    result = call_groq(
        system,
        f"Language: {language}\n\nSource Code:\n{code}\n\nUntested Functions:\n{json.dumps(untested)}",
        expect_json=False,
    )
    return result


# ---------- Agent 4: Validator ----------
def validator_agent(code: str, gap_analysis: dict) -> dict:
    system = """You are a Validator Agent. Fact-check the list of untested functions
    against the ORIGINAL source code. Remove any function name that does not actually
    exist in the given code. Do not invent new functions.
    Return ONLY JSON: {"confirmed_untested_functions": [], "removed_claims": []}"""

    result = call_groq(
        system,
        f"Source Code:\n{code}\n\nClaimed Untested Functions:\n{json.dumps(gap_analysis.get('untested_functions', []))}"
    )
    try:
        return json.loads(result)
    except:
        return {"raw_validation": result}


# ---------- Orchestrator ----------
@app.post("/analyze")
def analyze_coverage(request: CodeRequest):
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="code cannot be empty")

    gap_analysis = coverage_gap_agent(request.code, request.language, request.existing_tests)
    risk = risk_assessor_agent(request.code, gap_analysis)
    tests_text = test_generator_agent(request.code, request.language, gap_analysis)
    validation = validator_agent(request.code, gap_analysis)

    if "confirmed_untested_functions" in validation:
        gap_analysis["untested_functions"] = validation["confirmed_untested_functions"]

    removed_claims = validation.get("removed_claims", [])
    validation_text = (
        "\n".join(f"- {c}" for c in removed_claims)
        if removed_claims else "No inaccurate claims detected."
    )

    return {
        "coverage_gap_analysis": dict_to_readable_text(gap_analysis),
        "risk_assessment": dict_to_readable_text(risk),
        "suggested_tests": tests_text if tests_text.strip() else "No test suggestions generated.",
        "validation_notes": validation_text,
    }


@app.get("/")
def health_check():
    return {"status": "Test Coverage Advisor is running"}
