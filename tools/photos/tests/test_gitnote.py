"""The unpushed-changes note, against throwaway git repositories."""

import os
import subprocess

import pytest

from labeling import gitnote

ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com",
           GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    """A clone of a bare remote, with one commit pushed, and a labels folder."""
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", "-b", "main", str(remote))
    work = tmp_path / "work"
    git(tmp_path, "clone", str(remote), str(work))
    git(work, "checkout", "-b", "main")
    (work / "README").write_text("hi")
    git(work, "add", ".")
    git(work, "commit", "-m", "start")
    git(work, "push", "-u", "origin", "main")
    (work / "labels" / "batches").mkdir(parents=True)
    return work


def write(path, text="{}"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_clean(repo):
    s = gitnote.status(repo / "labels")
    assert s == {"available": True, "branch": "main", "upstream": "origin/main", "ahead": 0,
                 "behind": 0, "batches": [], "changed": 0}


def test_new_and_modified_files_count_by_batch(repo):
    write(repo / "labels" / "batches" / "ann-20261228-1.json")
    write(repo / "labels" / "reviews" / "ann-20261228-1.lucas.json")     # same batch: counted once
    write(repo / "labels" / "batches" / "ann-20261228-2.json")
    write(repo / "labels" / "batches" / ".tmp-abc.json")                  # a half-written temp file
    s = gitnote.status(repo / "labels")
    assert s["batches"] == ["ann-20261228-1", "ann-20261228-2"] and s["changed"] == 2
    git(repo, "add", ".")
    git(repo, "commit", "-m", "labels")
    assert gitnote.status(repo / "labels")["changed"] == 0
    write(repo / "labels" / "batches" / "ann-20261228-1.json", '{"a": 1}')   # modified after commit
    assert gitnote.status(repo / "labels")["batches"] == ["ann-20261228-1"]


def test_other_files_dont_count(repo):
    write(repo / "elsewhere" / "x.json")
    assert gitnote.status(repo / "labels")["changed"] == 0


def test_ahead_of_the_remote(repo):
    write(repo / "labels" / "batches" / "ann-20261228-1.json")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "labels")
    s = gitnote.status(repo / "labels")
    assert (s["ahead"], s["behind"], s["changed"]) == (1, 0, 0)
    git(repo, "push")
    assert gitnote.status(repo / "labels")["ahead"] == 0


def test_a_branch_with_no_remote(repo):
    git(repo, "checkout", "-b", "local-only")
    s = gitnote.status(repo / "labels")
    assert s["branch"] == "local-only" and s["upstream"] is None and s["ahead"] == 0


def test_not_a_repository(tmp_path):
    assert gitnote.status(tmp_path / "labels") == {"available": False}


def test_a_folder_that_doesnt_exist_yet(repo):
    shutil_target = repo / "fresh" / "labels"
    assert gitnote.status(shutil_target)["changed"] == 0
