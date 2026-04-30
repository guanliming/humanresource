from datetime import date, datetime, timedelta
from calendar import monthrange
from flask import render_template, flash, redirect, url_for, request, jsonify
from flask_login import current_user, login_required
from functools import wraps
from app import db
from app.models import User, Location, Attendance, Leave, Overtime, TimeOffInLieu
from app.utils import get_previous_month_range, is_weekday

from flask import Blueprint

bp = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('您没有权限访问此页面。', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/')
@login_required
@admin_required
def index():
    today = date.today()
    
    total_users = User.query.count()
    admin_users = User.query.filter_by(is_admin=True).count()
    active_locations = Location.query.filter_by(is_active=True).count()
    
    today_attendances = Attendance.query.filter_by(date=today).all()
    checked_in_today = sum(1 for a in today_attendances if a.check_in_time)
    checked_out_today = sum(1 for a in today_attendances if a.check_out_time)
    
    pending_leaves = Leave.query.filter_by(status='pending').count()
    pending_overtimes = Overtime.query.filter_by(status='pending').count()
    pending_timeoffs = TimeOffInLieu.query.filter_by(status='pending').count()
    
    stats = calculate_monthly_stats(today.year, today.month)
    
    return render_template(
        'admin/index.html',
        title='管理仪表盘',
        total_users=total_users,
        admin_users=admin_users,
        active_locations=active_locations,
        checked_in_today=checked_in_today,
        checked_out_today=checked_out_today,
        pending_leaves=pending_leaves,
        pending_overtimes=pending_overtimes,
        pending_timeoffs=pending_timeoffs,
        monthly_stats=stats
    )

@bp.route('/locations')
@login_required
@admin_required
def locations():
    locations = Location.query.order_by(Location.created_at.desc()).all()
    return render_template(
        'admin/locations.html',
        title='打卡地点管理',
        locations=locations
    )

@bp.route('/location/add', methods=['POST'])
@login_required
@admin_required
def add_location():
    name = request.form.get('name')
    latitude = request.form.get('latitude', type=float)
    longitude = request.form.get('longitude', type=float)
    radius = request.form.get('radius', type=int, default=200)
    
    if not all([name, latitude, longitude]):
        flash('请填写完整的地点信息。', 'danger')
        return redirect(url_for('admin.locations'))
    
    location = Location(
        name=name,
        latitude=latitude,
        longitude=longitude,
        radius=radius,
        is_active=True
    )
    db.session.add(location)
    db.session.commit()
    
    flash(f'打卡地点「{name}」已添加成功！', 'success')
    return redirect(url_for('admin.locations'))

@bp.route('/location/<int:id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_location(id):
    location = Location.query.get_or_404(id)
    location.is_active = not location.is_active
    db.session.commit()
    
    status = '已启用' if location.is_active else '已禁用'
    flash(f'打卡地点「{location.name}」{status}。', 'success')
    return redirect(url_for('admin.locations'))

@bp.route('/location/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_location(id):
    location = Location.query.get_or_404(id)
    name = location.name
    db.session.delete(location)
    db.session.commit()
    
    flash(f'打卡地点「{name}」已删除。', 'info')
    return redirect(url_for('admin.locations'))

@bp.route('/users')
@login_required
@admin_required
def users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template(
        'admin/users.html',
        title='用户管理',
        users=users
    )

@bp.route('/user/<int:id>/toggle_admin', methods=['POST'])
@login_required
@admin_required
def toggle_admin(id):
    if id == current_user.id:
        flash('不能修改自己的管理员状态。', 'danger')
        return redirect(url_for('admin.users'))
    
    user = User.query.get_or_404(id)
    user.is_admin = not user.is_admin
    db.session.commit()
    
    status = '已设为管理员' if user.is_admin else '已取消管理员'
    flash(f'用户「{user.name}」{status}。', 'success')
    return redirect(url_for('admin.users'))

@bp.route('/user/<int:id>/reset_password', methods=['POST'])
@login_required
@admin_required
def reset_password(id):
    user = User.query.get_or_404(id)
    default_password = '123456'
    user.set_password(default_password)
    db.session.commit()
    
    flash(f'用户「{user.name}」密码已重置为：{default_password}', 'info')
    return redirect(url_for('admin.users'))

@bp.route('/attendance/all')
@login_required
@admin_required
def all_attendance():
    page = request.args.get('page', 1, type=int)
    user_id = request.args.get('user_id', None, type=int)
    month = request.args.get('month', None)
    status = request.args.get('status', None)
    
    query = Attendance.query
    
    if user_id:
        query = query.filter_by(user_id=user_id)
    
    if month:
        try:
            year, m = map(int, month.split('-'))
            query = query.filter(
                db.func.year(Attendance.date) == year,
                db.func.month(Attendance.date) == m
            )
        except:
            pass
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Attendance.date.desc()).paginate(
        page=page, per_page=30, error_out=False
    )
    
    attendances = pagination.items
    users = User.query.order_by(User.name).all()
    
    return render_template(
        'admin/all_attendance.html',
        title='所有考勤记录',
        attendances=attendances,
        pagination=pagination,
        users=users,
        selected_user=user_id,
        selected_month=month,
        selected_status=status
    )

@bp.route('/leaves/pending')
@login_required
@admin_required
def pending_leaves():
    leaves = Leave.query.filter_by(status='pending').order_by(Leave.created_at.desc()).all()
    return render_template(
        'admin/pending_leaves.html',
        title='待审批请假',
        leaves=leaves
    )

@bp.route('/leave/<int:id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_leave(id):
    leave = Leave.query.get_or_404(id)
    leave.status = 'approved'
    leave.approved_by = current_user.id
    db.session.commit()
    
    flash(f'已批准 {leave.user.name} 的请假申请。', 'success')
    return redirect(url_for('admin.pending_leaves'))

@bp.route('/leave/<int:id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_leave(id):
    leave = Leave.query.get_or_404(id)
    leave.status = 'rejected'
    leave.approved_by = current_user.id
    db.session.commit()
    
    flash(f'已拒绝 {leave.user.name} 的请假申请。', 'info')
    return redirect(url_for('admin.pending_leaves'))

@bp.route('/overtimes/pending')
@login_required
@admin_required
def pending_overtimes():
    overtimes = Overtime.query.filter_by(status='pending').order_by(Overtime.created_at.desc()).all()
    return render_template(
        'admin/pending_overtimes.html',
        title='待审批加班',
        overtimes=overtimes
    )

@bp.route('/overtime/<int:id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_overtime(id):
    overtime = Overtime.query.get_or_404(id)
    overtime.status = 'approved'
    overtime.approved_by = current_user.id
    db.session.commit()
    
    flash(f'已批准 {overtime.user.name} 的加班申请。', 'success')
    return redirect(url_for('admin.pending_overtimes'))

@bp.route('/overtime/<int:id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_overtime(id):
    overtime = Overtime.query.get_or_404(id)
    overtime.status = 'rejected'
    overtime.approved_by = current_user.id
    db.session.commit()
    
    flash(f'已拒绝 {overtime.user.name} 的加班申请。', 'info')
    return redirect(url_for('admin.pending_overtimes'))

@bp.route('/timeoffs/pending')
@login_required
@admin_required
def pending_timeoffs():
    timeoffs = TimeOffInLieu.query.filter_by(status='pending').order_by(TimeOffInLieu.created_at.desc()).all()
    return render_template(
        'admin/pending_timeoffs.html',
        title='待审批调休',
        timeoffs=timeoffs
    )

@bp.route('/timeoff/<int:id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_timeoff(id):
    timeoff = TimeOffInLieu.query.get_or_404(id)
    timeoff.status = 'approved'
    timeoff.approved_by = current_user.id
    db.session.commit()
    
    flash(f'已批准 {timeoff.user.name} 的调休申请。', 'success')
    return redirect(url_for('admin.pending_timeoffs'))

@bp.route('/timeoff/<int:id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_timeoff(id):
    timeoff = TimeOffInLieu.query.get_or_404(id)
    timeoff.status = 'rejected'
    timeoff.approved_by = current_user.id
    db.session.commit()
    
    flash(f'已拒绝 {timeoff.user.name} 的调休申请。', 'info')
    return redirect(url_for('admin.pending_timeoffs'))

@bp.route('/statistics')
@login_required
@admin_required
def statistics():
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    first_day, last_day = get_previous_month_range() if request.args.get('previous') else \
                           (date(year, month, 1), date(year, month, monthrange(year, month)[1]))
    
    stats = calculate_monthly_stats(first_day.year, first_day.month)
    
    return render_template(
        'admin/statistics.html',
        title='考勤统计',
        stats=stats,
        current_year=first_day.year,
        current_month=first_day.month,
        month_name=f'{first_day.year}年{first_day.month}月',
        now=datetime.now()
    )

def calculate_monthly_stats(year, month):
    _, num_days = monthrange(year, month)
    first_day = date(year, month, 1)
    last_day = date(year, month, num_days)
    
    workdays = sum(1 for day in range(1, num_days + 1) if is_weekday(date(year, month, day)))
    
    users = User.query.all()
    
    stats = []
    
    for user in users:
        attendances = Attendance.query.filter(
            Attendance.user_id == user.id,
            Attendance.date >= first_day,
            Attendance.date <= last_day
        ).all()
        
        leaves = Leave.query.filter(
            Leave.user_id == user.id,
            Leave.status == 'approved',
            Leave.start_date <= last_day,
            Leave.end_date >= first_day
        ).all()
        
        attendance_dict = {a.date: a for a in attendances}
        
        work_days_attended = 0
        late_days = 0
        leave_days = 0
        
        for day in range(1, num_days + 1):
            current_date = date(year, month, day)
            
            if not is_weekday(current_date):
                continue
            
            is_leave = False
            for leave in leaves:
                if leave.start_date <= current_date <= leave.end_date:
                    is_leave = True
                    leave_days += 1
                    break
            
            if is_leave:
                continue
            
            if current_date in attendance_dict:
                attendance = attendance_dict[current_date]
                
                if attendance.check_in_time and attendance.check_out_time:
                    work_days_attended += 1
                
                if attendance.check_in_status == 'late':
                    late_days += 1
        
        stats.append({
            'user': user,
            'total_workdays': workdays,
            'work_days_attended': work_days_attended,
            'late_days': late_days,
            'leave_days': leave_days,
            'absent_days': max(0, workdays - work_days_attended - leave_days)
        })
    
    return stats
