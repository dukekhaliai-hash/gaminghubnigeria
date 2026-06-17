from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db
# Game choices
GAMES = [
    ('Mobile Legends', 'Mobile Legends'),
    ('Free Fire', 'Free Fire'),
    ('CoDM', 'Call of Duty Mobile'),
    ('PUBG', 'PUBG Mobile'),
    ('Blood Strike', 'Blood Strike'),
    ('eFootball', 'eFootball'),
    ('Farlight 84', 'Farlight 84')
]

# Role choices
ROLES = [
    ('user', 'User'),
    ('admin', 'Admin'),
    ('super_admin', 'Super Admin')
]

# Rose top-up options
ROSE_PACKAGES = [10, 20, 50, 100]

# Game theme colors
GAME_THEMES = {
    'Mobile Legends': {'primary': '#1a237e', 'secondary': '#00f0ff', 'accent': '#3949ab'},
    'Free Fire': {'primary': '#bf360c', 'secondary': '#ff6f00', 'accent': '#ff8f00'},
    'CoDM': {'primary': '#37474f', 'secondary': '#00b0ff', 'accent': '#546e7a'},
    'PUBG': {'primary': '#1b5e20', 'secondary': '#4caf50', 'accent': '#2e7d32'},
    'Blood Strike': {'primary': '#b71c1c', 'secondary': '#ff1744', 'accent': '#d32f2f'},
    'eFootball': {'primary': '#004d40', 'secondary': '#00bfa5', 'accent': '#00695c'},
    'Farlight 84': {'primary': '#e65100', 'secondary': '#ff9100', 'accent': '#ef6c00'}
}


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default='user', nullable=False)
    game = db.Column(db.String(50), nullable=False)
    bio = db.Column(db.Text, default='')
    profile_photo = db.Column(db.String(200), default='default-avatar.png')
    cover_photo = db.Column(db.String(200), default='default-cover.jpg')
    roses = db.Column(db.Integer, default=0)
    is_blocked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    videos = db.relationship('Video', backref='author', lazy='dynamic', cascade='all, delete-orphan')
    comments = db.relationship('Comment', backref='author', lazy='dynamic', cascade='all, delete-orphan')
    likes = db.relationship('Like', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    gifts_sent = db.relationship('Gift', foreign_keys='Gift.sender_id', backref='sender', lazy='dynamic', cascade='all, delete-orphan')
    gifts_received = db.relationship('Gift', foreign_keys='Gift.receiver_id', backref='receiver', lazy='dynamic', cascade='all, delete-orphan')
    messages_sent = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy='dynamic', cascade='all, delete-orphan')
    messages_received = db.relationship('Message', foreign_keys='Message.receiver_id', backref='receiver', lazy='dynamic', cascade='all, delete-orphan')

    withdrawal_requests = db.relationship(
        'WithdrawalRequest',
        foreign_keys='WithdrawalRequest.user_id',
        backref='user',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    # Blocking relationships
    blocked_users = db.relationship(
        'Block',
        foreign_keys='Block.blocker_id',
        backref='blocker',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )
    blocked_by = db.relationship(
        'Block',
        foreign_keys='Block.blocked_id',
        backref='blocked',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    notices = db.relationship('Notice', backref='created_by', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role in ['admin', 'super_admin']

    def is_super_admin(self):
        return self.role == 'super_admin'

    def can_block(self, target_user):
        if self.id == target_user.id:
            return False
        if target_user.is_super_admin():
            return False
        if self.is_super_admin():
            return True
        if self.is_admin() and not target_user.is_admin():
            return True
        if not self.is_admin() and not target_user.is_admin():
            return True
        return False

    def has_blocked(self, user_id):
        return Block.query.filter_by(blocker_id=self.id, blocked_id=user_id).first() is not None

    def is_blocked_by_user(self, user_id):
        return Block.query.filter_by(blocker_id=user_id, blocked_id=self.id).first() is not None

    def can_view_user(self, target_user):
        if self.id == target_user.id:
            return True
        if self.has_blocked(target_user.id) or self.is_blocked_by_user(target_user.id):
            return False
        if self.is_admin():
            return True
        return True

    def total_roses_received(self):
        video_gifts = db.session.query(db.func.sum(Gift.amount)).filter(
            Gift.receiver_id == self.id
        ).scalar() or 0
        return int(video_gifts)

    def get_theme(self):
        return GAME_THEMES.get(self.game, GAME_THEMES['Mobile Legends'])

    def __repr__(self):
        return f'<User {self.username}>'


class Video(db.Model):
    __tablename__ = 'videos'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    video_url = db.Column(db.String(500), nullable=False)
    platform = db.Column(db.String(20), default='youtube')
    video_id = db.Column(db.String(50))
    is_live = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    game = db.Column(db.String(50), nullable=False)
    views = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    comments = db.relationship('Comment', backref='video', lazy='dynamic', cascade='all, delete-orphan')
    likes = db.relationship('Like', backref='video', lazy='dynamic', cascade='all, delete-orphan')
    gifts = db.relationship('Gift', backref='video', lazy='dynamic', cascade='all, delete-orphan')

    def like_count(self):
        return self.likes.count()

    def comment_count(self):
        return self.comments.count()

    def share_count(self):
        return Share.query.filter_by(video_id=self.id).count()

    def total_gifts(self):
        total = db.session.query(db.func.sum(Gift.amount)).filter(Gift.video_id == self.id).scalar()
        return int(total) if total else 0

    def extract_video_id(self):
        url = self.video_url
        if self.platform == 'youtube':
            if 'youtu.be/' in url:
                return url.split('youtu.be/')[1].split('?')[0]
            elif 'youtube.com/watch?v=' in url:
                return url.split('v=')[1].split('&')[0]
            elif 'youtube.com/embed/' in url:
                return url.split('embed/')[1].split('?')[0]
        elif self.platform == 'instagram':
            if '/p/' in url:
                return url.split('/p/')[1].split('/')[0].split('?')[0]
            elif '/reel/' in url:
                return url.split('/reel/')[1].split('/')[0].split('?')[0]
            elif '/reels/' in url:
                return url.split('/reels/')[1].split('/')[0].split('?')[0]
        elif self.platform == 'tiktok':
            if '/video/' in url:
                return url.split('/video/')[1].split('?')[0]
            elif '/t/' in url:
                return url.split('/t/')[1].split('?')[0]
        elif self.platform == 'facebook':
            return url
        return None

    def get_embed_url(self):
        vid = self.video_id or self.extract_video_id()
        if not vid:
            return None
        if self.platform == 'youtube':
            return f'https://www.youtube.com/embed/{vid}?rel=0'
        elif self.platform == 'instagram':
            return f'https://www.instagram.com/p/{vid}/embed'
        elif self.platform == 'tiktok':
            return f'https://www.tiktok.com/embed/{vid}'
        elif self.platform == 'facebook':
            from urllib.parse import quote
            return f'https://www.facebook.com/plugins/video.php?href={quote(vid)}&show_text=0'
        return None

    def get_thumbnail(self):
        if self.platform == 'youtube':
            yid = self.video_id or self.extract_video_id()
            if yid:
                return f'https://img.youtube.com/vi/{yid}/mqdefault.jpg'
        elif self.platform == 'instagram':
            return '/static/images/instagram-icon.png'
        elif self.platform == 'tiktok':
            return '/static/images/tiktok-icon.png'
        elif self.platform == 'facebook':
            return '/static/images/facebook-icon.png'
        return '/static/images/default-thumb.jpg'

    def __repr__(self):
        return f'<Video {self.title}>'


class Comment(db.Model):
    __tablename__ = 'comments'

    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey('videos.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Comment {self.id}>'


class Like(db.Model):
    __tablename__ = 'likes'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey('videos.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Like {self.id}>'


class Share(db.Model):
    __tablename__ = 'shares'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey('videos.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User')
    video = db.relationship('Video')

    def __repr__(self):
        return f'<Share {self.id}>'


class Gift(db.Model):
    __tablename__ = 'gifts'

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey('videos.id'), nullable=True)
    amount = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Gift {self.amount}>'


class Message(db.Model):
    __tablename__ = 'messages'

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Message {self.subject}>'


class Block(db.Model):
    __tablename__ = 'blocks'

    id = db.Column(db.Integer, primary_key=True)
    blocker_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    blocked_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Block {self.blocker_id} -> {self.blocked_id}>'


class WithdrawalRequest(db.Model):
    __tablename__ = 'withdrawal_requests'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='pending')
    bank_name = db.Column(db.String(100), nullable=False)
    account_number = db.Column(db.String(50), nullable=False)
    account_name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime, nullable=True)
    processed_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    processed_by = db.relationship('User', foreign_keys=[processed_by_id])

    def __repr__(self):
        return f'<WithdrawalRequest {self.id}>'


class SiteConfig(db.Model):
    __tablename__ = 'site_config'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)

    @staticmethod
    def get(key, default=None):
        config = SiteConfig.query.filter_by(key=key).first()
        return config.value if config else default

    @staticmethod
    def set(key, value):
        config = SiteConfig.query.filter_by(key=key).first()
        if config:
            config.value = value
        else:
            config = SiteConfig(key=key, value=value)
            db.session.add(config)
        db.session.commit()


class Notice(db.Model):
    __tablename__ = 'notices'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    media_type = db.Column(db.String(20))  # image, video
    media_url = db.Column(db.String(500))
    audio_url = db.Column(db.String(500))
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Notice {self.title}>'
