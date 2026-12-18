"""Bedrock calls for the simulation, with a hard token cap shared by the whole run.

Uses the call pattern verified in the hackathon account (boto3 bedrock-runtime
invoke_model, Claude Haiku 4.5 inference profile). Every call is charged to a
ledger file; once the cap is reached, BudgetExceeded is raised and nothing more
is sent.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

MODEL = os.environ.get("SIM_MODEL", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
REGION = "us-west-2"


class BudgetExceeded(RuntimeError):
    pass


class Ledger:
    def __init__(self, path: Path, max_input: int, max_output: int):
        self.path, self.max_input, self.max_output = path, max_input, max_output
        self.lock = threading.Lock()
        self.state = json.loads(path.read_text()) if path.exists() else {"input": 0, "output": 0, "calls": 0, "errors": 0}

    def check(self) -> None:
        if self.state["input"] >= self.max_input or self.state["output"] >= self.max_output:
            raise BudgetExceeded(f"token cap reached: {self.state}")

    def charge(self, inp: int, out: int, error: bool = False) -> None:
        with self.lock:
            self.state["input"] += inp
            self.state["output"] += out
            self.state["calls"] += 1
            self.state["errors"] += int(error)
            self.path.write_text(json.dumps(self.state))


class Claude:
    def __init__(self, ledger: Ledger, profile: str = "hackathon"):
        session = boto3.Session(profile_name=profile, region_name=REGION)
        self.client = session.client("bedrock-runtime", config=Config(read_timeout=120, retries={"max_attempts": 2}))
        self.ledger = ledger

    def ask(self, system: str, user: str, max_tokens: int = 2000) -> str:
        self.ledger.check()
        body = {"anthropic_version": "bedrock-2023-05-31", "max_tokens": max_tokens, "system": system,
                "messages": [{"role": "user", "content": user}]}
        for attempt in range(6):
            try:
                resp = self.client.invoke_model(modelId=MODEL, contentType="application/json",
                                                accept="application/json", body=json.dumps(body))
                out = json.loads(resp["body"].read())
                u = out.get("usage", {})
                self.ledger.charge(u.get("input_tokens", 0), u.get("output_tokens", 0))
                return "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
            except ClientError as e:
                code = e.response.get("Error", {}).get("Code", "")
                if code in ("ThrottlingException", "ServiceUnavailableException", "ModelNotReadyException") and attempt < 5:
                    time.sleep(5 * 2 ** attempt)
                    continue
                self.ledger.charge(0, 0, error=True)
                raise
        raise RuntimeError("unreachable")
