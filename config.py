import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-key-123'
    # 注意：确保 mysql 中已经 CREATE DATABASE oa_system;
    SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://root:cjc123@127.0.0.1:3306/oa_system?charset=utf8mb4'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')