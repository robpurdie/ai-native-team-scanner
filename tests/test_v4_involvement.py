"""v4: declared AI involvement (SIGNALS.md, Declared AI involvement). Never writing style."""

from scanner.v4.detectors import agent_involvement
from scanner.v4.models import AccountKind, Involvement
from tests.v4_helpers import pr


class TestAgentInvolvement:
    def test_agent_account_author(self):
        reasons = agent_involvement(pr(author="agent-robpurdie"), AccountKind.AGENT)
        assert reasons == frozenset({Involvement.AGENT_AUTHOR})

    def test_ai_co_author_trailer(self):
        message = "Add endpoint\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
        reasons = agent_involvement(pr(messages=(message,)), AccountKind.PERSON)
        assert reasons == frozenset({Involvement.CO_AUTHOR_TRAILER})

    def test_ai_tool_name_in_commit_subject(self):
        reasons = agent_involvement(pr(messages=("Fix rounding with Copilot",)), AccountKind.PERSON)
        assert reasons == frozenset({Involvement.TOOL_IN_SUBJECT})

    def test_any_commit_in_the_pr_counts(self):
        messages = ("Start work", "Tidy up with Cursor")
        reasons = agent_involvement(pr(messages=messages), AccountKind.PERSON)
        assert Involvement.TOOL_IN_SUBJECT in reasons

    def test_several_reasons_together(self):
        message = "Use claude to draft\n\nCo-authored-by: Claude <noreply@anthropic.com>"
        reasons = agent_involvement(pr(messages=(message,)), AccountKind.AGENT)
        assert reasons == frozenset(
            {Involvement.AGENT_AUTHOR, Involvement.CO_AUTHOR_TRAILER, Involvement.TOOL_IN_SUBJECT}
        )

    def test_tool_name_only_in_body_is_not_declared_in_subject(self):
        message = "Fix rounding\n\nI asked Copilot about this."
        assert agent_involvement(pr(messages=(message,)), AccountKind.PERSON) == frozenset()

    def test_human_co_author_is_not_ai(self):
        message = "Pair on fix\n\nCo-Authored-By: Dana Smith <dana@example.com>"
        assert agent_involvement(pr(messages=(message,)), AccountKind.PERSON) == frozenset()

    def test_writing_style_is_never_detected(self):
        # Long, bulleted, tidy, "AI-looking" messages and big changes declare nothing.
        message = (
            "feat(payments): comprehensively refactor the refund pipeline\n\n"
            "This change:\n"
            "- Introduces a robust, extensible strategy pattern\n"
            "- Improves error handling across all edge cases\n"
            "- Adds thorough documentation and type hints\n"
            "- Ensures backward compatibility\n\n"
            "Overall, this delivers a cleaner, more maintainable architecture."
        )
        many_files = tuple(f"payments/module_{i}.py" for i in range(60))
        reasons = agent_involvement(pr(messages=(message,), files=many_files), AccountKind.PERSON)
        assert reasons == frozenset()
