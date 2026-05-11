import sqlite3
from pathlib import Path

import click
from export_labels import export_labeled as export_labels_csv
from src.utils.import_samples import import_all as import_samples_all

from src.config import DB_FILE


@click.group()
def cli():
    """Утилита для управления данными чеков."""


@cli.command()
def clear():
    """Очистить таблицу checks."""
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("DELETE FROM checks")
    conn.commit()
    cur.execute("VACUUM")
    conn.close()
    click.echo("Очищено.")


@cli.command()
def import_samples():
    """Импортировать PDF из папки uploads/"""
    import_samples_all()


@cli.command()
def export_labels():
    """Экспорт размеченных строк в CSV."""
    export_labels_csv()




if __name__ == "__main__":
    cli()
