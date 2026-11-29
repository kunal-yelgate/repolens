"""Unit tests for AI assistant grounding and citation verification."""

from pathlib import Path
from repolens import RepoLens
from repolens.agents.base import AgentResponse
from repolens.agents.question import QuestionAgent
from repolens.ai.base import BaseLLMProvider, LLMResponse
from repolens.analysis.ranking import CodebaseRanker


class MockLLMProvider(BaseLLMProvider):
    def __init__(self, response_text: str):
        super().__init__(model="mock-model")
        self.response_text = response_text

    def complete(self, prompt: str, system_prompt=None) -> LLMResponse:
        return LLMResponse(content=self.response_text, provider="mock", model="mock-model")

    def is_available(self) -> bool:
        return True


def test_question_agent_deterministic_mode(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "auth.py").write_text("def login(): pass\n", encoding="utf-8")

    repo = RepoLens(tmp_path)
    result = repo.analyze()

    resp = repo.ask("Where is login implemented?")
    assert isinstance(resp, AgentResponse)
    assert resp.is_ai_generated is False
    assert any("auth.py" in loc for loc in resp.locations)
    assert "auth.py" in resp.answer


def test_question_agent_citation_validation(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "service.py").write_text("def process(): pass\n", encoding="utf-8")

    repo = RepoLens(tmp_path)
    result = repo.analyze()
    ranker = CodebaseRanker(repo._orchestrator.inventory, repo._orchestrator.parsed_sources)

    # LLM cites an existing file (src/service.py) and a hallucinated file (src/non_existent.py)
    mock_reply = "You can find processing in `src/service.py` and also in `src/non_existent.py`."
    mock_llm = MockLLMProvider(mock_reply)

    agent = QuestionAgent(result, ranker=ranker, llm=mock_llm)
    resp = agent.ask("process")

    assert resp.is_ai_generated is True
    assert "src/service.py" in resp.verified_citations
    assert "src/non_existent.py" in resp.unverified_citations
    assert "verified against repository source code" in resp.answer
