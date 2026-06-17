import re
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app, session
from flask_login import login_required, current_user
from app import db
from app.models import (
    User, Video, Comment, Like, Share, Gift, Message,
    Block, WithdrawalRequest, SiteConfig, Notice, GAMES, ROSE_PACKAGES
)
from sqlalchemy import or_, func

bp = Blueprint('main', __name__)


def extract_youtube_id(url):
    patterns = [
        r'(?:v=|\/)([0-9A-Za-z_-]{11})(?:[?&]|$)',
        r'youtu\.be\/([0-9A-Za-z_-]{11})',
        r'embed\/([0-9A-Za-z_-]{11})'
    ]
    for pat in patterns:
        match = re.search(pat, url)
        if match:
            return match.group(1)
    return None


def extract_tiktok_id(url):
    match = re.search(r'(?:/video/|/v/)(\d+)', url)
    if match:
        return match.group(1)
    return None


def extract_instagram_shortcode(url):
    match = re.search(r'/(?:p|reel)/([A-Za-z0-9_-]+)', url)
    if match:
        return match.group(1)
    return None


def determine_platform(url):
    url_lower = url.lower()
    if 'youtube.com' in url_lower or 'youtu.be' in url_lower:
        return 'youtube'
    elif 'facebook.com' in url_lower or 'fb.watch' in url_lower:
        return 'facebook'
    elif 'tiktok.com' in url_lower:
        return 'tiktok'
    elif 'instagram.com' in url_lower:
        return 'instagram'
    else:
        return None


def get_blocked_user_ids():
    if not current_user.is_authenticated:
        return []
    blocked_ids = []
    blocks_sent = Block.query.filter_by(blocker_id=current_user.id).all()
    for b in blocks_sent:
        blocked_ids.append(b.blocked_id)
    blocks_received = Block.query.filter_by(blocked_id=current_user.id).all()
    for b in blocks_received:
        blocked_ids.append(b.blocker_id)
    return list(set(blocked_ids))


def get_videos_query(category='all'):
    blocked_ids = get_blocked_user_ids()

    if current_user.is_authenticated:
        query = Video.query.filter(
            Video.game == current_user.game,
            ~Video.user_id.in_(blocked_ids) if blocked_ids else True
        )
    else:
        query = Video.query

    if category == 'live':
        query = query.filter_by(is_live=True)
    elif category == 'popular':
        query = query.outerjoin(Like).group_by(Video.id).order_by(func.count(Like.id).desc())
    elif category == 'recent':
        query = query.order_by(Video.created_at.desc())
    elif category == 'most_watched':
        query = query.order_by(Video.views.desc())
    else:
        query = query.order_by(Video.created_at.desc())

    return query


@bp.route('/')
def index():
    category = request.args.get('category', 'all')
    videos = get_videos_query(category).all()
    return render_template('index.html', videos=videos, category=category, games=GAMES)


@bp.route('/video/<int:video_id>')
def video(video_id):
    video = Video.query.get_or_404(video_id)

    if current_user.is_authenticated:
        if current_user.has_blocked(video.user_id) or video.author.is_blocked_by_user(current_user.id):
            flash('You cannot view this video.', 'warning')
            return redirect(url_for('main.index'))

    video.views += 1
    db.session.commit()

    comments = Comment.query.filter_by(video_id=video.id).order_by(Comment.created_at.desc()).limit(6).all()

    user_liked = False
    if current_user.is_authenticated:
        user_liked = Like.query.filter_by(user_id=current_user.id, video_id=video.id).first() is not None

    total_gifts = 0
    if current_user.is_authenticated and current_user.is_super_admin():
        total_gifts = video.total_gifts()

    # Determine if current user can delete this video
    can_delete = False
    if current_user.is_authenticated:
        can_delete = (current_user.id == video.user_id or
                      current_user.is_super_admin() or
                      current_user.is_admin())

    return render_template(
        'video.html',
        video=video,
        comments=comments,
        user_liked=user_liked,
        total_gifts=total_gifts,
        can_delete=can_delete,
        games=GAMES
    )


@bp.route('/post-video', methods=['GET', 'POST'])
@login_required
def post_video():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        video_url = request.form.get('video_url', '').strip()

        if not title or not video_url:
            flash('Title and video URL are required.', 'danger')
            return redirect(request.url)

        platform = determine_platform(video_url)
        if not platform:
            flash('Unsupported video platform. Please use YouTube, Facebook, TikTok, or Instagram.', 'danger')
            return redirect(request.url)

        video_id = None
        if platform == 'youtube':
            video_id = extract_youtube_id(video_url)
            if not video_id:
                flash('Invalid YouTube URL.', 'danger')
                return redirect(request.url)
        elif platform == 'tiktok':
            video_id = extract_tiktok_id(video_url)
            if not video_id:
                flash('Invalid TikTok URL.', 'danger')
                return redirect(request.url)
        elif platform == 'instagram':
            video_id = extract_instagram_shortcode(video_url)
            if not video_id:
                flash('Invalid Instagram URL.', 'danger')
                return redirect(request.url)
        elif platform == 'facebook':
            video_id = video_url

        video = Video(
            title=title,
            description=description,
            video_url=video_url,
            platform=platform,
            video_id=video_id,
            is_live=False,
            user_id=current_user.id,
            game=current_user.game or 'General',
            views=0
        )
        db.session.add(video)
        db.session.commit()
        flash('Video posted!', 'success')
        return redirect(url_for('main.video', video_id=video.id))

    return render_template('post_video.html', games=GAMES)


@bp.route('/search')
def search():
    query = request.args.get('q', '').strip()
    if not query:
        return render_template('search.html', results=None, query='', games=GAMES)

    blocked_ids = get_blocked_user_ids()

    # Search users first
    user_results = User.query.filter(
        User.username.ilike(f'%{query}%'),
        User.id.notin_(blocked_ids) if blocked_ids else True
    ).all()

    # Search videos
    video_results = Video.query.filter(
        or_(
            Video.title.ilike(f'%{query}%'),
            Video.description.ilike(f'%{query}%')
        )
    )

    if current_user.is_authenticated:
        video_results = video_results.filter(
            Video.game == current_user.game,
            ~Video.user_id.in_(blocked_ids) if blocked_ids else True
        )

    video_results = video_results.order_by(Video.created_at.desc()).all()

    return render_template(
        'search.html',
        video_results=video_results,
        user_results=user_results,
        query=query,
        games=GAMES
    )


@bp.route('/topup')
@login_required
def topup():
    contact_info = SiteConfig.get('contact_info', 'Contact admin@gaminghub.ng for assistance.')
    rose_prices = {}

    for package in ROSE_PACKAGES:
        price = SiteConfig.get(f'rose_price_{package}', str(package * 100))
        rose_prices[package] = int(price)

    return render_template(
        'topup.html',
        rose_packages=ROSE_PACKAGES,
        rose_prices=rose_prices,
        contact_info=contact_info,
        games=GAMES
    )


@bp.route('/purchase/<int:package>', methods=['GET', 'POST'])
@login_required
def purchase(package):
    if package not in ROSE_PACKAGES:
        flash('Invalid package.', 'danger')
        return redirect(url_for('main.topup'))

    contact_info = SiteConfig.get('contact_info', 'Contact admin@gaminghub.ng for assistance.')
    price = int(SiteConfig.get(f'rose_price_{package}', str(package * 100)))

    return render_template(
        'purchase.html',
        package=package,
        price=price,
        contact_info=contact_info,
        games=GAMES
    )


@bp.route('/withdraw', methods=['GET', 'POST'])
@login_required
def withdraw():
    min_limit = int(SiteConfig.get('min_withdrawal', '100'))

    if request.method == 'POST':
        amount = request.form.get('amount', type=int)
        bank_name = request.form.get('bank_name', '').strip()
        account_number = request.form.get('account_number', '').strip()
        account_name = request.form.get('account_name', '').strip()

        if not amount or amount <= 0:
            flash('Please enter a valid amount.', 'danger')
            return redirect(url_for('main.withdraw'))

        if amount < min_limit:
            flash(f'Minimum withdrawal amount is {min_limit} roses.', 'danger')
            return redirect(url_for('main.withdraw'))

        if amount > current_user.roses:
            flash('Insufficient rose balance.', 'danger')
            return redirect(url_for('main.withdraw'))

        if not bank_name or not account_number or not account_name:
            flash('All bank details are required.', 'danger')
            return redirect(url_for('main.withdraw'))

        req = WithdrawalRequest(
            user_id=current_user.id,
            amount=amount,
            bank_name=bank_name,
            account_number=account_number,
            account_name=account_name
        )
        db.session.add(req)
        db.session.commit()

        flash('Withdrawal request submitted for approval.', 'success')
        return redirect(url_for('main.index'))

    history = WithdrawalRequest.query.filter_by(user_id=current_user.id).order_by(
        WithdrawalRequest.created_at.desc()
    ).all()

    return render_template(
        'withdraw.html',
        min_limit=min_limit,
        balance=current_user.roses,
        history=history,
        games=GAMES
    )


@bp.route('/inbox')
@login_required
def inbox():
    messages = Message.query.filter_by(receiver_id=current_user.id).order_by(
        Message.created_at.desc()
    ).all()

    for msg in messages:
        if not msg.is_read:
            msg.is_read = True
    db.session.commit()

    return render_template('inbox.html', messages=messages, games=GAMES)


@bp.route('/inbox/delete/<int:message_id>', methods=['POST'])
@login_required
def delete_message(message_id):
    message = Message.query.get_or_404(message_id)
    if message.receiver_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.inbox'))

    db.session.delete(message)
    db.session.commit()
    flash('Message deleted.', 'success')
    return redirect(url_for('main.inbox'))


@bp.route('/inbox/delete-batch', methods=['POST'])
@login_required
def delete_messages_batch():
    message_ids = request.form.getlist('message_ids', type=int)
    if not message_ids:
        flash('No messages selected.', 'warning')
        return redirect(url_for('main.inbox'))

    count = 0
    for msg_id in message_ids:
        msg = Message.query.get(msg_id)
        if msg and msg.receiver_id == current_user.id:
            db.session.delete(msg)
            count += 1

    db.session.commit()
    flash(f'{count} messages deleted.', 'success')
    return redirect(url_for('main.inbox'))


@bp.route('/dashboard')
@login_required
def dashboard():
    my_videos = Video.query.filter_by(user_id=current_user.id).order_by(Video.created_at.desc()).all()
    total_likes = db.session.query(func.count(Like.id)).join(Video).filter(
        Video.user_id == current_user.id
    ).scalar() or 0
    total_comments = db.session.query(func.count(Comment.id)).join(Video).filter(
        Video.user_id == current_user.id
    ).scalar() or 0
    total_views = db.session.query(func.sum(Video.views)).filter(
        Video.user_id == current_user.id
    ).scalar() or 0

    return render_template(
        'dashboard.html',
        my_videos=my_videos,
        total_likes=total_likes,
        total_comments=total_comments,
        total_views=total_views,
        games=GAMES
    )


# Notices
@bp.route('/notices')
def notices():
    all_notices = Notice.query.order_by(Notice.created_at.desc()).all()
    # Mark notices as viewed for current user (using session)
    if current_user.is_authenticated:
        session_key = f'notices_viewed_{current_user.id}'
        session[session_key] = True
    return render_template('notices.html', notices=all_notices, games=GAMES)


@bp.route('/notice/<int:notice_id>')
def notice_detail(notice_id):
    notice = Notice.query.get_or_404(notice_id)
    return render_template('notice_detail.html', notice=notice, games=GAMES)


# Video deletion - poster, admin, or super admin can delete
@bp.route('/video/<int:video_id>/delete', methods=['POST'])
@login_required
def delete_video(video_id):
    video = Video.query.get_or_404(video_id)

    # Only the author, admin, or super admin can delete
    if not (current_user.id == video.user_id or current_user.is_admin() or current_user.is_super_admin()):
        return jsonify({'success': False, 'error': 'You do not have permission to delete this video.'}), 403

    db.session.delete(video)
    db.session.commit()

    return jsonify({'success': True})


# Error handlers
@bp.app_errorhandler(404)
def not_found_error(error):
    return render_template('404.html', games=GAMES), 404


@bp.app_errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html', games=GAMES), 500
