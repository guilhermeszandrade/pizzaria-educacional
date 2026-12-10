from flask import Flask, g, redirect, session, url_for
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv

from config import Config
from app.db import query_one

csrf = CSRFProtect()


def create_app(test_config=None):
    load_dotenv()
    app = Flask(
    __name__,
    template_folder="../templates",
    static_folder="../static",
    instance_relative_config=False
)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    secret_key = app.config["SECRET_KEY"]
    if not app.config["DEBUG"] and (
        len(secret_key) < 32
        or secret_key in {
            "dev-only-change-this-key",
            "coloque-aqui-uma-chave-aleatoria-longa",
            "troque-por-uma-chave-aleatoria-com-mais-de-32-caracteres",
        }
    ):
        raise RuntimeError("Defina SECRET_KEY aleatória com pelo menos 32 caracteres antes de executar fora de desenvolvimento.")

    csrf.init_app(app)

    # Importar aqui evita ciclos e permite que os Blueprints usem current_app.
    from app.auth.routes import auth_bp
    from app.public.routes import public_bp
    from app.customer.routes import customer_bp
    from app.staff.routes import staff_bp
    from app.admin.routes import admin_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(customer_bp)
    app.register_blueprint(staff_bp, url_prefix="/operacao")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        g.user = query_one(
            """SELECT u.id, u.name, u.email, u.employee_code, u.active, r.name AS role
               FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = %s""",
            (user_id,),
        ) if user_id else None
        if user_id and (not g.user or not g.user["active"]):
            session.clear()
            g.user = None

    @app.context_processor
    def inject_globals():
        cart = session.get("cart", [])
        return {
            "current_user": getattr(g, "user", None),
            "cart_count": sum(int(item.get("quantity", 1)) for item in cart),
        }

    @app.errorhandler(403)
    def forbidden(_error):
        from flask import render_template
        return render_template("error.html", code=403, message="Você não tem permissão para acessar esta área."), 403

    @app.errorhandler(404)
    def not_found(_error):
        from flask import render_template
        return render_template("error.html", code=404, message="A página solicitada não existe."), 404

    return app
