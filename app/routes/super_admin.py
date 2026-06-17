from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import (
    User, Video, Comment, Gift, Message, Notice,
    WithdrawalRequest, SiteConfig, GAMES, ROSE_PACKAGES
)

bp = Blueprint('super_admin', __name__)


def super_admin_required():
    if not current_user.is_authenticated or not current_user.is_super_admin():
        flash('Super Admin access required.', 'danger')
        return redirect(url_for('main.index'))
    return None


@bp.route('/dashboard')
@login_required
def dashboard():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    stats = {
        'total_users': User.query.count(),
        'total_videos': Video.query.count(),
        'total_comments': Comment.query.count(),
        'total_gifts': db.session.query(db.func.sum(Gift.amount)).scalar() or 0,
        'pending_withdrawals': WithdrawalRequest.query.filter_by(status='pending').count(),
        'blocked_users': User.query.filter_by(is_blocked=True).count(),
        'admins': User.query.filter(User.role.in_(['admin', 'super_admin'])).count()
    }

    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    recent_videos = Video.query.order_by(Video.created_at.desc()).limit(10).all()
    pending_withdrawals = WithdrawalRequest.query.filter_by(status='pending').order_by(
        WithdrawalRequest.created_at.desc()
    ).all()

    return render_template(
        'super_admin_dashboard.html',
        stats=stats,
        recent_users=recent_users,
        recent_videos=recent_videos,
        pending_withdrawals=pending_withdrawals,
        games=GAMES
    )


@bp.route('/users')
@login_required
def users():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    game_filter = request.args.get('game', '')
    role_filter = request.args.get('role', '')

    users_query = User.query
    if game_filter:
        users_query = users_query.filter_by(game=game_filter)
    if role_filter:
        users_query = users_query.filter_by(role=role_filter)

    users = users_query.order_by(User.created_at.desc()).all()
    return render_template(
        'super_admin_users.html',
        users=users,
        game_filter=game_filter,
        role_filter=role_filter,
        games=GAMES
    )


@bp.route('/user/<int:user_id>/role', methods=['POST'])
@login_required
def change_role(user_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')

    if new_role not in ['user', 'admin', 'super_admin']:
        flash('Invalid role.', 'danger')
        return redirect(url_for('super_admin.users'))

    if user.id == current_user.id and new_role != 'super_admin':
        super_admin_count = User.query.filter_by(role='super_admin').count()
        if super_admin_count <= 1:
            flash('Cannot demote the last super admin.', 'danger')
            return redirect(url_for('super_admin.users'))

    user.role = new_role
    db.session.commit()
    flash(f'{user.username} is now a {new_role}.', 'success')
    return redirect(url_for('super_admin.users'))


@bp.route('/user/<int:user_id>/block', methods=['POST'])
@login_required
def block_user(user_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    user = User.query.get_or_404(user_id)
    user.is_blocked = True
    db.session.commit()
    flash(f'User {user.username} has been blocked.', 'success')
    return redirect(url_for('super_admin.users'))


@bp.route('/user/<int:user_id>/unblock', methods=['POST'])
@login_required
def unblock_user(user_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    user = User.query.get_or_404(user_id)
    user.is_blocked = False
    db.session.commit()
    flash(f'User {user.username} has been unblocked.', 'success')
    return redirect(url_for('super_admin.users'))


@bp.route('/user/<int:user_id>/roses', methods=['POST'])
@login_required
def manage_roses(user_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    user = User.query.get_or_404(user_id)
    action = request.form.get('action')
    amount = request.form.get('amount', type=int)

    if not amount or amount <= 0:
        flash('Please enter a valid amount.', 'danger')
        return redirect(url_for('super_admin.users'))

    if action == 'add':
        user.roses += amount
        db.session.commit()
        flash(f'Added {amount} roses to {user.username}.', 'success')
    elif action == 'deduct':
        if user.roses < amount:
            flash('Insufficient balance.', 'danger')
            return redirect(url_for('super_admin.users'))
        user.roses -= amount
        db.session.commit()
        flash(f'Deducted {amount} roses from {user.username}.', 'success')

    return redirect(url_for('super_admin.users'))


@bp.route('/rose-management')
@login_required
def rose_management():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    search = request.args.get('search', '').strip()
    users_query = User.query

    if search:
        users_query = users_query.filter(User.username.ilike(f'%{search}%'))

    users = users_query.order_by(User.created_at.desc()).all()
    return render_template('rose_management.html', users=users, search=search, games=GAMES)


@bp.route('/withdrawals')
@login_required
def withdrawals():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    status_filter = request.args.get('status', 'pending')

    query = WithdrawalRequest.query
    if status_filter:
        query = query.filter_by(status=status_filter)

    withdrawals = query.order_by(WithdrawalRequest.created_at.desc()).all()
    return render_template(
        'super_admin_withdrawals.html',
        withdrawals=withdrawals,
        status_filter=status_filter,
        games=GAMES
    )


@bp.route('/withdrawal/<int:request_id>/approve', methods=['POST'])
@login_required
def approve_withdrawal(request_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    req = WithdrawalRequest.query.get_or_404(request_id)

    if req.status != 'pending':
        flash('This request has already been processed.', 'warning')
        return redirect(url_for('super_admin.withdrawals'))

    user = User.query.get(req.user_id)
    if user.roses < req.amount:
        flash('User has insufficient roses.', 'danger')
        return redirect(url_for('super_admin.withdrawals'))

    user.roses -= req.amount
    req.status = 'approved'
    req.processed_at = db.func.now()
    req.processed_by_id = current_user.id

    msg = Message(
        sender_id=current_user.id,
        receiver_id=user.id,
        subject='Withdrawal Approved',
        content=f'Your withdrawal request for {req.amount} roses has been approved and credited to your bank account ({req.bank_name} - {req.account_number}).'
    )
    db.session.add(msg)
    db.session.commit()

    flash(f'Withdrawal request approved for {user.username}.', 'success')
    return redirect(url_for('super_admin.withdrawals'))


@bp.route('/withdrawal/<int:request_id>/reject', methods=['POST'])
@login_required
def reject_withdrawal(request_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    req = WithdrawalRequest.query.get_or_404(request_id)
    req.status = 'rejected'
    req.processed_at = db.func.now()
    req.processed_by_id = current_user.id

    user = User.query.get(req.user_id)
    msg = Message(
        sender_id=current_user.id,
        receiver_id=user.id,
        subject='Withdrawal Rejected',
        content=f'Your withdrawal request for {req.amount} roses has been rejected. Please contact admin for more information.'
    )
    db.session.add(msg)
    db.session.commit()

    flash('Withdrawal request rejected.', 'success')
    return redirect(url_for('super_admin.withdrawals'))


@bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    if request.method == 'POST':
        for package in ROSE_PACKAGES:
            price_key = f'rose_price_{package}'
            price = request.form.get(price_key, type=int)
            if price and price > 0:
                SiteConfig.set(price_key, str(price))

        contact_info = request.form.get('contact_info', '').strip()
        if contact_info:
            SiteConfig.set('contact_info', contact_info)

        min_withdrawal = request.form.get('min_withdrawal', type=int)
        if min_withdrawal and min_withdrawal > 0:
            SiteConfig.set('min_withdrawal', str(min_withdrawal))

        whatsapp_link = request.form.get('whatsapp_link', '').strip()
        SiteConfig.set('whatsapp_link', whatsapp_link)

        telegram_link = request.form.get('telegram_link', '').strip()
        SiteConfig.set('telegram_link', telegram_link)

        db.session.commit()
        flash('Settings updated successfully.', 'success')
        return redirect(url_for('super_admin.settings'))

    rose_prices = {}
    for package in ROSE_PACKAGES:
        rose_prices[package] = SiteConfig.get(f'rose_price_{package}', str(package * 100))

    contact_info = SiteConfig.get('contact_info', 'Contact admin@gaminghub.ng for assistance.')
    min_withdrawal = SiteConfig.get('min_withdrawal', '100')
    whatsapp_link = SiteConfig.get('whatsapp_link', '#')
    telegram_link = SiteConfig.get('telegram_link', '#')

    return render_template(
        'super_admin_settings.html',
        rose_prices=rose_prices,
        contact_info=contact_info,
        min_withdrawal=min_withdrawal,
        whatsapp_link=whatsapp_link,
        telegram_link=telegram_link,
        rose_packages=ROSE_PACKAGES,
        games=GAMES
    )


@bp.route('/video/<int:video_id>/delete', methods=['POST'])
@login_required
def delete_video(video_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    video = Video.query.get_or_404(video_id)
    db.session.delete(video)
    db.session.commit()
    flash('Video deleted successfully.', 'success')
    return redirect(request.referrer or url_for('super_admin.dashboard'))


# Notice management for super admin
@bp.route('/notices')
@login_required
def manage_notices():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    notices = Notice.query.order_by(Notice.created_at.desc()).all()
    return render_template('super_admin_notices.html', notices=notices, games=GAMES)


@bp.route('/notice/<int:notice_id>/delete', methods=['POST'])
@login_required
def delete_notice(notice_id):
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    notice = Notice.query.get_or_404(notice_id)
    db.session.delete(notice)
    db.session.commit()
    flash('Notice deleted.', 'success')
    return redirect(url_for('super_admin.manage_notices'))


@bp.route('/notices/delete-batch', methods=['POST'])
@login_required
def delete_notices_batch():
    redirect_resp = super_admin_required()
    if redirect_resp:
        return redirect_resp

    notice_ids = request.form.getlist('notice_ids', type=int)
    if not notice_ids:
        flash('No notices selected.', 'warning')
        return redirect(url_for('super_admin.manage_notices'))

    count = 0
    for nid in notice_ids:
        notice = Notice.query.get(nid)
        if notice:
            db.session.delete(notice)
            count += 1

    db.session.commit()
    flash(f'{count} notices deleted.', 'success')
    return redirect(url_for('super_admin.manage_notices'))
