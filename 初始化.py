"""为指定项目补齐工作上下文模板，并将阅读与维护入口登记在项目级指引中。"""

import argparse
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from 项目指引 import register_project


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


def complete_index(context: Path, relative: Path) -> None:
    """按模板中以链接开头的列表项补齐固定导航，保留已登记的入口和用户正文。"""
    target = context / relative
    original = target.read_bytes()
    text = original.decode("utf-8")
    template = (TEMPLATE / relative).read_text(encoding="utf-8")
    routes = re.findall(r"^(- \[[^\]]+\]\(([^)]+)\).*)$", template, re.MULTILINE)
    linked_paths = {
        Path(link.strip("<>").split("#", 1)[0])
        for link in re.findall(r"\]\(([^)]+)\)", text)
    }
    missing = [line for line, filename in routes if Path(filename) not in linked_paths]
    if not missing:
        return

    newline = "\r\n" if "\r\n" in text else "\n"
    navigation = newline.join(missing)
    old_intro = "从这里找到上次的停点。名称沿用平时聊天时使用的说法。同一件事跨多次聊天，持续更新同一份进度正文。"
    old_form = "填写入口见[进度模板](进度模板.md)。"
    old_navigation = newline + old_intro + newline * 2 + old_form + "[返回总索引](../总索引.md)"
    if relative == Path("进度/进度索引.md") and old_navigation in text:
        replacement = newline + navigation + newline * 2 + "[返回总索引](../总索引.md)"
        updated = text.replace(old_navigation, replacement, 1)
    else:
        updated = text + newline * 2 + navigation + newline

    with NamedTemporaryFile(dir=target.parent, delete=False) as staged:
        staging_path = Path(staged.name)
    try:
        updated_bytes = updated.encode("utf-8")
        staging_path.write_bytes(updated_bytes)
        staging_path.chmod(target.stat().st_mode & 0o777)
        existing = target.read_bytes()
        if existing == original:
            staging_path.replace(target)
        elif existing != updated_bytes:
            raise ValueError(f"{relative} 在初始化期间有其他修改，请重试。")
    finally:
        staging_path.unlink(missing_ok=True)


def initialize(project: Path) -> None:
    """补齐模板、进度和会话入口，再将阅读入口及会话补录、维护与协作规范写入项目指引。"""
    project = project.resolve(strict=True)
    if not project.is_dir() or project == TEMPLATE.parent or TEMPLATE in (project, *project.parents):
        raise ValueError("请选择用于实际工作的目标项目目录。")
    context = project / "工作上下文"
    for source in sorted(TEMPLATE.rglob("*.md")):
        target = context / source.relative_to(TEMPLATE)
        if target.resolve() != target:
            raise ValueError(f"目标模板路径经过符号链接，请核对 {target}")
        add_missing_file(source, target)
    if not (context / "总索引.md").is_file():
        raise ValueError("缺少工作上下文总索引，无法登记项目指引。")
    complete_index(context, Path("进度/进度索引.md"))
    complete_index(context, Path("总索引.md"))
    register_project(project, ENTRY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="要启用工作上下文的项目根目录")
    args = parser.parse_args()
    try:
        initialize(args.project)
    except (OSError, ValueError) as error:
        sys.exit(f"初始化未完成：{error}")
    print(f"已为 {args.project.resolve()} 启用工作上下文。")
