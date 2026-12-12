from dataclasses import dataclass


@dataclass
class CurrentUser:
    id: str
    email: str
    token: str | None = None
    demo: bool = False
    full_name: str = ""
