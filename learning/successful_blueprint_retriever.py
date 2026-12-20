from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Set

TOKEN_PATTERN = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


@dataclass
class IndexedBlueprintExample:
    engine_id: str
    prompt: str
    blueprint_json: Dict[str, Any]
    tokens: Set[str]


@dataclass
class RetrievedExample:
    prompt: str
    blueprint_json: Dict[str, Any]
    similarity_score: float


class SuccessfulBlueprintRetriever:
    def __init__(self, max_examples: int = 3, max_prompt_chars: int = 2400) -> None:
        self.max_examples = max(1, max_examples)
        self.max_prompt_chars = max(300, max_prompt_chars)
        self._index_by_engine: Dict[str, List[IndexedBlueprintExample]] = {}

    @staticmethod
    def _tokenize(text: str) -> Set[str]:
        return {tok.lower() for tok in TOKEN_PATTERN.findall(text) if len(tok) > 1}

    def add_example(self, engine_id: str, prompt: str, blueprint_json: Dict[str, Any]) -> None:
        entry = IndexedBlueprintExample(
            engine_id=engine_id,
            prompt=prompt.strip(),
            blueprint_json=blueprint_json,
            tokens=self._tokenize(prompt),
        )
        self._index_by_engine.setdefault(engine_id, []).append(entry)

    def retrieve(self, engine_id: str, query_prompt: str) -> List[RetrievedExample]:
        candidates = self._index_by_engine.get(engine_id, [])
        if not candidates:
            return []
        q_tokens = self._tokenize(query_prompt)
        scored: List[RetrievedExample] = []
        for item in candidates:
            if not q_tokens or not item.tokens:
                score = 0.0
            else:
                overlap = len(q_tokens.intersection(item.tokens))
                union = len(q_tokens.union(item.tokens))
                score = round(overlap / max(1, union), 4)
            scored.append(RetrievedExample(item.prompt, item.blueprint_json, score))
        scored.sort(key=lambda r: r.similarity_score, reverse=True)
        return scored[: self.max_examples]

    def build_few_shot_context(self, engine_id: str, query_prompt: str) -> str:
        examples = self.retrieve(engine_id, query_prompt)
        if not examples:
            return ""
        chunks: List[str] = ["أمثلة مرجعية لمخططات ناجحة سابقة لنفس المحرك:"]
        total_len = len(chunks[0])
        for idx, ex in enumerate(examples, start=1):
            bp_str = json.dumps(ex.blueprint_json, ensure_ascii=False)
            block = f"- مثال {idx}: الطلب: {ex.prompt}\n  المخطط: {bp_str}"
            if total_len + len(block) + 2 > self.max_prompt_chars:
                break
            chunks.append(block)
            total_len += len(block) + 2
        return "\n".join(chunks) if len(chunks) > 1 else ""
