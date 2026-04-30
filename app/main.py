from datetime import datetime, date
from flask import render_template, flash, redirect, url_for, request, jsonify
from flask_login import current_user, login_required
from app import db
from app.models import User, Location, Attendance, Leave, Overtime, TimeOff
from app.utils import (
    is_within_geofence, 
    calculate_check_in_status, 
    calculate_check_out_status,
    calculate_work_hours,
    get_attendance_status,
    is_weekday,
    calculate_available_timeoff_hours,
    calculate_overtime_hours
)
from config import Config

from flask import Blueprint

bp = Blueprint('main', __name__)

@bp.route('/')
@bp.route('/index')
@login_required
def index():
    today = date.today()
    attendance = Attendance.query.filter_by(
        user_id=current_user.id, 
        date=today
    ).first()
    
    locations = Location.query.filter_by(is_active=True).all()
    
    recent_attendances = Attendance.query.filter_by(
        user_id=current_user.id
    ).order_by(Attendance.date.desc()).limit(10).all()
    
    pending_leaves = Leave.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).count()
    
    pending_overtimes = Overtime.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).count()
    
    pending_timeoffs = TimeOff.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).count()
    
    available_timeoff_hours = calculate_available_timeoff_hours(current_user.id)
    
    return render_template(
        'index.html',
        title='首页',
        attendance=attendance,
        locations=locations,
        recent_attendances=recent_attendances,
        pending_leaves=pending_leaves,
        pending_overtimes=pending_overtimes,
        pending_timeoffs=pending_timeoffs,
        available_timeoff_hours=available_timeoff_hours
    )

@bp.route('/check_in', methods=['POST'])
@login_required
def check_in():
    today = date.today()
    
    attendance = Attendance.query.filter_by(
        user_id=current_user.id, 
        date=today
    ).first()
    
    if attendance and attendance.check_in_time:
        flash('您今天已经打过上班卡了。', 'warning')
        return redirect(url_for('main.index'))
    
    latitude = request.form.get('latitude', type=float)
    longitude = request.form.get('longitude', type=float)
    
    if not latitude or not longitude:
        flash('无法获取您的位置信息，请确保已授权位置访问。', 'danger')
        return redirect(url_for('main.index'))
    
    locations = Location.query.filter_by(is_active=True).all()
    
    if not locations:
        flash('系统中没有设置有效的打卡地点，请联系管理员。', 'danger')
        return redirect(url_for('main.index'))
    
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
        flash(f'您不在打卡范围内。最近的打卡地点距离您约 {min_distance:.0f} 米，请靠近指定位置后再试。', 'danger')
        return redirect(url_for('main.index'))
    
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
    
    status_text = '正常' if attendance.check_in_status == 'on_time' else '迟到'
    flash(f'上班打卡成功！打卡时间：{check_in_time.strftime("%H:%M:%S")}，状态：{status_text}，位置：{valid_location.name}（距离：{min_distance:.0f}米）', 'success')
    
    return redirect(url_for('main.index'))

@bp.route('/check_out', methods=['POST'])
@login_required
def check_out():
    today = date.today()
    
    attendance = Attendance.query.filter_by(
        user_id=current_user.id, 
        date=today
    ).first()
    
    if not attendance or not attendance.check_in_time:
        flash('您今天还没有打上班卡，无法打下班卡。', 'danger')
        return redirect(url_for('main.index'))
    
    if attendance.check_out_time:
        flash('您今天已经打过下班卡了。', 'warning')
        return redirect(url_for('main.index'))
    
    latitude = request.form.get('latitude', type=float)
    longitude = request.form.get('longitude', type=float)
    
    if not latitude or not longitude:
        flash('无法获取您的位置信息，请确保已授权位置访问。', 'danger')
        return redirect(url_for('main.index'))
    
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
        flash(f'您不在打卡范围内。最近的打卡地点距离您约 {min_distance:.0f} 米，请靠近指定位置后再试。', 'danger')
        return redirect(url_for('main.index'))
    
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
    
    status_text = '正常' if attendance.check_out_status == 'on_time' else '早退'
    flash(f'下班打卡成功！打卡时间：{check_out_time.strftime("%H:%M:%S")}，状态：{status_text}，工作时长：{attendance.work_hours}小时，位置：{valid_location.name}（距离：{min_distance:.0f}米）', 'success')
    
    return redirect(url_for('main.index'))

@bp.route('/attendance/history')
@login_required
def attendance_history():
    page = request.args.get('page', 1, type=int)
    month = request.args.get('month', None)
    
    query = Attendance.query.filter_by(user_id=current_user.id)
    
    if month:
        try:
            year, m = map(int, month.split('-'))
            query = query.filter(
                db.func.year(Attendance.date) == year,
                db.func.month(Attendance.date) == m
            )
        except:
            pass
    
    pagination = query.order_by(Attendance.date.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    attendances = pagination.items
    
    return render_template(
        'attendance_history.html',
        title='考勤记录',
        attendances=attendances,
        pagination=pagination,
        selected_month=month,
        now=datetime.now()
    )

@bp.route('/leave/apply', methods=['GET', 'POST'])
@login_required
def apply_leave():
    if request.method == 'POST':
        leave_type = request.form.get('leave_type')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        reason = request.form.get('reason')
        
        if not all([leave_type, start_date, end_date]):
            flash('请填写完整的请假信息。', 'danger')
            return redirect(url_for('main.apply_leave'))
        
        try:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            if start_date > end_date:
                flash('开始日期不能晚于结束日期。', 'danger')
                return redirect(url_for('main.apply_leave'))
            
            if start_date < date.today():
                flash('不能申请过去的日期。', 'danger')
                return redirect(url_for('main.apply_leave'))
            
        except ValueError:
            flash('日期格式无效。', 'danger')
            return redirect(url_for('main.apply_leave'))
        
        leave = Leave(
            user_id=current_user.id,
            leave_type=leave_type,
            start_date=start_date,
            end_date=end_date,
            reason=reason
        )
        db.session.add(leave)
        db.session.commit()
        
        flash('请假申请已提交，等待审批。', 'success')
        return redirect(url_for('main.leave_history'))
    
    return render_template('apply_leave.html', title='申请请假')

@bp.route('/leave/history')
@login_required
def leave_history():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', None)
    
    query = Leave.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Leave.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    leaves = pagination.items
    
    return render_template(
        'leave_history.html',
        title='请假记录',
        leaves=leaves,
        pagination=pagination,
        selected_status=status
    )

@bp.route('/overtime/apply', methods=['GET', 'POST'])
@login_required
def apply_overtime():
    if request.method == 'POST':
        overtime_type = request.form.get('overtime_type')
        overtime_date = request.form.get('overtime_date')
        start_time = request.form.get('start_time')
        end_time = request.form.get('end_time')
        reason = request.form.get('reason')
        
        if not all([overtime_type, overtime_date, start_time, end_time]):
            flash('请填写完整的加班信息。', 'danger')
            return redirect(url_for('main.apply_overtime'))
        
        try:
            overtime_date = datetime.strptime(overtime_date, '%Y-%m-%d').date()
            hours = calculate_overtime_hours(start_time, end_time)
            
            if hours <= 0:
                flash('结束时间必须晚于开始时间。', 'danger')
                return redirect(url_for('main.apply_overtime'))
            
            start_time_obj = datetime.strptime(start_time, '%H:%M').time()
            end_time_obj = datetime.strptime(end_time, '%H:%M').time()
            
        except ValueError:
            flash('日期或时间格式无效。', 'danger')
            return redirect(url_for('main.apply_overtime'))
        
        overtime = Overtime(
            user_id=current_user.id,
            overtime_type=overtime_type,
            date=overtime_date,
            start_time=start_time_obj,
            end_time=end_time_obj,
            hours=hours,
            reason=reason
        )
        db.session.add(overtime)
        db.session.commit()
        
        flash('加班申请已提交，等待审批。', 'success')
        return redirect(url_for('main.overtime_history'))
    
    return render_template('apply_overtime.html', title='申请加班')

@bp.route('/overtime/history')
@login_required
def overtime_history():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', None)
    
    query = Overtime.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Overtime.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    overtimes = pagination.items
    
    return render_template(
        'overtime_history.html',
        title='加班记录',
        overtimes=overtimes,
        pagination=pagination,
        selected_status=status
    )

@bp.route('/timeoff/apply', methods=['GET', 'POST'])
@login_required
def apply_timeoff():
    available_hours = calculate_available_timeoff_hours(current_user.id)
    
    if request.method == 'POST':
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        reason = request.form.get('reason')
        
        if not all([start_date, end_date]):
            flash('请填写完整的调休信息。', 'danger')
            return redirect(url_for('main.apply_timeoff'))
        
        try:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            if start_date > end_date:
                flash('开始日期不能晚于结束日期。', 'danger')
                return redirect(url_for('main.apply_timeoff'))
            
            if start_date < date.today():
                flash('不能申请过去的日期。', 'danger')
                return redirect(url_for('main.apply_timeoff'))
            
            days = (end_date - start_date).days + 1
            required_hours = days * 8
            
            if required_hours > available_hours:
                flash(f'调休时长不足。可用调休时长：{available_hours}小时，申请需要：{required_hours}小时', 'danger')
                return redirect(url_for('main.apply_timeoff'))
            
        except ValueError:
            flash('日期格式无效。', 'danger')
            return redirect(url_for('main.apply_timeoff'))
        
        timeoff = TimeOff(
            user_id=current_user.id,
            start_date=start_date,
            end_date=end_date,
            days=days,
            reason=reason
        )
        db.session.add(timeoff)
        db.session.commit()
        
        flash('调休申请已提交，等待审批。', 'success')
        return redirect(url_for('main.timeoff_history'))
    
    return render_template(
        'apply_timeoff.html', 
        title='申请调休',
        available_hours=available_hours
    )

@bp.route('/timeoff/history')
@login_required
def timeoff_history():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', None)
    
    query = TimeOff.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(TimeOff.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    timeoffs = pagination.items
    
    available_hours = calculate_available_timeoff_hours(current_user.id)
    
    return render_template(
        'timeoff_history.html',
        title='调休记录',
        timeoffs=timeoffs,
        pagination=pagination,
        selected_status=status,
        available_hours=available_hours
    )
