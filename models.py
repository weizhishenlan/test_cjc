from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(64), unique=True, nullable=False)

    password = db.Column(db.String(128), nullable=False)

    # user / admin / superadmin
    role = db.Column(db.String(32), default='user')

    real_name = db.Column(db.String(64))

    create_time = db.Column(db.DateTime, default=datetime.utcnow)


class Employee(db.Model):
    __tablename__ = 'employee'

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(64), nullable=False)

    department = db.Column(db.String(64))

    position = db.Column(db.String(64))

    phone = db.Column(db.String(20))

    email = db.Column(db.String(64))


class UpdateLog(db.Model):
    __tablename__ = 'update_log'

    id = db.Column(db.Integer, primary_key=True)

    emp_id = db.Column(db.Integer)

    name = db.Column(db.String(64))

    department = db.Column(db.String(64))

    position = db.Column(db.String(64))

    phone = db.Column(db.String(20))

    email = db.Column(db.String(64))

    status = db.Column(db.String(20), default='待审核')


class Leave(db.Model):
    __tablename__ = 'leave'

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    start_date = db.Column(db.String(20))

    end_date = db.Column(db.String(20))

    reason = db.Column(db.String(255))

    status = db.Column(db.String(20), default='待审批')

    admin_remark = db.Column(db.String(255))

    applicant_name = db.Column(db.String(64))


class Notice(db.Model):
    __tablename__ = 'notice'

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(128))

    content = db.Column(db.Text)

    create_time = db.Column(db.DateTime, server_default=db.func.now())


class Document(db.Model):
    __tablename__ = 'document'

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(128))

    doc_type = db.Column(db.String(32))

    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    author_name = db.Column(db.String(64))

    content = db.Column(db.Text)

    status = db.Column(db.String(20), default='待审批')

    admin_remark = db.Column(db.String(255))


# 新增：系统日志表
class SystemLog(db.Model):
    __tablename__ = 'system_log'

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(64))

    action = db.Column(db.String(255))

    create_time = db.Column(db.DateTime, default=datetime.utcnow)

# 新增：密码重置申请表
class PasswordResetRequest(db.Model):
    __tablename__ = 'password_reset_request'

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(64), nullable=False)

    phone = db.Column(db.String(20), nullable=False)

    status = db.Column(db.String(20), default='待审核')

    create_time = db.Column(db.DateTime, default=datetime.utcnow)