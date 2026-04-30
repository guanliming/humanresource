from datetime import datetime, date
from flask import request, jsonify
from flask_login import current_user, login_required
from app import db
from app.models import User, Location, Attendance, Leave
from app.utils import (
    is_within_geofence, 
    calculate_check_in_status, 
    calculate_check_out_status,
    calculate_work_hours,
    get_attendance_status
)

from flask import Blueprint

bp = Blueprint('api', __name__)

@bp.route('/location/check', methods=['POST'])
@login_required
def check_location():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据'
        }), 400
    
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    
    if latitude is None or longitude is None:
        return jsonify({
            'success': False,
            'message': '缺少位置信息'
        }), 400
    
    locations = Location.query.filter_by(is_active=True).all()
    
    if not locations:
        return jsonify({
            'success': False,
            'message': '系统中没有设置有效的打卡地点'
        }), 400
    
    location_statuses = []
    valid_location = None
    min_distance = float('inf')
    
    for loc in locations:
        is_inside, distance = is_within_geofence(
            latitude, longitude,
            loc.latitude, loc.longitude,
            loc.radius
        )
        
        location_statuses.append({
            'id': loc.id,
            'name': loc.name,
            'latitude': loc.latitude,
            'longitude': loc.longitude,
            'radius': loc.radius,
            'distance': round(distance, 2),
            'is_inside': is_inside
        })
        
        if is_inside and distance < min_distance:
            min_distance = distance
            valid_location = loc
    
    return jsonify({
        'success': True,
        'can_check_in': valid_location is not None,
        'nearest_location': {
            'id': valid_location.id,
            'name': valid_location.name,
            'distance': round(min_distance, 2)
        } if valid_location else None,
        'all_locations': location_statuses
    })

@bp.route('/check_in', methods=['POST'])
@login_required
def api_check_in():
    data = request.get_json()
    
    today = date.today()
    
    attendance = Attendance.query.filter_by(
        user_id=current_user.id, 
        date=today
    ).first()
    
    if attendance and attendance.check_in_time:
        return jsonify({
            'success': False,
            'message': '您今天已经打过上班卡了'
        }), 400
    
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    
    if latitude is None or longitude is None:
        return jsonify({
            'success': False,
            'message': '无法获取您的位置信息'
        }), 400
    
    locations = Location.query.filter_by(is_active=True).all()
    
    if not locations:
        return jsonify({
            'success': False,
            'message': '系统中没有设置有效的打卡地点'
        }), 400
    
    valid_location = None
    min_distance = float('inf')
    
    for loc in locations:
        is_inside, distance = is_within_geofence(
            latitude, longitude,
            loc.latitude, loc.longitude,
            loc.radius
        )
        if is_inside and distance < min_distance:
            min_distance = distance
            valid_location = loc
    
    if not valid_location:
        return jsonify({
            'success': False,
            'message': f'您不在打卡范围内。最近的打卡地点距离您约 {min_distance:.0f} 米',
            'distance': round(min_distance, 2)
        }), 400
    
    if not attendance:
        attendance = Attendance(user_id=current_user.id, date=today)
        db.session.add(attendance)
    
    check_in_time = datetime.now()
    attendance.check_in_time = check_in_time
    attendance.check_in_latitude = latitude
    attendance.check_in_longitude = longitude
    attendance.check_in_location_id = valid_location.id
    attendance.check_in_status = calculate_check_in_status(check_in_time)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '上班打卡成功',
        'data': {
            'time': check_in_time.strftime('%Y-%m-%d %H:%M:%S'),
            'status': attendance.check_in_status,
            'location': valid_location.name,
            'distance': round(min_distance, 2)
        }
    })

@bp.route('/check_out', methods=['POST'])
@login_required
def api_check_out():
    data = request.get_json()
    
    today = date.today()
    
    attendance = Attendance.query.filter_by(
        user_id=current_user.id, 
        date=today
    ).first()
    
    if not attendance or not attendance.check_in_time:
        return jsonify({
            'success': False,
            'message': '您今天还没有打上班卡，无法打下班卡'
        }), 400
    
    if attendance.check_out_time:
        return jsonify({
            'success': False,
            'message': '您今天已经打过下班卡了'
        }), 400
    
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    
    if latitude is None or longitude is None:
        return jsonify({
            'success': False,
            'message': '无法获取您的位置信息'
        }), 400
    
    locations = Location.query.filter_by(is_active=True).all()
    
    valid_location = None
    min_distance = float('inf')
    
    for loc in locations:
        is_inside, distance = is_within_geofence(
            latitude, longitude,
            loc.latitude, loc.longitude,
            loc.radius
        )
        if is_inside and distance < min_distance:
            min_distance = distance
            valid_location = loc
    
    if not valid_location:
        return jsonify({
            'success': False,
            'message': f'您不在打卡范围内。最近的打卡地点距离您约 {min_distance:.0f} 米',
            'distance': round(min_distance, 2)
        }), 400
    
    check_out_time = datetime.now()
    attendance.check_out_time = check_out_time
    attendance.check_out_latitude = latitude
    attendance.check_out_longitude = longitude
    attendance.check_out_location_id = valid_location.id
    attendance.check_out_status = calculate_check_out_status(check_out_time)
    attendance.work_hours = calculate_work_hours(attendance.check_in_time, check_out_time)
    
    attendance.status = get_attendance_status(
        attendance.check_in_status,
        attendance.check_out_status,
        attendance.work_hours
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '下班打卡成功',
        'data': {
            'time': check_out_time.strftime('%Y-%m-%d %H:%M:%S'),
            'status': attendance.check_out_status,
            'work_hours': attendance.work_hours,
            'location': valid_location.name,
            'distance': round(min_distance, 2)
        }
    })

@bp.route('/today_status', methods=['GET'])
@login_required
def today_status():
    today = date.today()
    attendance = Attendance.query.filter_by(
        user_id=current_user.id, 
        date=today
    ).first()
    
    if not attendance:
        return jsonify({
            'success': True,
            'checked_in': False,
            'checked_out': False,
            'message': '今天还没有打卡'
        })
    
    return jsonify({
        'success': True,
        'checked_in': attendance.check_in_time is not None,
        'checked_out': attendance.check_out_time is not None,
        'check_in_time': attendance.check_in_time.strftime('%H:%M:%S') if attendance.check_in_time else None,
        'check_out_time': attendance.check_out_time.strftime('%H:%M:%S') if attendance.check_out_time else None,
        'work_hours': attendance.work_hours,
        'status': attendance.status
    })
