from app import create_app, db
from app.models import User, Location, Attendance, Leave, TimeOff, Overtime

app = create_app()

with app.app_context():
    print('正在创建数据库表...')
    db.create_all()
    print('数据库表创建完成！')
    
    print('\n正在检查是否已有管理员账户...')
    admin = User.query.filter_by(username='admin').first()
    
    if not admin:
        print('正在创建默认管理员账户...')
        admin = User(
            username='admin',
            name='系统管理员',
            email='admin@example.com',
            department='管理部',
            is_admin=True
        )
        admin.set_password('admin123')
        db.session.add(admin)
        print('管理员账户创建成功！')
        print('  用户名: admin')
        print('  密码: admin123')
    else:
        print('管理员账户已存在。')
    
    print('\n正在检查是否已有示例打卡地点...')
    location = Location.query.filter_by(name='公司总部').first()
    
    if not location:
        print('正在创建示例打卡地点...')
        location = Location(
            name='公司总部',
            latitude=39.9042,
            longitude=116.4074,
            radius=200,
            is_active=True
        )
        db.session.add(location)
        print('示例打卡地点创建成功！')
        print('  名称: 公司总部')
        print('  坐标: 39.9042, 116.4074 (北京天安门)')
        print('  范围: 200米')
    else:
        print('示例打卡地点已存在。')
    
    print('\n正在创建示例普通用户...')
    user1 = User.query.filter_by(username='user1').first()
    
    if not user1:
        user1 = User(
            username='user1',
            name='张三',
            email='zhangsan@example.com',
            department='技术部',
            is_admin=False
        )
        user1.set_password('123456')
        db.session.add(user1)
        print('示例用户1创建成功！')
        print('  用户名: user1')
        print('  密码: 123456')
    else:
        print('示例用户1已存在。')
    
    user2 = User.query.filter_by(username='user2').first()
    
    if not user2:
        user2 = User(
            username='user2',
            name='李四',
            email='lisi@example.com',
            department='市场部',
            is_admin=False
        )
        user2.set_password('123456')
        db.session.add(user2)
        print('示例用户2创建成功！')
        print('  用户名: user2')
        print('  密码: 123456')
    else:
        print('示例用户2已存在。')
    
    db.session.commit()
    
    print('\n' + '='*50)
    print('数据库初始化完成！')
    print('='*50)
    print('\n默认账户信息:')
    print('  管理员: admin / admin123')
    print('  普通用户: user1 / 123456')
    print('  普通用户: user2 / 123456')
    print('\n请在MySQL中创建数据库:')
    print('  CREATE DATABASE humanresource CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;')
