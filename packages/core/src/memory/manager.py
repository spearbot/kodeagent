from collections import defaultdict
from ..config.config import config
from ..models.models import MemoryEntry, Priority, MemorySummary
from ..util.parsing import estimate_tokens
from ..agent.planner import generate_summary


class MemoryManager:
    def __init__(self, max_tokens: int | None = None):
        self.max_tokens = max_tokens or config.agent.context_window
        self.entries: list[MemoryEntry] = []
        self.summaries: dict[str, MemorySummary] = {}
        self._token_cache: int | None = None

    def add(self, content: str, priority: Priority, tags: list[str] | None = None) -> MemoryEntry:
        entry = MemoryEntry(
            content=content,
            priority=priority,
            tags=tags or []
        )
        self.entries.append(entry)
        self._token_cache = None

        if self._estimate_tokens() > config.agent.memory_compression_threshold:
            self._compress()

        return entry

    def get_context(self, query: str | None = None) -> str:
        critical = [e.to_context_snippet() for e in self.entries
                   if e.priority == Priority.CRITICAL]

        high = [e.to_context_snippet() for e in self.entries
               if e.priority == Priority.HIGH]

        relevant_summaries = []
        if query:
            for tag, summary in self.summaries.items():
                if tag in query or any(t in query for t in tag.split(':')):
                    relevant_summaries.append(summary.to_context_snippet())
        else:
            relevant_summaries = [s.to_context_snippet()
                                 for s in list(self.summaries.values())[-5:]]

        context_parts = critical + high + relevant_summaries

        combined = "\n".join(context_parts)
        if estimate_tokens(combined) > self.max_tokens * 0.8:
            recent = critical[-10:] + high[-10:]
            combined = "\n".join(recent)

        return combined

    def _compress(self) -> None:
        low_priority = [e for e in self.entries if e.priority == Priority.LOW]
        grouped: dict[str, list[MemoryEntry]] = defaultdict(list)

        for entry in low_priority:
            primary_tag = entry.tags[0] if entry.tags else "untagged"
            grouped[primary_tag].append(entry)

        for tag, entries in grouped.items():
            if len(entries) >= 3:
                contents = [e.content for e in entries]
                summary_text = generate_summary(contents)
                self.summaries[tag] = MemorySummary(
                    tag_group=tag,
                    summary=summary_text,
                    entry_count=len(entries),
                    time_range=(entries[0].timestamp, entries[-1].timestamp)
                )

        self.entries = [e for e in self.entries if e.priority != Priority.LOW]
        self._token_cache = None

    def _estimate_tokens(self) -> int:
        if self._token_cache is not None:
            return self._token_cache

        total = sum(e.estimate_tokens() for e in self.entries)
        total += sum(len(s.summary) // 4 for s in self.summaries.values())
        self._token_cache = total
        return total

    def clear(self) -> None:
        self.entries.clear()
        self.summaries.clear()
        self._token_cache = None
