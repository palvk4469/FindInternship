"""robots.txt matching with `*` and `$` wildcards (Google/RFC 9309 semantics).

The stdlib `urllib.robotparser` ignores wildcards, which would make FindIntern fetch pages
that sites like Internshala explicitly disallow (`Disallow: /*?*`).
"""

import re
from dataclasses import dataclass, field


@dataclass
class _Group:
    agents: list[str] = field(default_factory=list)
    rules: list[tuple[bool, str]] = field(default_factory=list)  # (allow, pattern)


def _to_regex(pattern: str) -> re.Pattern[str]:
    anchored = pattern.endswith("$")
    body = re.escape(pattern.rstrip("$")).replace(r"\*", ".*")
    return re.compile(body + ("$" if anchored else ""))


class RobotsPolicy:
    def __init__(self, text: str) -> None:
        self.groups: list[_Group] = []
        current: _Group | None = None
        last_was_agent = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, value = (part.strip() for part in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if current is None or not last_was_agent:
                    current = _Group()
                    self.groups.append(current)
                current.agents.append(value.lower())
                last_was_agent = True
                continue
            last_was_agent = False
            if current is not None and key in ("allow", "disallow") and value:
                current.rules.append((key == "allow", value))

    def _rules_for(self, agent: str) -> list[tuple[bool, str]]:
        agent = agent.lower()
        specific = [g for g in self.groups if any(a != "*" and a in agent for a in g.agents)]
        chosen = specific or [g for g in self.groups if "*" in g.agents]
        return [rule for g in chosen for rule in g.rules]

    def allowed(self, agent: str, path: str) -> bool:
        """Longest matching rule wins; on a tie, Allow wins."""
        best: tuple[int, bool] | None = None
        for allow, pattern in self._rules_for(agent):
            if _to_regex(pattern).match(path):
                length = len(pattern)
                if best is None or length > best[0] or (length == best[0] and allow):
                    best = (length, allow)
        return True if best is None else best[1]
