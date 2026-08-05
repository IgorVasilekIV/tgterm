import git
import re
import time
import psutil
from src.init import START_TIME

def get_commit() -> tuple[str, str, str]:
    """
    Get the current git repository url, commit url, and short commit hash
    """
    repo = git.Repo(search_parent_directories=True)
    repo_url = repo.remotes.origin.url
    
    if repo_url.startswith("git@"):
        repo_url = repo_url.replace("git@", "https://").replace("com:", "com/")
    
    commit_hex = repo.head.commit.hexsha
    
    base_url = re.sub(f"\\.git$", "", repo_url)
    commit_url = f"{base_url}/commit/{commit_hex}"
    
    return repo_url, commit_url, commit_hex[:7]

def get_version() -> str:
    """
    Get the current version of the bot from the git repository
    """
    repo = git.Repo(search_parent_directories=True)
    tags = sorted(repo.tags, key=lambda t: t.commit.committed_datetime)
    
    if tags:
        return str(tags[-1])
    else:
        return "No tags found"
    
def get_uptime() -> str:
    """
    Get the uptime of bot in a human-readable format
    """
    uptime_seconds = time.time() - START_TIME
    
    days, remainder = divmod(uptime_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    return f"{int(days)}d {int(hours)}h {int(minutes)}m {int(seconds)}s"