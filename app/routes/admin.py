from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import (
    User, Video, Comment, Message, Block, Notice,
    WithdrawalRequest, SiteConfig, GAMES
)

bp = Blueprint('admin', __name__)


def admin_required():
    if not current_user.is_authenticated or not current_user.is_admin():
        flash('Admin access required.', 'danger')
        return redirect(url_for('main.index'))
    return None


@bp.route('/dashboard')
@login_required
def dashboard():
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    total_users = User.query.count()
    total_videos = Video.query.count()
    total_comments = Comment.query.count()
    blocked_users = User.query.filter_by(is_blocked=True).count()

    game_filter = request.args.get('game', '')
    users_query = User.query
    if game_filter:
        users_query = users_query.filter_by(game=game_filter)
    users = users_query.order_by(User.created_at.desc()).all()

    videos = Video.query.order_by(Video.created_at.desc()).limit(50).all()

    return render_template(
        'admin_dashboard.html',
        total_users=total_users,
        total_videos=total_videos,
        total_comments=total_comments,
        blocked_users=blocked_users,
        users=users,
        videos=videos,
        game_filter=game_filter,
        games=GAMES
    )


@bp.route('/users')
@login_required
def users():
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    game_filter = request.args.get('game', '')
    users_query = User.query
    if game_filter:
        users_query = users_query.filter_by(game=game_filter)

    users = users_query.order_by(User.created_at.desc()).all()
    return render_template('admin_users.html', users=users, game_filter=game_filter, games=GAMES)


@bp.route('/user/<int:user_id>/block', methods=['POST'])
@login_required
def block_user(user_id):
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    user = User.query.get_or_404(user_id)

    if current_user.is_admin() and not current_user.is_super_admin() and user.is_admin():
        flash('You cannot block admin users.', 'danger')
        return redirect(url_for('admin.users'))

    user.is_blocked = True
    db.session.commit()
    flash(f'User {user.username} has been blocked.', 'success')
    return redirect(url_for('admin.users'))


@bp.route('/user/<int:user_id>/unblock', methods=['POST'])
@login_required
def unblock_user(user_id):
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    user = User.query.get_or_404(user_id)
    user.is_blocked = False
    db.session.commit()
    flash(f'User {user.username} has been unblocked.', 'success')
    return redirect(url_for('admin.users'))


@bp.route('/video/<int:video_id>/delete', methods=['POST'])
@login_required
def delete_video(video_id):
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    video = Video.query.get_or_404(video_id)
    db.session.delete(video)
    db.session.commit()
    flash('Video deleted successfully.', 'success')
    return redirect(request.referrer or url_for('admin.dashboard'))


@bp.route('/messages', methods=['GET', 'POST'])
@login_required
def messages():
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    if request.method == 'POST':
        subject = request.form.get('subject', '').strip()
        content = request.form.get('content', '').strip()
        recipient_type = request.form.get('recipient_type', 'individual')

        if not subject or not content:
            flash('Subject and content are required.', 'danger')
            return redirect(url_for('admin.messages'))

        if recipient_type == 'individual':
            user_id = request.form.get('user_id', type=int)
            if not user_id:
                flash('Please select a user.', 'danger')
                return redirect(url_for('admin.messages'))

            user = User.query.get(user_id)
            if user:
                msg = Message(
                    sender_id=current_user.id,
                    receiver_id=user.id,
                    subject=subject,
                    content=content
                )
                db.session.add(msg)
                db.session.commit()
                flash(f'Message sent to {user.username}.', 'success')

        elif recipient_type == 'batch':
            user_ids = request.form.getlist('user_ids', type=int)
            if not user_ids:
                flash('Please select at least one user.', 'danger')
                return redirect(url_for('admin.messages'))

            count = 0
            for uid in user_ids:
                user = User.query.get(uid)
                if user:
                    msg = Message(
                        sender_id=current_user.id,
                        receiver_id=user.id,
                        subject=subject,
                        content=content
                    )
                    db.session.add(msg)
                    count += 1
            db.session.commit()
            flash(f'Message sent to {count} users.', 'success')

        elif recipient_type == 'all':
            game_filter = request.form.get('game_filter', '')
            users_query = User.query
            if game_filter:
                users_query = users_query.filter_by(game=game_filter)

            all_users = users_query.all()
            count = 0
            for user in all_users:
                msg = Message(
                    sender_id=current_user.id,
                    receiver_id=user.id,
                    subject=subject,
                    content=content
                )
                db.session.add(msg)
                count += 1
            db.session.commit()
            flash(f'Message sent to {count} users.', 'success')

        return redirect(url_for('admin.messages'))

    users = User.query.order_by(User.username).all()
    return render_template('admin_messages.html', users=users, games=GAMES)


# Notice creation for admin
@bp.route('/create-notice', methods=['GET', 'POST'])
@login_required
def create_notice():
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        media_type = request.form.get('media_type', '')
        media_url = request.form.get('media_url', '').strip()
        audio_url = request.form.get('audio_url', '').strip()

        if not title:
            flash('Title is required.', 'danger')
            return redirect(url_for('admin.create_notice'))

        notice = Notice(
            title=title,
            content=content,
            media_type=media_type if media_type else None,
            media_url=media_url if media_url else None,
            audio_url=audio_url if audio_url else None,
            created_by_id=current_user.id
        )
        db.session.add(notice)
        db.session.commit()

        flash('Notice created successfully!', 'success')
        return redirect(url_for('main.notices'))

    return render_template('create_notice.html', games=GAMES)


@bp.route('/notice/<int:notice_id>/delete', methods=['POST'])
@login_required
def delete_notice(notice_id):
    redirect_resp = admin_required()
    if redirect_resp:
        return redirect_resp

    notice = Notice.query.get_or_404(notice_id)

    # Admins can only delete their own notices, super admins can delete all
    if not current_user.is_super_admin() and notice.created_by_id != current_user.id:
        flash('You can only delete notices you created.', 'danger')
        return redirect(url_for('main.notices'))

    db.session.delete(notice)
    db.session.commit()
    flash('Notice deleted.', 'success')
    return redirect(url_for('main.notices'))
