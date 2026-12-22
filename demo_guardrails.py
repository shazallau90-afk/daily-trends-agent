from guardrails import Guard, GuardrailError

def demo(title, fn):
    print(f"\n=== {title} ===")
    try:
        fn()
    except GuardrailError as e:
        print("Guardrail triggered:", e)

def step_limit():
    g = Guard()
    for _ in range(100):
        g.check_step()

def tool_list():
    Guard().check_tool("delete_files")

def cost_cap():
    Guard().add_usage(5_000_000, 5_000_000)

def approval():
    ok = Guard().approve("publish_digest", {"file": "digests/test.md"})
    print("Approved" if ok else "Rejected, digest NOT published")

demo("1. Step limit", step_limit)
demo("2. Allowed tools", tool_list)
demo("3. Cost cap", cost_cap)
demo("4. Human approval", approval)