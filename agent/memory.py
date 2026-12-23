"""Everything remembered during one conversation. Kept in Streamlit session state."""
import json
import uuid
from dataclasses import dataclass, field

GREETING = ("Hello! Welcome to Technobuzz Systems. I'm your virtual sales assistant. "
            "How can I help you today?")


def new_lead_id() -> str:
    return "TB-" + uuid.uuid4().hex[:10].upper()


@dataclass
class Conversation:
    lead_id: str = field(default_factory=new_lead_id)
    messages: list = field(default_factory=lambda: [{"role": "assistant", "content": GREETING}])
    lead: dict = field(default_factory=dict)
    summary: str = ""
    interest: str = "medium"
    awaiting_confirmation: bool = False
    submitted_snapshot: str = ""

    def add(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})

    def snapshot(self) -> str:
        return json.dumps(self.lead, sort_keys=True, ensure_ascii=False)

    def already_submitted(self) -> bool:
        return self.submitted_snapshot == self.snapshot()
