from app import create_app, db
from app.models import User, Location, Attendance, Leave, Overtime, TimeOff

app = create_app()

with app.app_context():
    print('正在更新数据库表...')
    db.create_all()
    print('数据库表更新完成！')
    print('新添加的表: overtime, timeoff')
