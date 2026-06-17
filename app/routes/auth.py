import os
import secrets
from PIL import Image
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
from app.models import User, Block, GAMES, Video
from app.forms import LoginForm, RegistrationForm, ProfileEditForm

bp = Blueprint('auth', __name__)


def save_profile_photo(form_photo):
    """Save and resize profile photo."""
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_photo.filename)
    picture_fn = random_hex + f_ext
    picture_path = os.path.join(current_app.config['UPLOAD_FOLDER'], picture_fn)

    # Resize image
    output_size = (300, 300)
    img = Image.open(form_photo)
    img.thumbnail(output_size)
    img.save(picture_path)

    return picture_fn


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = RegistrationForm()
    # Populate game choices
    form.game.choices = [(g[0], g[1]) for g in GAMES]

    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            game=form.game.data,
            bio=form.bio.data or ''
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('register.html', form=form, games=GAMES)


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()

        if user is None:
            user = User.query.filter_by(username=form.email.data).first()

        if user is None or not user.check_password(form.password.data):
            flash('Invalid email/username or password.', 'danger')
            return redirect(url_for('auth.login'))

        if user.is_blocked:
            flash('Your account has been blocked. Contact admin for assistance.', 'danger')
            return redirect(url_for('auth.login'))

        login_user(user, remember=form.remember_me.data)
        next_page = request.args.get('next')
        flash(f'Welcome back, {user.username}!', 'success')
        return redirect(next_page if next_page else url_for('main.index'))

    return render_template('login.html', form=form)


@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.index'))


@bp.route('/profile/<username>')
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()

    # Check if blocked
    if current_user.is_authenticated:
        if current_user.has_blocked(user.id) or current_user.is_blocked_by_user(user.id):
            flash('You cannot view this profile.', 'warning')
            return redirect(url_for('main.index'))

    videos = Video.query.filter_by(user_id=user.id).order_by(Video.created_at.desc()).all()

    # For super admin: calculate total roses this user received
    total_roses = 0
    if current_user.is_authenticated and current_user.is_super_admin():
        total_roses = user.total_roses_received()

    can_edit = current_user.is_authenticated and (
        current_user.id == user.id or current_user.is_super_admin()
    )

    can_block = current_user.is_authenticated and current_user.can_block(user)
    is_blocked = current_user.is_authenticated and current_user.has_blocked(user.id)

    return render_template(
        'profile.html',
        user=user,
        videos=videos,
        total_roses=total_roses,
        can_edit=can_edit,
        can_block=can_block,
        is_blocked=is_blocked,
        games=GAMES
    )


@bp.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    form = ProfileEditForm(obj=current_user)

    if form.validate_on_submit():
        if form.username.data != current_user.username:
            existing = User.query.filter_by(username=form.username.data).first()
            if existing and existing.id != current_user.id:
                flash('Username already taken.', 'danger')
                return redirect(url_for('auth.edit_profile'))
            current_user.username = form.username.data

        current_user.bio = form.bio.data or ''

        if form.password.data:
            current_user.set_password(form.password.data)

        if form.profile_photo.data:
            picture_file = save_profile_photo(form.profile_photo.data)
            current_user.profile_photo = picture_file

        if form.cover_photo.data:
            cover_file = save_profile_photo(form.cover_photo.data)
            current_user.cover_photo = cover_file

        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('auth.profile', username=current_user.username))

    return render_template('edit_profile.html', form=form, user=current_user, games=GAMES)


@bp.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def admin_edit_user(user_id):
    if not current_user.is_super_admin():
        flash('Access denied.', 'danger')
        return redirect(url_for('main.index'))

    user = User.query.get_or_404(user_id)

    if request.method == 'POST':
        user.username = request.form.get('username', user.username)
        user.bio = request.form.get('bio', user.bio)
        user.email = request.form.get('email', user.email)

        if request.form.get('password'):
            user.set_password(request.form.get('password'))

        if request.files.get('profile_photo'):
            picture_file = save_profile_photo(request.files['profile_photo'])
            user.profile_photo = picture_file

        if request.files.get('cover_photo'):
            cover_file = save_profile_photo(request.files['cover_photo'])
            user.cover_photo = cover_file

        db.session.commit()
        flash(f'User {user.username} updated successfully!', 'success')
        return redirect(url_for('auth.profile', username=user.username))

    return render_template('admin_edit_user.html', user=user, games=GAMES)


@bp.route('/block/<int:user_id>', methods=['POST'])
@login_required
def block_user(user_id):
    target_user = User.query.get_or_404(user_id)

    if not current_user.can_block(target_user):
        flash('You cannot block this user.', 'danger')
        return redirect(url_for('main.index'))

    # Check if already blocked
    existing = Block.query.filter_by(blocker_id=current_user.id, blocked_id=user_id).first()
    if existing:
        flash('User is already blocked.', 'warning')
        return redirect(url_for('auth.profile', username=target_user.username))

    block = Block(blocker_id=current_user.id, blocked_id=user_id)
    db.session.add(block)
    db.session.commit()

    flash(f'You have blocked {target_user.username}.', 'success')
    return redirect(url_for('auth.profile', username=target_user.username))


@bp.route('/unblock/<int:user_id>', methods=['POST'])
@login_required
def unblock_user(user_id):
    target_user = User.query.get_or_404(user_id)
    block = Block.query.filter_by(blocker_id=current_user.id, blocked_id=user_id).first()

    if block:
        db.session.delete(block)
        db.session.commit()
        flash(f'You have unblocked {target_user.username}.', 'success')

    return redirect(url_for('auth.profile', username=target_user.username))
