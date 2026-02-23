# app.py
import os
from datetime import timedelta
from flask import Flask, redirect, url_for, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_cors import CORS
from flask_migrate import Migrate
from config import Config
from models import db, User, College

def create_app():
    # Initialize Flask
    app = Flask(__name__)
    app.config.from_object(Config)

    # 1. Enable CORS (Crucial for Project 1 React Frontend)
    # Allows the Vite development server (port 5173) to talk to this API
    CORS(app, supports_credentials=True, origins=[
        "http://localhost:5173",
        "http://localhost:5000",
        "http://127.0.0.1:5000"
    ])

    # 2. Session & Cookie Security (Professional Settings)
    app.config.update(
        SESSION_COOKIE_NAME="unified_campus_session",
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=False, # Set to True in production with HTTPS
        SESSION_COOKIE_HTTPONLY=True,
        PERMANENT_SESSION_LIFETIME=timedelta(days=15)
    )

    # 3. Initialize Extensions
    db.init_app(app)
    migrate = Migrate(app, db)
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "auth_bp.login"

    # 4. Smart Unauthorized Handler (Handles Browser vs React/API)
    @login_manager.unauthorized_handler
    def unauthorized():
        # If the request is an API call or expects JSON, return a 401 error
        if request.is_json or request.path.startswith('/api/') or \
           request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"error": "unauthorized", "message": "Session expired or not logged in"}), 401
        
        # Otherwise, redirect browser users to the login page
        return redirect(url_for("auth_bp.login"))

    # 5. Unified User Loader (Modern SQLAlchemy 2.0 Style)
    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    # 6. Context Processor for Roles & College Info
    @app.context_processor
    def inject_global_data():
        def has_role(*roles):
            if not current_user.is_authenticated:
                return False
            return current_user.role in roles
        return dict(has_role=has_role)

    # 7. Import & Register All Module Blueprints
    from routes.auth_routes import auth_bp
    from routes.admin_routes import admin_bp
    from routes.hod_routes import hod_bp
    from routes.staff_routes import staff_bp
    from routes.student_routes import student_bp
    from routes.hostel_routes import hostel_bp
    from routes.academic_routes import academic_bp
    from routes.results_routes import results_bp
    from routes.files_routes import files_bp
    from routes.upload_routes import upload_bp
    from routes.public_routes import public_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(hod_bp, url_prefix='/hod')
    app.register_blueprint(staff_bp, url_prefix='/staff')
    app.register_blueprint(student_bp, url_prefix='/student')
    app.register_blueprint(hostel_bp, url_prefix='/hostel')
    app.register_blueprint(academic_bp, url_prefix='/academic')
    app.register_blueprint(results_bp) # API: /api/results
    app.register_blueprint(files_bp)   # API: /api/files
    app.register_blueprint(upload_bp)  # API: /api/upload
    app.register_blueprint(public_bp, url_prefix='/public')

    # 8. Main Index Logic (The Traffic Controller)
    @app.route('/')
    def index():
        if current_user.is_authenticated:
            role = current_user.role
            if role == 'admin': return redirect(url_for('admin.dashboard'))
            elif role.endswith('_hod'): return redirect(url_for('hod.dashboard'))
            elif role == 'staff': return redirect(url_for('staff.dashboard'))
            elif role == 'student': return redirect(url_for('student.dashboard'))
            elif role == 'warden': return redirect(url_for('hostel.warden_dashboard'))
        return render_template('home.html')

    # 9. Health Check
    @app.route('/healthz')
    def health_check(): return "OK", 200

    # 10. Database Initialization
    with app.app_context():
        db.create_all()
        # Seed a default College if DB is empty
        if College.query.count() == 0:
            default_inst = College(name="🏫 GOVT. POLYTECHNIC, SIDDIPET")
            db.session.add(default_inst)
            db.session.commit()

    return app

# Initialize the final app instance
app = create_app()

if __name__ == '__main__':
    # Ensure all required folders exist
    os.makedirs(os.path.join(app.root_path, 'static', 'uploads'), exist_ok=True)
    os.makedirs(os.path.join(app.root_path, 'static', 'uploads', 'timetables'), exist_ok=True)
    
    app.run(debug=True)