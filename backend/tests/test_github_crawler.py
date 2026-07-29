from backend.services.github_service import GitHubAPIClient


def test_github_url_parse_simple():
    client = GitHubAPIClient()
    owner, repo, path = client._parse_url("https://github.com/django/django")
    assert owner == "django"
    assert repo == "django"
    assert path is None


def test_github_url_parse_with_path():
    client = GitHubAPIClient()
    owner, repo, path = client._parse_url("https://github.com/django/django/tree/main/docs")
    assert owner == "django"
    assert repo == "django"
    assert path == "docs"


def test_github_url_parse_with_blob():
    client = GitHubAPIClient()
    owner, repo, path = client._parse_url("https://github.com/user/repo/blob/main/README.md")
    assert owner == "user"
    assert repo == "repo"
    assert path == "README.md"


def test_github_url_parse_with_git_suffix():
    client = GitHubAPIClient()
    owner, repo, path = client._parse_url("https://github.com/user/repo.git")
    assert owner == "user"
    assert repo == "repo"
    assert path is None


def test_github_doc_file_filter_markdown():
    assert GitHubAPIClient._is_doc_file("README.md")


def test_github_doc_file_filter_rst():
    assert GitHubAPIClient._is_doc_file("index.rst")


def test_github_doc_file_filter_mdx():
    assert GitHubAPIClient._is_doc_file("docs/setup.mdx")


def test_github_doc_file_filter_txt():
    assert GitHubAPIClient._is_doc_file("CONTRIBUTING.txt")


def test_github_doc_file_filter_markdown_alt():
    assert GitHubAPIClient._is_doc_file("CHANGELOG.markdown")


def test_github_doc_file_filter_yml():
    assert not GitHubAPIClient._is_doc_file(".github/workflows/ci.yml")


def test_github_code_file():
    assert GitHubAPIClient._is_doc_file("setup.py")
