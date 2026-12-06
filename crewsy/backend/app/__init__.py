from flask import Flask, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from datetime import timedelta
from flask_cors import CORS
from flask_swagger_ui import get_swaggerui_blueprint
from dotenv import load_dotenv
import os

from app.api_utils import ApiError

load_dotenv()

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()


def create_app():
    app = Flask(__name__)
    app.url_map.strict_slashes = False  # /api/projects и /api/projects/ — одно и то же
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET')
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=int(os.getenv('JWT_EXPIRES_HOURS', '168')))

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    CORS(app)

    # Ошибки JWT в том же формате {"error": ...}, что и остальное API (см. контракт)
    @jwt.unauthorized_loader
    def _missing_token(reason):
        return jsonify({"error": "Missing or malformed token"}), 401

    @jwt.invalid_token_loader
    def _invalid_token(reason):
        return jsonify({"error": "Invalid token"}), 401

    @jwt.expired_token_loader
    def _expired_token(header, payload):
        return jsonify({"error": "Token expired"}), 401

    # Единый формат ошибок {"error": ...}: ApiError из роутов + стандартные 404/405
    @app.errorhandler(ApiError)
    def _handle_api_error(err):
        return jsonify({"error": err.message, **err.extra}), err.status

    @app.errorhandler(404)
    def _not_found(err):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(405)
    def _method_not_allowed(err):
        return jsonify({"error": "Method not allowed"}), 405

    # comments — шаг 8, делает Тип 2 (раскомментировать, когда comments.py будет готов)
    from app.auth import auth_bp
    from app.routes.projects import projects_bp
    from app.routes.groups import groups_bp
    from app.routes.invites import invites_bp
    from app.routes.tasks import tasks_bp
    from app.routes.recommendations import recommendations_bp  # шаг 12: рекомендации
    from app.routes.comments import comments_bp     # <- Тип 2: убрать "# " (шаг 8, см. docs/step8-comments-instruction.md)
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(projects_bp, url_prefix='/api/projects')
    app.register_blueprint(groups_bp, url_prefix='/api/groups')
    app.register_blueprint(invites_bp, url_prefix='/api')   # /api/projects/.../invites и /api/groups/.../invites
    app.register_blueprint(tasks_bp, url_prefix='/api')      # /api/projects/.../tasks, /api/tasks/..., /api/tasks/.../assignees
    app.register_blueprint(recommendations_bp, url_prefix='/api')  # /api/projects/.../recommendations, .../me/skills
    app.register_blueprint(comments_bp, url_prefix='/api') # <- Тип 2: убрать "# " (/api/tasks/.../comments, /api/comments/...)

    from app.cli import ml_cli          # шаг 13: flask ml train
    app.cli.add_command(ml_cli)

    @app.route('/api/openapi.yaml')
    def serve_openapi():
        api_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'api'
        )
        return send_from_directory(api_dir, 'openapi.yaml', mimetype='text/yaml')

    swagger_bp = get_swaggerui_blueprint(
        '/docs', '/api/openapi.yaml', config={'app_name': 'Task Manager API'}
    )
    app.register_blueprint(swagger_bp, url_prefix='/docs')

    with app.app_context():
        from app import models  # noqa: F401 — регистрирует все модели в metadata для Alembic

    return app
