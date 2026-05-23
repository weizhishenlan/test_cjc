from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response
from flask_login import login_user, logout_user, login_required, current_user
import csv
import io
from models import (
    db, User, Employee, Leave, Notice, Document, UpdateLog, SystemLog, PasswordResetRequest
)
from utils import check_password, hash_password

bp = Blueprint('main', __name__)


# 系统日志记录
def add_log(action):
    log = SystemLog(
        username=current_user.username if current_user.is_authenticated else '未登录',
        action=action
    )
    db.session.add(log)
    db.session.commit()


@bp.route('/')
@login_required
def index():
    todos = []

    # 1. 普通员工身份提醒
    if current_user.role == 'user':
        emp_info = Employee.query.filter_by(name=current_user.real_name).first()
        if emp_info:
            log = UpdateLog.query.filter_by(emp_id=emp_info.id).order_by(UpdateLog.id.desc()).first()
            if log:
                todos.append({
                    'tag': '资料修改',
                    'content': f'您提交的个人信息修改申请目前处于【{log.status}】状态。'
                })

        latest_doc = Document.query.filter_by(author_id=current_user.id).order_by(Document.id.desc()).first()

        if latest_doc:
            todos.append({
                'tag': '公文提交',
                'content': f'您提交的公文《{latest_doc.title}》最新的进展状态为：【{latest_doc.status}】。'
            })

    # 2. 部门/常规管理员身份提醒
    elif current_user.role == 'admin':

        pending_docs_count = Document.query.filter_by(status='待审批').count()

        if pending_docs_count > 0:
            todos.append({
                'tag': '公文审批',
                'content': f'系统当前有 {pending_docs_count} 份新公文等待您的审核，请及时前往公文中心处理。'
            })

        pending_leaves_count = Leave.query.filter_by(status='待审批').count()

        if pending_leaves_count > 0:
            todos.append({
                'tag': '考勤审批',
                'content': f'当前有 {pending_leaves_count} 项考勤请假申请需要您进行审批。'
            })

    # 3. 系统管理员(superadmin)身份提醒
    elif current_user.role == 'superadmin':

        pending_resets = PasswordResetRequest.query.filter_by(status='待审核').all()

        for req in pending_resets:
            todos.append({
                'tag': '密码重置申请',
                'content': f'账号 [{req.username}] 提交了重置密码申请，核实电话为：{req.phone}。请致电确认后予以审核。'
            })

        error_logs = SystemLog.query.filter(
            SystemLog.action.like('%错误%') |
            SystemLog.action.like('%异常%') |
            SystemLog.action.like('%失败%') |
            SystemLog.action.like('%无权限%')
        ).order_by(SystemLog.create_time.desc()).limit(3).all()

        for error in error_logs:
            todos.append({
                'tag': '系统运行警报',
                'content': f'异常日志 -> 用户 [{error.username}]: {error.action} ({error.create_time.strftime("%m-%d %H:%M")})'
            })

    return render_template('index.html', user=current_user, todos=todos)


# ==========================
# 注册、登录、登出、密码修改逻辑
# ==========================

@bp.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        username = request.form.get('username')
        real_name = request.form.get('real_name')
        password = request.form.get('password')

        emp_exists = Employee.query.filter_by(name=real_name).first()

        if not emp_exists:
            flash("您并非本公司员工", "danger")
            return redirect(url_for('main.register'))

        if User.query.filter_by(username=username).first():
            flash("用户名已存在", "warning")
            return redirect(url_for('main.register'))

        user = User(
            username=username,
            real_name=real_name,
            password=hash_password(password),
            role='user'
        )

        db.session.add(user)
        db.session.commit()

        flash("注册成功", "success")

        return redirect(url_for('main.login'))

    return render_template('register.html')


@bp.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()

        if user and check_password(user.password, password):

            login_user(user)

            log = SystemLog(username=user.username, action='登录系统')

            db.session.add(log)
            db.session.commit()

            flash("登录成功", "success")

            return redirect(url_for('main.index'))

        flash("用户名或密码错误", "danger")

    return render_template('login.html')


@bp.route('/logout')
@login_required
def logout():

    add_log('退出系统')

    logout_user()

    return redirect(url_for('main.login'))


# 修改密码
@bp.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():

    if request.method == 'POST':

        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        if not check_password(current_user.password, old_password):
            flash("原密码校验失败，请输入正确的原密码！", "danger")
            return redirect(url_for('main.change_password'))

        if new_password != confirm_password:
            flash("两次输入的新密码不一致，请重新核对！", "danger")
            return redirect(url_for('main.change_password'))

        current_user.password = hash_password(new_password)

        db.session.commit()

        add_log('用户自行成功修改密码')

        flash("密码修改成功！", "success")

        return redirect(url_for('main.index'))

    return render_template('change_password.html')


# 重置密码申请
@bp.route('/reset_password_request', methods=['GET', 'POST'])
def reset_password_request():

    if request.method == 'POST':

        username = request.form.get('username')
        phone = request.form.get('phone')

        user = User.query.filter_by(username=username).first()

        if not user:
            flash("该用户名不存在", "danger")
            return redirect(url_for('main.reset_password_request'))

        emp = Employee.query.filter_by(name=user.real_name).first()

        if not emp or emp.phone != phone:
            flash("手机号与员工档案记录不匹配，无法提交申请！", "danger")
            return redirect(url_for('main.reset_password_request'))

        existing = PasswordResetRequest.query.filter_by(
            username=username,
            status='待审核'
        ).first()

        if existing:
            flash("已有正在处理中的重置密码申请，请勿重复提交", "warning")
            return redirect(url_for('main.login'))

        new_req = PasswordResetRequest(
            username=username,
            phone=phone,
            status='待审核'
        )

        db.session.add(new_req)
        db.session.commit()

        flash("重置密码申请已提交！系统管理员将致电询问核准，请耐心等待。", "success")

        return redirect(url_for('main.login'))

    return render_template('reset_password_request.html')


# ==========================
# 业务模块：员工、请假、公文、公告
# ==========================

@bp.route('/employee', methods=['GET', 'POST'])
@login_required
def employee():

    if current_user.role in ['admin', 'superadmin']:

        if request.method == 'POST':

            action = request.form.get('action')

            if action == 'add':

                emp = Employee(
                    name=request.form.get('name'),
                    department=request.form.get('department'),
                    position=request.form.get('position'),
                    phone=request.form.get('phone'),
                    email=request.form.get('email')
                )

                db.session.add(emp)

                add_log(f'新增员工 {emp.name}')

                flash("员工添加成功", "success")

            elif action == 'approve_update':

                log_id = request.form.get('log_id')
                res = request.form.get('res')

                # 修改处
                log = db.session.get(UpdateLog, log_id)

                if log and log.status == '待审核':

                    if res == 'pass':

                        # 修改处
                        emp = db.session.get(Employee, log.emp_id)

                        if emp:
                            emp.department = log.department
                            emp.position = log.position
                            emp.phone = log.phone
                            emp.email = log.email

                        log.status = '已通过'

                        add_log(f'批准员工资料修改 {log.name}')

                    else:

                        log.status = '已拒绝'

                        add_log(f'拒绝员工资料修改 {log.name}')

                    db.session.commit()

                return redirect(url_for('main.employee'))

        employees = Employee.query.all()

        pending_updates = UpdateLog.query.filter_by(status='待审核').all()

        return render_template(
            'employee.html',
            employees=employees,
            pending_updates=pending_updates
        )

    else:

        emp_info = Employee.query.filter_by(
            name=current_user.real_name
        ).first()

        if request.method == 'POST':

            existing = UpdateLog.query.filter_by(
                emp_id=emp_info.id,
                status='待审核'
            ).first()

            if existing:

                flash("已有待审核申请", "warning")

            else:

                new_log = UpdateLog(
                    emp_id=emp_info.id,
                    name=emp_info.name,
                    department=request.form.get('department'),
                    position=request.form.get('position'),
                    phone=request.form.get('phone'),
                    email=request.form.get('email')
                )

                db.session.add(new_log)

                db.session.commit()

                add_log('提交员工资料修改申请')

                flash("申请已提交", "success")

                return redirect(url_for('main.employee'))

        return render_template('employee.html', emp=emp_info)


@bp.route('/leave', methods=['GET', 'POST'])
@login_required
def leave():

    if request.method == 'POST':

        if current_user.role in ['admin', 'superadmin']:

            # 修改处
            lv = db.session.get(
                Leave,
                request.form.get('leave_id')
            )

            if lv:

                lv.status = (
                    '已通过'
                    if request.form.get('action') == 'approve'
                    else '已拒绝'
                )

                lv.admin_remark = request.form.get('remark')

                add_log(f'审批请假申请 {lv.applicant_name}')

        else:

            start_date = request.form.get('start_date')
            end_date = request.form.get('end_date')

            if start_date and end_date and start_date > end_date:

                flash("申请失败：起始日期不能晚于结束日期！", "danger")

                return redirect(url_for('main.leave'))

            lv = Leave(
                user_id=current_user.id,
                applicant_name=current_user.real_name,
                start_date=start_date,
                end_date=end_date,
                reason=request.form.get('reason')
            )

            db.session.add(lv)

            add_log('提交请假申请')

        db.session.commit()

        return redirect(url_for('main.leave'))

    leaves = (
        Leave.query.all()
        if current_user.role in ['admin', 'superadmin']
        else Leave.query.filter_by(user_id=current_user.id).all()
    )

    return render_template('leave.html', leaves=leaves)


@bp.route('/document', methods=['GET', 'POST'])
@login_required
def document():

    if request.method == 'POST':

        if current_user.role in ['admin', 'superadmin']:

            # 修改处
            doc = db.session.get(
                Document,
                request.form.get('doc_id')
            )

            action = request.form.get('action')

            if doc:

                if action == 'delete':

                    db.session.delete(doc)

                    add_log(f'删除公文 {doc.title}')

                else:

                    doc.status = '已通过'

                    add_log(f'审批公文 {doc.title}')

        else:

            doc = Document(
                title=request.form.get('title'),
                doc_type=request.form.get('doc_type'),
                author_id=current_user.id,
                author_name=current_user.real_name,
                content=request.form.get('content')
            )

            db.session.add(doc)

            add_log(f'提交公文 {doc.title}')

        db.session.commit()

        return redirect(url_for('main.document'))

    docs = (
        Document.query.all()
        if current_user.role in ['admin', 'superadmin']
        else Document.query.filter(
            (Document.author_id == current_user.id) |
            (Document.status == '已通过')
        ).all()
    )

    return render_template('document.html', docs=docs)


@bp.route('/notice', methods=['GET', 'POST'])
@login_required
def notice():

    if request.method == 'POST':

        if current_user.role in ['admin', 'superadmin']:

            action = request.form.get('action')

            if action == 'delete':

                notice_id = request.form.get('notice_id')

                # 修改处
                nt = db.session.get(Notice, notice_id)

                if nt:

                    db.session.delete(nt)

                    db.session.commit()

                    add_log(f'删除公告 {nt.title}')

                    flash("公告删除成功", "success")

            else:

                notice = Notice(
                    title=request.form.get('title'),
                    content=request.form.get('content')
                )

                db.session.add(notice)

                db.session.commit()

                add_log(f'发布公告 {notice.title}')

                flash("公告发布成功", "success")

            return redirect(url_for('main.notice'))

    notices = Notice.query.order_by(
        Notice.create_time.desc()
    ).all()

    return render_template('notice.html', notices=notices)


# ==========================
# 系统管理员核心功能
# ==========================

# 1. 权限调度与实名管理
@bp.route('/system/roles', methods=['GET', 'POST'])
@login_required
def system_roles():

    if current_user.role != 'superadmin':

        flash("无权限访问", "danger")

        return redirect(url_for('main.index'))

    if request.method == 'POST':

        action = request.form.get('action')

        if action == 'update_role':

            user_id = request.form.get('user_id')
            role = request.form.get('role')
            real_name = request.form.get('real_name')

            # 修改处
            user = db.session.get(User, user_id)

            if user:

                if real_name:

                    emp_exists = Employee.query.filter_by(
                        name=real_name
                    ).first()

                    if not emp_exists:

                        flash(
                            f"核验失败：员工档案中不存在姓名为 [{real_name}] 的记录，请先添加员工！",
                            "danger"
                        )

                        return redirect(url_for('main.system_roles'))

                    user.real_name = real_name

                user.role = role

                db.session.commit()

                add_log(
                    f'修改用户权限/姓名 {user.username} -> {role}/{real_name}'
                )

                flash("权限及实名信息修改成功", "success")

            return redirect(url_for('main.system_roles'))

    users = User.query.all()

    return render_template('system_roles.html', users=users)


# 2. 账密重置管理
@bp.route('/system/passwords', methods=['GET', 'POST'])
@login_required
def system_passwords():

    if current_user.role != 'superadmin':

        flash("无权限访问", "danger")

        return redirect(url_for('main.index'))

    if request.method == 'POST':

        action = request.form.get('action')

        # 强制重置密码
        if action == 'reset_pwd':

            user_id = request.form.get('user_id')

            # 修改处
            user = db.session.get(User, user_id)

            if user:

                user.password = hash_password('123')

                db.session.commit()

                add_log(f'强制重置用户密码 {user.username}')

                flash(
                    f"已将 {user.username} 的密码重置为 123",
                    "success"
                )

        # 审核密码重置申请
        elif action == 'approve_reset':

            req_id = request.form.get('req_id')
            res = request.form.get('res')

            # 修改处
            req = db.session.get(
                PasswordResetRequest,
                req_id
            )

            if req and req.status == '待审核':

                if res == 'pass':

                    user = User.query.filter_by(
                        username=req.username
                    ).first()

                    if user:

                        user.password = hash_password('123456')

                        req.status = '已重置'

                        db.session.commit()

                        add_log(
                            f'审批通过并重置用户密码 {req.username}'
                        )

                        flash(
                            f"已批准并重置 {req.username} 的密码为 123456",
                            "success"
                        )

                else:

                    req.status = '已拒绝'

                    db.session.commit()

                    add_log(
                        f'拒绝用户密码重置申请 {req.username}'
                    )

                    flash(
                        f"已拒绝 {req.username} 的密码重置申请",
                        "warning"
                    )

            return redirect(url_for('main.system_passwords'))

    users = User.query.all()

    reset_requests = PasswordResetRequest.query.order_by(
        PasswordResetRequest.create_time.desc()
    ).all()

    return render_template(
        'system_passwords.html',
        users=users,
        reset_requests=reset_requests
    )


# 3. 系统运行日志查看
@bp.route('/system/logs')
@login_required
def system_logs():

    if current_user.role != 'superadmin':

        flash("无权限访问", "danger")

        return redirect(url_for('main.index'))

    logs = SystemLog.query.order_by(
        SystemLog.create_time.desc()
    ).all()

    return render_template(
        'system_logs.html',
        logs=logs
    )


# 4. 系统运行日志下载
@bp.route('/system/logs/download')
@login_required
def download_logs():

    if current_user.role != 'superadmin':
        return "无权限", 403

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow(['操作用户', '操作内容', '发生时间'])

    logs = SystemLog.query.order_by(
        SystemLog.create_time.desc()
    ).all()

    for log in logs:

        writer.writerow([
            log.username,
            log.action,
            log.create_time
        ])

    response = make_response(output.getvalue())

    response.headers[
        "Content-Disposition"
    ] = "attachment; filename=system_logs.csv"

    response.headers[
        "Content-type"
    ] = "text/csv; charset=utf-8-sig"

    add_log('导出系统运行日志CSV')

    return response


# 5. 系统核心数据备份
@bp.route('/system/backup')
@login_required
def backup_data():

    if current_user.role != 'superadmin':
        return "无权限", 403

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow(['--- 系统账号数据 ---'])

    writer.writerow([
        '用户ID',
        '用户名',
        '系统角色',
        '真实姓名',
        '创建时间'
    ])

    for u in User.query.all():

        writer.writerow([
            u.id,
            u.username,
            u.role,
            u.real_name,
            u.create_time
        ])

    writer.writerow([])

    writer.writerow(['--- 员工档案数据 ---'])

    writer.writerow([
        '员工ID',
        '姓名',
        '部门',
        '职位',
        '手机号',
        '邮箱'
    ])

    for emp in Employee.query.all():

        writer.writerow([
            emp.id,
            emp.name,
            emp.department,
            emp.position,
            emp.phone,
            emp.email
        ])

    response = make_response(output.getvalue())

    response.headers[
        "Content-Disposition"
    ] = "attachment; filename=core_system_backup.csv"

    response.headers[
        "Content-type"
    ] = "text/csv; charset=utf-8-sig"

    add_log('导出系统核心数据备份CSV')

    return response