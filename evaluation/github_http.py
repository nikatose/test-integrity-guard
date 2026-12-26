"""Restrict evaluation request credentials to the HTTPS GitHub API host."""
import urllib.error
import urllib.parse
import urllib.request


def _allowed(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    return parts.scheme == "https" and parts.netloc.lower() == "api.github.com"


class GitHubRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise urllib.error.HTTPError(req.full_url, code, "Unsafe API redirect refused", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_api(request, *, timeout: int):
    if not _allowed(request.full_url):
        raise ValueError("Evaluation requests must target the HTTPS GitHub API")
    return urllib.request.build_opener(GitHubRedirects()).open(request, timeout=timeout)
