import os
import sys

class GuardrailError(Exception):
    pass

MAX_STEPS = int(os.getenv("MAX_STEPS", 6))
MAX_COST_USD = float(os.getenv("MAX_COST_USD", 0.05))
ALLOWED_TOOLS = {"fetch_trends", "gemini_pick", "publish_digest"}
APPROVAL_REQUIRED = {"publish_digest"}

# Apne model ki pricing se update karo (USD per 1M tokens)
PRICE_IN = 0.10
PRICE_OUT = 0.40


class Guard:
    def __init__(self):
        self.steps = 0
        self.cost = 0.0

    def check_step(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise GuardrailError(f"STEP LIMIT: {MAX_STEPS} steps cross ho gaye")

    def check_tool(self, name):
        if name not in ALLOWED_TOOLS:
            raise GuardrailError(f"TOOL BLOCKED: '{name}' allowed list mein nahi hai")

    def add_usage(self, in_tokens, out_tokens):
        self.cost += (in_tokens * PRICE_IN + out_tokens * PRICE_OUT) / 1_000_000
        if self.cost > MAX_COST_USD:
            raise GuardrailError(
                f"COST CAP: ${self.cost:.4f} > ${MAX_COST_USD}"
            )

    def approve(self, name, args):
        if name not in APPROVAL_REQUIRED:
            return True
        print(f"\nAPPROVAL NEEDED: {name} {args}")
        if not sys.stdin.isatty():
            # Scheduled run: sirf tab allow jab workflow mein AUTO_APPROVE=1 set ho
            ok = os.getenv("AUTO_APPROVE") == "1"
            print("Non-interactive run:", "auto-approved" if ok else "auto-denied")
            return ok
        return input("Approve? (y/n): ").strip().lower() == "y"