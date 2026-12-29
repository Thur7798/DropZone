import click
from flask.cli import with_appcontext
from src.utils import db
from src.models.User import User  # importe aqui os outros models também

@click.command("init-db")
@with_appcontext
def init_db_command():
    db.create_all()
    click.echo("Banco inicializado.")