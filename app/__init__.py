from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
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

    with app.app_context():
        from app import models
        db.create_all()

    return app