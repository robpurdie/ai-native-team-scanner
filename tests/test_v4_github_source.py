"""v4: turning GitHub's API objects into model objects. Mocks shaped like PyGithub; no network."""

from scanner.v4.github_source import fetch_codeowners, fetch_merged_prs
from tests.v4_helpers import WINDOW, forbidden, load_recorded, mock_repo, pr


class TestFetchMergedPrs:
    def test_keeps_only_prs_merged_in_the_window(self):
        pulls = fetch_merged_prs(mock_repo(load_recorded()), WINDOW)
        assert [p.number for p in pulls] == [103, 102, 101, 99]

    def test_converts_author_commits_and_files(self):
        pulls = {p.number: p for p in fetch_merged_prs(mock_repo(load_recorded()), WINDOW)}
        assert pulls[103].author == "dependabot[bot]" and pulls[103].author_is_bot is True
        assert pulls[102].author_is_bot is False
        assert "Co-Authored-By: Claude" in pulls[102].commit_messages[0]
        assert pulls[102].files == ("payments/refunds.py", "tests/test_refunds.py")

    def test_converts_the_title(self):
        pulls = {p.number: p for p in fetch_merged_prs(mock_repo(load_recorded()), WINDOW)}
        assert pulls[102].title == "Refund partial payments"
        assert pulls[103].title == "Bump requests from 2.31.0 to 2.32.0"

    def test_a_missing_title_is_empty(self):
        recorded = load_recorded()
        for pull in recorded["pulls"]:
            pull["title"] = None
        pulls = fetch_merged_prs(mock_repo(recorded), WINDOW)
        assert pulls and all(p.title == "" for p in pulls)

    def test_a_pr_built_without_a_title_has_an_empty_one(self):
        assert pr(1).title == ""
        assert pr(1, title="Comprehension as a third dimension").title == (
            "Comprehension as a third dimension"
        )

    def test_stops_paging_once_prs_are_older_than_the_window(self):
        repo = mock_repo(load_recorded())
        fetch_merged_prs(repo, WINDOW)
        repo.get_pulls.assert_called_once_with(state="closed", sort="updated", direction="desc")
        old = repo.get_pulls.return_value[-1]
        old.get_commits.assert_not_called()


class TestFetchCodeowners:
    def test_found(self):
        source = fetch_codeowners(mock_repo(load_recorded()))
        assert source.status == "found"
        assert source.path == ".github/CODEOWNERS"
        assert "@example-org/payments" in source.text

    def test_missing_everywhere(self):
        recorded = load_recorded()
        recorded["codeowners"] = None
        assert fetch_codeowners(mock_repo(recorded)).status == "missing"

    def test_checks_root_and_docs_locations(self):
        recorded = load_recorded()
        recorded["codeowners"]["path"] = "docs/CODEOWNERS"
        assert fetch_codeowners(mock_repo(recorded)).path == "docs/CODEOWNERS"

    def test_permission_error_is_unreadable_not_missing(self):
        source = fetch_codeowners(mock_repo(load_recorded(), codeowners_error=forbidden()))
        assert source.status == "unreadable"
        assert "403" in source.error
