"""
叶绿体 · 命令行工具

用法：
    cd backend
    python -m app.cli init-db
"""

import click
from app.models import init_db, migrate_db


@click.group()
def cli():
    """叶绿体后端命令行工具"""
    pass


@cli.command()
def init_db_cmd():
    """初始化并迁移数据库"""
    init_db()
    migrate_db()
    click.echo("数据库已初始化完成")


if __name__ == "__main__":
    cli()
