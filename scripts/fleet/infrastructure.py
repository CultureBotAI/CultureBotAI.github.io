"""Validate infrastructure site links rendered by the fleet and knowledge-gap pages."""
import re


def validate_infrastructure_site(repository, site):
    """Allow a reviewed project Pages root or browser path for a validated repository."""
    if site is None:
        return
    owner, project = repository.rstrip("/").split("/")
    pages_root = f"https://{owner.lower()}.github.io/{project}"
    path = r"(?:/(?!\.{1,2}(?:/|$))[\w.~-]+)*/?"
    if not isinstance(site, str) or not re.fullmatch(re.escape(pages_root) + path, site, re.ASCII):
        raise ValueError("Infrastructure site must be a GitHub Pages URL for its repository")
