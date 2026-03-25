import sys
from sqlalchemy.exc import IntegrityError
from app import create_app, db
from app.models import User, Challenge

app = create_app()


def init_db():
    with app.app_context():
        db.create_all()
        # ensure default admin exists; handle unique-constraint safely
        user = User.query.filter_by(username='admin').first()
        if user is None:
            try:
                admin = User(username='admin', email='admin@example.com', is_admin=True)
                admin.set_password('admin')
                db.session.add(admin)
                db.session.commit()
                print('默认管理员已创建: admin')
            except IntegrityError:
                db.session.rollback()
                # possible race or existing record with same unique field(s)
                existing = User.query.filter((User.username == 'admin') | (User.email == 'admin@example.com')).first()
                if existing:
                    existing.is_admin = True
                    if not existing.password_hash:
                        existing.set_password('admin')
                    db.session.commit()
                    print('冲突发生，已将已有用户设置为管理员')
                else:
                    print('冲突发生但找不到已有用户，已回滚')
        else:
            changed = False
            if not user.is_admin:
                user.is_admin = True
                changed = True
            if not user.password_hash:
                user.set_password('admin')
                changed = True
            if changed:
                db.session.commit()
            print('数据库已初始化（管理员已存在）')


def main(argv):
    if len(argv) >= 2 and argv[1] == 'init-db':
        init_db()
    elif len(argv) >= 2 and argv[1] == 'run':
        app.run(host='0.0.0.0', port=5000, debug=True)
    else:
        print('用法: python run.py [init-db|run]')


if __name__ == '__main__':
    main(sys.argv)
