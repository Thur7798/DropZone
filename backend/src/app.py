import os

from flask import Flask
from src.controller import role
from src.db import init_db_command
from src.utils import db, jwt, migrate
from src.controller import user, auth, file, product, address, order, cart, payment, webhook

def _load_backend_env():
    env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '.env'))
    if not os.path.isfile(env_path):
        return

    with open(env_path, encoding='utf-8') as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and not os.environ.get(key):
                os.environ[key] = value

def create_app(test_config=None):
    _load_backend_env()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY='dev',
        SQLALCHEMY_DATABASE_URI='sqlite:///dropzone.sqlite',
        JWT_SECRET_KEY='your_jwt_secret_key',
        UPLOAD_FOLDER=os.path.join(app.root_path, 'uploads'),
        MERCADO_PAGO_ACCESS_TOKEN=os.getenv('MERCADO_PAGO_ACCESS_TOKEN', ''),
        MERCADO_PAGO_WEBHOOK_SECRET=os.getenv('MERCADO_PAGO_WEBHOOK_SECRET', ''),
        MERCADO_PAGO_API_BASE_URL=os.getenv('MERCADO_PAGO_API_BASE_URL', 'https://api.mercadopago.com')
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
    app.register_blueprint(payment.app)
    app.register_blueprint(webhook.app)

    return app
    



