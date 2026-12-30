import os

from flask import Flask
from src.controller import role
from src.db import init_db_command
from src.utils import db, jwt, migrate
from src.controller import user, auth, file, product, address, order, cart

def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY='dev',
        SQLALCHEMY_DATABASE_URI='sqlite:///dropzone.sqlite',
        JWT_SECRET_KEY='your_jwt_secret_key',
        UPLOAD_FOLDER=os.path.join(app.root_path, 'uploads')
    )
    if test_config is None:
        app.config.from_pyfile('config.py', silent=True)
    else:
        app.config.from_mapping(test_config)

    @app.route('/')
    def hello():
        return '<h1>Vai Corinthians</h1>'

    app.cli.add_command(init_db_command)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)

    app.register_blueprint(user.app)
    app.register_blueprint(auth.app)
    app.register_blueprint(role.app)
    app.register_blueprint(file.app)
    app.register_blueprint(product.app)
    app.register_blueprint(address.app)
    app.register_blueprint(order.app)
    app.register_blueprint(cart.app)

    return app
    
