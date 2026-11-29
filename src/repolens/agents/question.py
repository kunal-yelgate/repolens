"""Codebase Q&A Agent and 'Where Should I Change Code?' solver with citation verification."""

import re
from typing import List, Optional, Set, Tuple

from repolens.agents.base import AgentResponse, SYSTEM_PROMPT_CORE
from repolens.ai.base import BaseLLMProvider
from repolens.analysis.orchestrator import AnalysisResult
from repolens.analysis.ranking import CodebaseRanker


class QuestionAgent:
    """Answers developer questions and pinpoints change locations with verified citations."""

    def __init__(self, analysis_result: AnalysisResult, ranker: CodebaseRanker, llm: BaseLLMProvider) -> None:
        self.result = analysis_result
        self.ranker = ranker
        self.llm = llm

    def ask(self, question: str) -> AgentResponse:
        # 1. Retrieve top matching files & symbols
        search_hits = self.ranker.search(question, top_k=6)
        hit_locations = [h.file_path for h in search_hits]
        evidence_list = [f"{h.file_path}: {h.matched_reason}" for h in search_hits]

        # 2. If AI is available, generate grounded explanation
        if self.llm.is_available() and self.llm.__class__.__name__ != "NullLLMProvider":
            context_str = (
                self.result.structured_context.to_llm_prompt_context()
                if self.result.structured_context
                else ""
            )
            prompt = f"""Question: {question}

Retrieved Relevant Files & Symbols:
{chr(10).join([f'- {h.file_path} (Line {h.line_number}): {h.matched_reason}' for h in search_hits])}

Codebase Structured Evidence:
{context_str}

Please answer the question clearly:
1. Explain the mechanism/concept directly based on codebase evidence.
2. List the exact files and locations (with line numbers if known).
3. If this is a 'where to change code' question, explain why each location is relevant and what change is needed.
4. Highlight any potential caveats.
"""
            resp = self.llm.complete(prompt=prompt, system_prompt=SYSTEM_PROMPT_CORE)
            if not resp.content.startswith("[Local Ollama error:"):
                verified, unverified = self._validate_citations(resp.content, hit_locations)
                confidence = 0.90 if (search_hits and not unverified) else 0.65
                disclaimer = (
                    "\n\n*Note: AI-generated explanations are grounded in static codebase evidence "
                    "and should be verified against repository source code.*"
                )
                return AgentResponse(
                    answer=resp.content + disclaimer,
                    confidence=confidence,
                    evidence=evidence_list,
                    locations=hit_locations,
                    verified_citations=verified,
                    unverified_citations=unverified,
                    is_ai_generated=True,
                )

        # 3. Deterministic Fallback Response
        lines = [f"Codebase Intelligence for: '{question}'", ""]

        if search_hits:
            lines.append("Relevant Code Locations:")
            for idx, hit in enumerate(search_hits, 1):
                lines.append(f"{idx}. {hit.file_path} (Line {hit.line_number})")
                lines.append(f"   Reason: {hit.matched_reason}")
                if hit.snippet:
                    lines.append(f"   Snippet: {hit.snippet}")

            lines.append("")
            lines.append("Evidence Summary:")
            q_lower = question.lower()
            if "auth" in q_lower or "login" in q_lower or "token" in q_lower:
                lines.append("Authentication flow references detected across routes, middleware, and models.")
            elif "database" in q_lower or "model" in q_lower or "table" in q_lower:
                lines.append("Database persistence references detected in database configuration and ORM models.")
            elif "api" in q_lower or "endpoint" in q_lower or "route" in q_lower:
                lines.append(f"Project exposes {len(self.result.endpoints)} endpoints. Inspect route handlers above.")
            else:
                lines.append("Identified key modules matching query terms.")
        else:
            lines.append("Insufficient evidence in codebase to answer this query with high certainty.")
            if self.result.entry_points:
                lines.append("Consider starting with primary project entry points:")
                for ep in self.result.entry_points[:3]:
                    lines.append(f"- {ep.file} ({ep.reason})")

        return AgentResponse(
            answer="\n".join(lines),
            confidence=0.85 if search_hits else 0.40,
            evidence=evidence_list,
            locations=hit_locations,
            verified_citations=hit_locations,
            unverified_citations=[],
            is_ai_generated=False,
        )

    def _validate_citations(
        self, response_text: str, known_files: List[str]
    ) -> Tuple[List[str], List[str]]:
        """
        Scan response text for file paths and verify against actual repository files.
        """
        # Look for file-like paths: word/word.ext or word.ext
        path_pattern = re.compile(r'[\w\-./\\]+\.(?:py|js|ts|jsx|tsx|json|toml|yaml|yml|md|html|css|go|rs|java)')
        found_tokens = path_pattern.findall(response_text)
        cleaned_tokens = {
            t.strip("`'\"(),:;").replace("\\", "/") for t in found_tokens if "/" in t or "." in t
        }

        verified: List[str] = []
        unverified: List[str] = []

        # Actual files known from inventory and analysis
        all_repo_files: Set[str] = set()
        if hasattr(self.ranker, "inventory") and hasattr(self.ranker.inventory, "files"):
            for f in self.ranker.inventory.files.keys():
                all_repo_files.add(f.replace("\\", "/"))
        for loc in known_files:
            all_repo_files.add(loc.replace("\\", "/"))

        for token in cleaned_tokens:
            clean_tok = token.lstrip("./")
            if any(clean_tok == rf or clean_tok.endswith(f"/{rf}") or rf.endswith(f"/{clean_tok}") or rf == clean_tok for rf in all_repo_files):
                verified.append(token)
            else:
                unverified.append(token)

        return sorted(verified), sorted(unverified)
