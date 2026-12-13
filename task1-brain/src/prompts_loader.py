from dataclasses import dataclass
from pathlib import Path

from config import settings


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: str
    model_role: str
    body: str

    def render(self, **kwargs: str) -> str:
        text = self.body
        for key, value in kwargs.items():
            text = text.replace(f"{{{{{key}}}}}", value)
        return text


def load_prompt(prompt_name: str, prompts_dir: Path | None = None) -> PromptTemplate:
    """Load a versioned prompt markdown file with frontmatter."""
    base = prompts_dir or settings.prompts_dir
    path = base / f"{prompt_name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")

    raw = path.read_text(encoding="utf-8")
    version = prompt_name
    model_role = "standard"
    body = raw

    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            header, body = parts[1], parts[2].lstrip("\r\n")
            for line in header.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    k = k.strip()
                    v = v.strip()
                    if k == "version":
                        version = v
                    elif k == "model_role":
                        model_role = v

    return PromptTemplate(
        name=prompt_name,
        version=version,
        model_role=model_role,
        body=body,
    )
