import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'attendance-system-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://dawn:123456@localhost:3306/humanresource'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    GEOFENCE_RADIUS = 200
    
    WORK_START_TIME = '09:00'
    WORK_END_TIME = '18:00'
    FLEXIBLE_MINUTES = 30
    
    CORE_START_TIME = '09:30'
    CORE_END_TIME = '17:30'
    MIN_WORK_HOURS = 8
