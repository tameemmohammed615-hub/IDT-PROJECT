"""EcoCampus Flask application factory."""
import os
import logging
from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager, login_required, current_user
from flask_cors import CORS
from campus_config import (UNIVERSITY_NAME, TAGLINE, CAMPUS_CENTER, MAP_ZOOM,
                           LOGO_PATH, PRIMARY_COLOR, SECONDARY_COLOR,
                           ACCENT_COLOR, TEAM, GUIDE_NAME, BLOCKS, DEPOT)


class Config:
    """Development configuration."""
    SECRET_KEY = os.environ.get("ECOCAMPUS_SECRET_KEY", "dev-change-me")
    SQLALCHEMY_DATABASE_URI = "sqlite:///ecocampus.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CAMPUS_CENTER = CAMPUS_CENTER
    MAP_ZOOM = MAP_ZOOM
    SIMULATION_SPEED = 1


def create_app(config=None):
    """Create and configure the EcoCampus application."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    app.config.update({
        "UNIVERSITY_NAME": UNIVERSITY_NAME,
        "TAGLINE": TAGLINE,
        "CAMPUS_CENTER": list(app.config.get("CAMPUS_CENTER", CAMPUS_CENTER)),
        "MAP_ZOOM": app.config.get("MAP_ZOOM", MAP_ZOOM),
        "LOGO_PATH": LOGO_PATH,
        "PRIMARY_COLOR": PRIMARY_COLOR,
        "SECONDARY_COLOR": SECONDARY_COLOR,
        "ACCENT_COLOR": ACCENT_COLOR,
        "TEAM": TEAM,
        "GUIDE_NAME": GUIDE_NAME,
    })

    CORS(app)
    from models import db, User
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    @app.context_processor
    def inject_campus_branding():
        """Expose REVA branding and logo availability to templates."""
        logo_file = os.path.join(app.static_folder, LOGO_PATH.replace("static/", "", 1))
        return {
            "campus": app.config,
            "logo_exists": os.path.isfile(logo_file),
            "logo_url": app.static_url_path + "/" + LOGO_PATH.replace("static/", "", 1),
        }

    @login_manager.user_loader
    def load_user(user_id):
        """Load a user for Flask-Login."""
        return db.session.get(User, int(user_id))

    from seed import seed_demo_data, sync_campus_blocks
    with app.app_context():
        db.create_all()
        sync_campus_blocks(app)
        seed_demo_data(app)
        from campus_config import DEPOT as depot_config
        from models import Block, Edge
        from algorithms.graph import build_adjacency, dijkstra
        depot = Block.query.filter_by(code=depot_config["code"]).first()
        if depot:
            graph = build_adjacency(Edge.query.all())
            reachable, _ = dijkstra(graph, depot.id)
            unreachable = [block.code for block in Block.query.all()
                           if block.id not in reachable]
            if unreachable:
                logging.warning("Campus road graph has blocks unreachable from DEPOT: %s",
                                ", ".join(unreachable))

    from routes.auth import auth_bp
    from routes.bins import bins_bp
    from routes.collection import collection_bp
    from routes.analytics import analytics_bp
    from routes.reports import reports_bp
    from routes.admin import admin_bp
    for blueprint in (auth_bp, bins_bp, collection_bp,
                      analytics_bp, reports_bp, admin_bp):
        app.register_blueprint(blueprint)

    @app.route("/")
    @login_required
    def dashboard():
        """Render the live dashboard."""
        return render_template("dashboard.html")

    @app.route("/map")
    @login_required
    def campus_map():
        """Render the campus map."""
        return render_template("map.html")

    @app.route("/route")
    @login_required
    def route_page():
        """Render the staff collection route page."""
        return render_template("route.html")

    @app.route("/analytics")
    @login_required
    def analytics_page():
        """Render analytics charts."""
        return render_template("analytics.html")

    @app.route("/reports")
    @login_required
    def reports_page():
        """Render complaint management."""
        return render_template("reports.html")

    @app.route("/alerts")
    @login_required
    def alerts_page():
        """Render alerts."""
        return render_template("alerts.html")

    @app.route("/bins")
    @login_required
    def bins_page():
        """Render detailed bins page."""
        return render_template("bins.html")

    @app.route("/admin")
    @login_required
    def admin_page():
        """Render admin management page."""
        if current_user.role != "ADMIN":
            return render_template("error.html", message="Administrator access required"), 403
        return render_template("admin.html")

    @app.route("/student")
    def student_report():
        """Public student report and leaderboard page."""
        return render_template("student_report.html")

    @app.route("/about")
    def about_page():
        """Render project information and team attribution."""
        return render_template("about.html")

    @app.get("/api/config")
    def campus_config_api():
        """Expose non-secret campus settings to the frontend."""
        from campus_config import CAMPUS_BLOCKS as configured_blocks, DEPOT as configured_depot
        return {
            "university_name": UNIVERSITY_NAME,
            "tagline": TAGLINE,
            "campus_center": app.config["CAMPUS_CENTER"],
            "map_zoom": app.config["MAP_ZOOM"],
            "logo_path": LOGO_PATH,
            "primary_color": PRIMARY_COLOR,
            "secondary_color": SECONDARY_COLOR,
            "accent_color": ACCENT_COLOR,
            "team": TEAM,
            "guide_name": GUIDE_NAME,
            "blocks": configured_blocks,
            "depot": configured_depot,
        }

    from simulator import start_simulator
    start_simulator(app)
    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
