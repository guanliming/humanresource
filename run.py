from app import create_app, db
from app.models import User, Location, Attendance, Leave

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Location': Location,
        'Attendance': Attendance,
        'Leave': Leave
    }

@app.context_processor
def inject_now():
    from datetime import datetime
    return {'now': datetime.now()}

@app.context_processor
def inject_config():
    from flask import current_app
    return {'config': current_app.config}

if __name__ == '__main__':
    print('='*50)
    print('考勤系统启动中...')
    print('='*50)
    print('\n默认账户:')
    print('  管理员: admin / admin123')
    print('  普通用户: user1 / 123456')
    print('\n访问地址: http://localhost:5000')
    print('\n请确保:')
    print('  1. MySQL数据库已启动')
    print('  2. 已创建数据库: humanresource')
    print('  3. 已运行初始化脚本: python init_db.py')
    print('='*50 + '\n')
    
    app.run(debug=True, host='0.0.0.0', port=5000)
