from backend.crawler.github import GitHubCrawler


def test_github_url_parse_simple():
    crawler = GitHubCrawler()
    owner, repo, path = crawler._parse_url("https://github.com/django/django")
    assert owner == "django"
    assert repo == "django"
    assert path is None


def test_github_url_parse_with_path():
    crawler = GitHubCrawler()
    owner, repo, path = crawler._parse_url("https://github.com/django/django/tree/main/docs")
    assert owner == "django"
    assert repo == "django"
    assert path == "docs"


def test_github_url_parse_with_blob():
    crawler = GitHubCrawler()
    owner, repo, path = crawler._parse_url("https://github.com/user/repo/blob/main/README.md")
    assert owner == "user"
    assert repo == "repo"
    assert path == "README.md"


def test_github_url_parse_with_git_suffix():
    crawler = GitHubCrawler()
    owner, repo, path = crawler._parse_url("https://github.com/user/repo.git")
    assert owner == "user"
    assert repo == "repo"
    assert path is None


def test_github_doc_file_filter_markdown():
    crawler = GitHubCrawler()
    assert crawler._is_doc_file("README.md")


def test_github_doc_file_filter_rst():
    crawler = GitHubCrawler()
    assert crawler._is_doc_file("index.rst")


def test_github_doc_file_filter_mdx():
    crawler = GitHubCrawler()
    assert crawler._is_doc_file("docs/setup.mdx")


def test_github_doc_file_filter_python():
    crawler = GitHubCrawler()
    assert not crawler._is_doc_file("setup.py")


def test_github_doc_file_filter_yml():
    crawler = GitHubCrawler()
    assert not crawler._is_doc_file(".github/workflows/ci.yml")


def test_github_doc_file_filter_txt():
    crawler = GitHubCrawler()
    assert crawler._is_doc_file("CONTRIBUTING.txt")


def test_github_doc_file_filter_markdown_alt():
    crawler = GitHubCrawler()
    assert crawler._is_doc_file("CHANGELOG.markdown")
