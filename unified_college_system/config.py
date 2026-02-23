# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'unified-secret-key-shoaib'

    # Database Configuration
    # Prioritizes DATABASE_URL from .env, falls back to local MySQL
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'mysql+pymysql://root:password@localhost/college_unified_db'
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'pool_recycle': 3600
    }

    # === UPLOAD FOLDER CONFIGURATION ===
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    
    # Unified Upload Folder
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    
    # Max upload size: 16 Megabytes
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    # Twilio (SMS) Configuration
    TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID')
    TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN')
    TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER')