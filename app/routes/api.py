from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Like, Comment, Gift, Share, Video, User

bp = Blueprint('api', __name__)


@bp.route('/like/<int:video_id>', methods=['POST'])
@login_required
def toggle_like(video_id):
    video = Video.query.get_or_404(video_id)
    existing = Like.query.filter_by(user_id=current_user.id, video_id=video_id).first()

    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({
            'success': True,
            'liked': False,
            'like_count': video.like_count()
        })
    else:
        like = Like(user_id=current_user.id, video_id=video_id)
        db.session.add(like)
        db.session.commit()
        return jsonify({
            'success': True,
            'liked': True,
            'like_count': video.like_count()
        })


@bp.route('/comment/<int:video_id>', methods=['POST'])
@login_required
def add_comment(video_id):
    video = Video.query.get_or_404(video_id)
    data = request.get_json() or {}
    content = data.get('content', '').strip()

    if not content:
        return jsonify({'success': False, 'error': 'Comment cannot be empty.'}), 400

    if len(content) > 1000:
        return jsonify({'success': False, 'error': 'Comment too long (max 1000 chars).'}), 400

    comment = Comment(
        content=content,
        user_id=current_user.id,
        video_id=video_id
    )
    db.session.add(comment)
    db.session.commit()

    return jsonify({
        'success': True,
        'comment': {
            'id': comment.id,
            'content': comment.content,
            'author': comment.author.username,
            'author_photo': comment.author.profile_photo,
            'created_at': comment.created_at.strftime('%b %d, %Y %H:%M'),
            'comment_count': video.comment_count()
        }
    })


@bp.route('/comments/<int:video_id>')
@login_required
def get_comments(video_id):
    video = Video.query.get_or_404(video_id)
    comments = Comment.query.filter_by(video_id=video.id).order_by(
        Comment.created_at.desc()
    ).limit(50).all()

    return jsonify({
        'success': True,
        'comments': [
            {
                'id': c.id,
                'content': c.content,
                'author': c.author.username,
                'author_photo': c.author.profile_photo,
                'created_at': c.created_at.strftime('%b %d, %Y %H:%M')
            }
            for c in comments
        ],
        'comment_count': video.comment_count()
    })


@bp.route('/gift', methods=['POST'])
@login_required
def send_gift():
    data = request.get_json() or {}
    receiver_id = data.get('receiver_id')
    video_id = data.get('video_id')
    amount = data.get('amount')

    try:
        receiver_id = int(receiver_id) if receiver_id else None
        video_id = int(video_id) if video_id else None
        amount = int(amount) if amount else None
    except (ValueError, TypeError):
        return jsonify({'success': False, 'error': 'Invalid input values.'}), 400

    if not receiver_id or not amount:
        return jsonify({'success': False, 'error': 'Missing required fields.'}), 400

    if amount <= 0:
        return jsonify({'success': False, 'error': 'Amount must be positive.'}), 400

    receiver = User.query.get_or_404(receiver_id)

    if current_user.roses < amount:
        return jsonify({'success': False, 'error': 'Insufficient roses.'}), 400

    if current_user.has_blocked(receiver_id) or current_user.is_blocked_by_user(receiver_id):
        return jsonify({'success': False, 'error': 'Cannot gift to this user.'}), 403

    current_user.roses -= amount
    receiver.roses += amount

    gift = Gift(
        sender_id=current_user.id,
        receiver_id=receiver_id,
        video_id=video_id,
        amount=amount
    )
    db.session.add(gift)
    db.session.commit()

    return jsonify({
        'success': True,
        'message': f'Gifted {amount} roses to {receiver.username}!',
        'remaining_roses': current_user.roses
    })


@bp.route('/share/<int:video_id>', methods=['POST'])
@login_required
def share_video(video_id):
    video = Video.query.get_or_404(video_id)

    share = Share(user_id=current_user.id, video_id=video.id)
    db.session.add(share)
    db.session.commit()

    return jsonify({
        'success': True,
        'share_count': video.share_count()
    })
