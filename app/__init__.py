from flask import Flask, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_swagger_ui import get_swaggerui_blueprint
from dotenv import load_dotenv
import os

load_dotenv()

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = os.getenv('JWT_SECRET')
    app.config['JWT_EXPIRES_HOURS'] = int(os.getenv('JWT_EXPIRES_HOURS', '168'))

    db.init_app(app)
    CORS(app)

    from app.auth import auth_bp
    from app.routes.projects import projects_bp
    from app.routes.groups import groups_bp
    from app.routes.tasks import tasks_bp
    from app.routes.comments import comments_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(projects_bp, url_prefix='/api/projects')
    app.register_blueprint(groups_bp, url_prefix='/api/groups')
    app.register_blueprint(tasks_bp, url_prefix='/api/tasks')
    app.register_blueprint(comments_bp, url_prefix='/api/comments')

    @app.route('/api/openapi.yaml')
    def serve_openapi():
        api_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'api'
        )
        return send_from_directory(api_dir, 'openapi.yaml',
                                   mimetype='text/yaml')

    swagger_bp = get_swaggerui_blueprint(
        '/docs',
        '/api/openapi.yaml',
        config={'app_name': 'Task Manager API'}
    )
    app.register_blueprint(swagger_bp, url_prefix='/docs')

    with app.app_context():
        from app import models
        db.create_all()

    return app