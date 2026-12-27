"""原始爬蟲資料（各系統 raw/ 底下的 JSON）的備份與還原。

raw/ 不進 main（網站用不到），但爬下來的 JSON 重爬很慢，所以另外備份在 raw-data 分支。
只備份 PATTERNS 列出的檔名（raw_*.json 等）；GTFS、NeTEx、PDF 與解析暫存檔不公開或太大，不備份。

用法：
    py tools/raw_data.py save [-m 說明]            # 把本機的原始資料 commit 到 raw-data 分支（重爬後執行）
    py tools/raw_data.py restore [Japan/JR_East]   # 從 raw-data 分支還原本機缺少的檔案（省略＝全部系統）
    py tools/raw_data.py restore --force ...       # 本機已有的也用分支上的版本覆寫

不要直接 git switch raw-data：切回來時 git 會刪掉本機的這些檔案。這裡用暫時的索引檔操作，不動目前的分支與工作目錄。
save 只新增與更新，本機缺少的檔案不會從分支上刪除。舊版本：git log raw-data -- <路徑>。
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANCH = "raw-data"
PATTERNS = ("*/*/raw/raw_*.json", "*/*/raw/data_new.json", "*/*/raw/timetable_*.json")


def git(*args, index=None, stdin=None, check=True):
    env = {**os.environ, **({"GIT_INDEX_FILE": str(index)} if index else {})}
    done = subprocess.run(["git", "-c", "core.safecrlf=false", "-c", "core.quotePath=false", *args], cwd=ROOT, env=env,
                          input=stdin, capture_output=True, encoding="utf-8")
    if check and done.returncode:
        sys.exit(f"git {args[0]} 失敗：{done.stderr.strip()}")
    return done.stdout.strip() if done.returncode == 0 else None


def tip():
    """raw-data 最新的 commit：本機與 origin 都有時取較新的；兩邊各有新 commit 則要先自行處理"""
    local, remote = (git("rev-parse", "--verify", "-q", ref, check=False)
                     for ref in (f"refs/heads/{BRANCH}", f"refs/remotes/origin/{BRANCH}"))
    if not local or not remote or local == remote:
        return local or remote
    base = git("merge-base", local, remote, check=False)
    if base not in (local, remote):
        sys.exit(f"本機與 GitHub 的 {BRANCH} 各有對方沒有的 commit，請先處理")
    return remote if base == local else local


def save(index, message):
    files = sorted(p.relative_to(ROOT).as_posix() for pattern in PATTERNS for p in (ROOT / "data").glob(pattern))
    if not files:
        sys.exit("本機沒有原始資料")
    parent = tip()
    if parent:
        git("read-tree", parent, index=index)
    git("add", "-f", "--pathspec-from-file=-", "--pathspec-file-nul", index=index, stdin="\0".join(files))
    tree = git("write-tree", index=index)
    if parent and tree == git("rev-parse", f"{parent}^{{tree}}"):
        print(f"{BRANCH} 已是最新的（{len(files)} 個檔）")
        return
    commit = git("commit-tree", tree, *(["-p", parent] if parent else []), "-m", message)
    git("update-ref", f"refs/heads/{BRANCH}", commit)
    changed = git("diff-tree", "-r", "--root", "--no-commit-id", "--name-only", commit).splitlines()
    print(f"已備份 {len(changed)} 個檔到 {BRANCH}（{commit[:7]}）；上傳：git push origin {BRANCH}")


def restore(index, systems, force):
    source = tip()
    if not source:
        sys.exit(f"找不到 {BRANCH} 分支，請先 git fetch")
    prefixes = tuple(f"data/{name.strip('/')}/" for name in systems) or ("data/",)
    files = [f for f in git("ls-tree", "-r", "--name-only", source).splitlines()
             if f.startswith(prefixes) and (force or not (ROOT / f).exists())]
    if files:
        git("read-tree", source, index=index)
        git("checkout-index", "-f", "-z", "--stdin", index=index, stdin="\0".join(files))
    print(f"已還原 {len(files)} 個檔" if files else "沒有需要還原的檔案")


def main():
    parser = argparse.ArgumentParser(description="備份／還原原始爬蟲資料（raw-data 分支）")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("save", help="commit 到 raw-data 分支")
    p.add_argument("-m", "--message", default="Update raw data")
    p = commands.add_parser("restore", help="還原本機缺少的檔案")
    p.add_argument("systems", nargs="*", help="系統目錄，如 Japan/JR_East；省略＝全部")
    p.add_argument("--force", action="store_true", help="已有的檔案也覆寫")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as folder:
        index = Path(folder) / "index"
        if args.command == "save":
            save(index, args.message)
        else:
            restore(index, args.systems, args.force)


if __name__ == "__main__":
    main()
