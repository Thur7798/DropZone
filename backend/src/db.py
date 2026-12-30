import click
from flask.cli import with_appcontext
from src.utils import db
from src.models.User import User
from src.models.Role import Role
from src.models.File import File
from src.models.Product import Product
from src.models.Address import Address
from src.models.Order import Order
from src.models.OrderItem import OrderItem
from src.models.Cart import Cart
from src.models.CartItem import CartItem
from src.models.Payment import Payment

@click.command("init-db")
@with_appcontext
def init_db_command():
    db.create_all()
    click.echo("Banco inicializado.")





