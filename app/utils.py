from math import sin, cos, sqrt, atan2, radians
from datetime import datetime, date, time, timedelta
from config import Config

def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371.0
    
    lat1 = radians(lat1)
    lon1 = radians(lon1)
    lat2 = radians(lat2)
    lon2 = radians(lon2)
    
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    
    a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    
    distance = R * c * 1000
    
    return distance

def is_within_geofence(user_lat, user_lon, location_lat, location_lon, radius=Config.GEOFENCE_RADIUS):
    distance = calculate_distance(user_lat, user_lon, location_lat, location_lon)
    return distance <= radius, distance

def parse_time(time_str):
    if isinstance(time_str, time):
        return time_str
    if isinstance(time_str, datetime):
        return time_str.time()
    return datetime.strptime(time_str, '%H:%M').time()

def calculate_check_in_status(check_in_time):
    if not check_in_time:
        return 'missing'
    
    check_in_time_obj = check_in_time.time()
    core_start = parse_time(Config.CORE_START_TIME)
    
    if check_in_time_obj <= core_start:
        return 'on_time'
    else:
        return 'late'

def calculate_check_out_status(check_out_time):
    if not check_out_time:
        return 'missing'
    
    check_out_time_obj = check_out_time.time()
    core_end = parse_time(Config.CORE_END_TIME)
    
    if check_out_time_obj >= core_end:
        return 'on_time'
    else:
        return 'early_leave'

def calculate_work_hours(check_in_time, check_out_time):
    if not check_in_time or not check_out_time:
        return 0
    
    delta = check_out_time - check_in_time
    hours = delta.total_seconds() / 3600
    
    lunch_start = datetime.combine(check_in_time.date(), parse_time('12:00'))
    lunch_end = datetime.combine(check_in_time.date(), parse_time('13:00'))
    
    lunch_overlap_start = max(check_in_time, lunch_start)
    lunch_overlap_end = min(check_out_time, lunch_end)
    
    if lunch_overlap_start < lunch_overlap_end:
        lunch_hours = (lunch_overlap_end - lunch_overlap_start).total_seconds() / 3600
        hours = max(0, hours - lunch_hours)
    
    return round(hours, 2)

def get_attendance_status(check_in_status, check_out_status, work_hours, is_leave=False):
    if is_leave:
        return 'leave'
    
    if check_in_status == 'missing' and check_out_status == 'missing':
        return 'absent'
    
    if check_in_status == 'late' or check_out_status == 'early_leave':
        if work_hours < Config.MIN_WORK_HOURS:
            return 'half_day'
        return 'late_early'
    
    if work_hours < Config.MIN_WORK_HOURS:
        return 'half_day'
    
    return 'full_day'

def get_previous_month_range():
    today = date.today()
    first_day_of_current_month = date(today.year, today.month, 1)
    last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
    first_day_of_previous_month = date(last_day_of_previous_month.year, last_day_of_previous_month.month, 1)
    
    return first_day_of_previous_month, last_day_of_previous_month

def is_weekday(d):
    return d.weekday() < 5
