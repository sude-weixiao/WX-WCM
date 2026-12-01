"""为指定项目补齐工作上下文模板，并将阅读与维护入口登记在项目级指引中。"""

import argparse
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


TEMPLATE = Path(__file__).resolve().parent / "工作上下文"
ENTRY = (
    "新会话开始时，先读[工作上下文总索引](工作上下文/总索引.md)，"
    "按本次任务查阅对应正文。形成关键决定、进展或交接时，按总索引更新正文和索引。"
)


def add_missing_file(source: Path, target: Path) -> None:
    """仅发布完整的新模板文件，重复初始化时保留已有正文和索引。"""
    if target.is_file():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as staged:
        staging_path = Path(staged.name)
    try:
        staging_path.write_bytes(source.read_bytes())
        staging_path.chmod(source.stat().st_mode & 0o777)
        try:
            os.link(staging_path, target)
        except FileExistsError:
            if not target.is_file():
                raise
    finally:
        staging_path.unlink()


def register_entry(path: Path) -> None:
    """追加一次接续入口，保留已有指引的字节和换行格式。"""
    from fcntl import LOCK_EX, flock

    if path.is_symlink():
        raise ValueError(f"{path.name} 是符号链接，请核对其指向后合并项目入口。")
    with path.open("a+b") as guide:
        flock(guide, LOCK_EX)
        guide.seek(0)
        previous = guide.read()
        if ENTRY in previous.decode("utf-8-sig").splitlines():
            return
        newline = b"\r\n" if b"\r\n" in previous else b"\n"
        separator = newline * 2 if previous and not previous.endswith(b"\n") else newline
        prefix = separator if previous.strip() else b""
        text = "## 工作上下文" if previous.strip() else "# 项目指引"
        guide.write(prefix + newline.join([text.encode(), b"", ENTRY.encode(), b""]))


def initialize(project: Path) -> None:
    """在目标项目补齐模板，再登记 Codex 新会话实际使用的根目录指引。"""
    project = project.resolve(strict=True)
    if not project.is_dir() or project == TEMPLATE.parent or TEMPLATE in (project, *project.parents):
        raise ValueError("请选择用于实际工作的目标项目目录。")
    for source in sorted(TEMPLATE.rglob("*.md")):
        target = project / "工作上下文" / source.relative_to(TEMPLATE)
        if target.resolve() != target:
            raise ValueError(f"目标模板路径经过符号链接，请核对 {target}")
        add_missing_file(source, target)
    if not (project / "工作上下文" / "总索引.md").is_file():
        raise ValueError("缺少工作上下文总索引，无法登记项目指引。")
    register_entry(project / "AGENTS.md")
    override = project / "AGENTS.override.md"
    if override.is_file() and override.read_bytes().strip():
        register_entry(override)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="要启用工作上下文的项目根目录")
    args = parser.parse_args()
    try:
        initialize(args.project)
    except (OSError, ValueError) as error:
        sys.exit(f"初始化未完成：{error}")
    print(f"已为 {args.project.resolve()} 启用工作上下文。")
