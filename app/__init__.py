import sys
import os
import logging
from flask import Flask
from app.config import load_configurations, configure_logging
from .views import webhook_blueprint
from app.services.reminder_scheduler import reminder_scheduler


def create_app():
    app = Flask(__name__)

    # Load configurations and logging settings
    load_configurations(app)
    configure_logging()

    # Register blueprints
    app.register_blueprint(webhook_blueprint)

    # Start reminder scheduler once when app is created
    logging.info("🚀 Starting reminder scheduler...")
    reminder_scheduler.start()

    logging.info("✅ Flask app created with reminder scheduler")

    return app