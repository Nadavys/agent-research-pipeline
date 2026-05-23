from models import ResearchPlan
from agents.base import LLMClient

_SYSTEM = """You are a research director. Decompose a topic into 3-5 focused sub-questions that together give comprehensive, non-overlapping coverage.

Each question must be independently answerable — a researcher tackling only that question should produce useful findings without needing answers from the other questions.

For each sub-question, provide a brief focus_area label capturing the research angle (e.g. "history", "technical details", "current state", "criticism", "future outlook", "use cases", "comparison").

Good decomposition example — Topic: "How HTTPS works":
  Q1: "What is the TLS handshake and how does it establish a secure connection?" [focus: mechanics]
  Q2: "What are TLS certificates, PKI, and certificate authorities?" [focus: trust model]
  Q3: "What are common HTTPS vulnerabilities and how are they mitigated?" [focus: security]

If user clarifications are provided, use them to prioritize which angles matter most."""


class PlannerAgent:
    def __init__(self, client: LLMClient):
        self.client = client

    def run(self, topic: str, clarifications: str = "") -> ResearchPlan:
        user = f"Topic: {topic}"
        if clarifications:
            user += f"\n\nUser clarifications:\n{clarifications}"
        user += "\n\nCreate a research plan."
        plan = self.client.chat_structured(
            system=_SYSTEM,
            user=user,
            schema=ResearchPlan,
        )
        plan.topic = topic
        return plan
