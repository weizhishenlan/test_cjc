from flask import Flask
from flask_login import LoginManager
from config import Config
from models import db, User
from utils import hash_password
from routes import bp

app = Flask(__name__)

app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager(app)

login_manager.login_view = 'main.login'


@login_manager.user_loader
def load_user(user_id):
    # SQLAlchemy 2.x 推荐写法
    return db.session.get(User, int(user_id))


app.register_blueprint(bp)

with app.app_context():

    db.create_all()

    # 默认管理员
    if not User.query.filter_by(username='admin').first():

        admin = User(
            username='admin',
            password=hash_password('123456'),
            role='admin',
            real_name='管理员'
        )

        db.session.add(admin)

    # 默认系统管理员
    if not User.query.filter_by(username='root').first():

        super_admin = User(
            username='root',
            password=hash_password('root123'),
            role='superadmin',
            real_name='系统管理员'
        )

        db.session.add(super_admin)

    db.session.commit()

    print("系统初始化完成")
    print("管理员：admin / 123456")
    print("系统管理员：root / root123")


if __name__ == '__main__':
    app.run(debug=True)