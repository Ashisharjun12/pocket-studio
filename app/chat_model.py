"""One chat checkpoint per deployment, shared by setup, llama.cpp and FastAPI."""
import os
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class ChatModel:
    id: str
    label: str
    filename: str
    source: str
    size: int
    sha256: str


STANDARD = ChatModel(
    "qwen2.5-1.5b", "Qwen 2.5 · 1.5B Instruct", "chat.gguf",
    "Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/"
    "qwen2.5-1.5b-instruct-q4_k_m.gguf",
    1117320736, "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
)
ABLITERATED = ChatModel(
    "qwen2.5-1.5b-abliterated", "Qwen 2.5 · 1.5B Abliterated", "chat-abliterated.gguf",
    "captainNemasis/Qwen2.5-1.5B-Uncensored-Abliterated-GGUF/resolve/"
    "8d64db0f3190669c878a316c0643749ed8e64c54/Qwen2.5-1.5B-Uncensored-Abliterated-Q4_K_M.gguf",
    986048160, "a06de3b86dfc8fba3e4d5bfa463bfbc3650a8893ad132f3504613c0d314877cd",
)
VARIANTS = {"standard": STANDARD, "abliterated": ABLITERATED}
try:
    ACTIVE = VARIANTS[os.getenv("CHAT_VARIANT", "abliterated")]
except KeyError as error:
    raise ValueError("CHAT_VARIANT must be standard or abliterated") from error


if __name__ == "__main__":
    binary = "/opt/llama/llama-server"
    os.execv(binary, [binary, "-m", f"/models/{ACTIVE.filename}", "--alias", ACTIVE.id, *sys.argv[1:]])
