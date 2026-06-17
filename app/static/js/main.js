/**
 * Gaming Hub Nigeria - Main JavaScript
 * Handles mobile menu, AJAX interactions, and UI behavior
 */

document.addEventListener('DOMContentLoaded', function () {
    initMobileMenu();
    initFlashMessages();
    initCommentAutoExpand();
});

/**
 * Mobile Menu Toggle
 */
function initMobileMenu() {
    const hamburgerBtn = document.getElementById('hamburgerBtn');
    const mobileMenu = document.getElementById('mobileMenu');
    const mobileMenuOverlay = document.getElementById('mobileMenuOverlay');

    if (!hamburgerBtn || !mobileMenu) return;

    hamburgerBtn.addEventListener('click', function () {
        const isExpanded = this.getAttribute('aria-expanded') === 'true';
        this.setAttribute('aria-expanded', !isExpanded);
        mobileMenu.classList.toggle('active');
        if (mobileMenuOverlay) {
            mobileMenuOverlay.classList.toggle('active');
        }
        document.body.style.overflow = isExpanded ? '' : 'hidden';
    });

    // Close menu on overlay click
    if (mobileMenuOverlay) {
        mobileMenuOverlay.addEventListener('click', closeMobileMenu);
    }

    // Close menu on escape key
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && mobileMenu.classList.contains('active')) {
            closeMobileMenu();
        }
    });

    // Close menu when clicking a link
    const mobileLinks = mobileMenu.querySelectorAll('.mobile-link');
    mobileLinks.forEach(function (link) {
        link.addEventListener('click', closeMobileMenu);
    });
}

function closeMobileMenu() {
    const hamburgerBtn = document.getElementById('hamburgerBtn');
    const mobileMenu = document.getElementById('mobileMenu');
    const mobileMenuOverlay = document.getElementById('mobileMenuOverlay');

    if (hamburgerBtn) hamburgerBtn.setAttribute('aria-expanded', 'false');
    if (mobileMenu) mobileMenu.classList.remove('active');
    if (mobileMenuOverlay) mobileMenuOverlay.classList.remove('active');
    document.body.style.overflow = '';
}

/**
 * Flash Messages Auto-dismiss
 */
function initFlashMessages() {
    const flashes = document.querySelectorAll('.flash');
    flashes.forEach(function (flash) {
        // Auto-dismiss after 5 seconds
        setTimeout(function () {
            flash.style.opacity = '0';
            flash.style.transform = 'translateX(100%)';
            setTimeout(function () {
                flash.remove();
            }, 300);
        }, 5000);
    });
}

/**
 * Auto-expand comments if there's a comment input
 */
function initCommentAutoExpand() {
    const commentInput = document.getElementById('commentInput');
    if (commentInput) {
        const commentsSection = document.getElementById('commentsSection');
        if (commentsSection) {
            commentsSection.classList.add('expanded');
        }
    }
}

/**
 * Utility: Get CSRF token from meta tag
 */
function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
}

/**
 * Toggle Like on a video
 */
function toggleLike(videoId) {
    fetch('/api/like/' + videoId, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        }
    })
        .then(function (response) { return response.json(); })
        .then(function (data) {
            if (data.success) {
                const likeBtn = document.getElementById('likeBtn');
                const likeCount = document.getElementById('likeCount');

                if (likeCount) {
                    likeCount.textContent = data.like_count;
                }

                if (likeBtn) {
                    if (data.liked) {
                        likeBtn.classList.add('liked');
                        const svg = likeBtn.querySelector('svg');
                        if (svg) svg.setAttribute('fill', 'currentColor');
                    } else {
                        likeBtn.classList.remove('liked');
                        const svg = likeBtn.querySelector('svg');
                        if (svg) svg.setAttribute('fill', 'none');
                    }
                }
            }
        })
        .catch(function (error) {
            console.error('Error toggling like:', error);
        });
}

/**
 * Post a comment
 */
function postComment(videoId) {
    const input = document.getElementById('commentInput');
    if (!input) return;

    const content = input.value.trim();
    if (!content) return;

    fetch('/api/comment/' + videoId, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify({ content: content })
    })
        .then(function (response) { return response.json(); })
        .then(function (data) {
            if (data.success) {
                input.value = '';

                const commentCount = document.getElementById('commentCount');
                if (commentCount) {
                    commentCount.textContent = data.comment.comment_count;
                }

                addCommentToUI(data.comment);
            }
        })
        .catch(function (error) {
            console.error('Error posting comment:', error);
        });
}

/**
 * Add a new comment to the UI
 */
function addCommentToUI(comment) {
    const list = document.getElementById('commentsList');
    if (!list) return;

    const item = document.createElement('div');
    item.className = 'comment-item';
    item.innerHTML = `
        <img src="/static/uploads/${escapeHtml(comment.author_photo)}" 
             alt="${escapeHtml(comment.author)}" class="comment-avatar"
             onerror="this.src='/static/uploads/default-avatar.png'">
        <div class="comment-content">
            <div class="comment-header">
                <span class="comment-author">${escapeHtml(comment.author)}</span>
                <span class="comment-time">${escapeHtml(comment.created_at)}</span>
            </div>
            <p class="comment-text">${escapeHtml(comment.content)}</p>
        </div>
    `;

    list.insertBefore(item, list.firstChild);
}

/**
 * Load more comments
 */
function loadMoreComments(videoId) {
    fetch('/api/comments/' + videoId)
        .then(function (response) { return response.json(); })
        .then(function (data) {
            if (data.success) {
                const list = document.getElementById('commentsList');
                if (list) {
                    list.innerHTML = '';
                    data.comments.forEach(function (comment) {
                        const item = document.createElement('div');
                        item.className = 'comment-item';
                        item.innerHTML = `
                        <img src="/static/uploads/${escapeHtml(comment.author_photo)}" 
                             alt="${escapeHtml(comment.author)}" class="comment-avatar"
                             onerror="this.src='/static/uploads/default-avatar.png'">
                        <div class="comment-content">
                            <div class="comment-header">
                                <span class="comment-author">${escapeHtml(comment.author)}</span>
                                <span class="comment-time">${escapeHtml(comment.created_at)}</span>
                            </div>
                            <p class="comment-text">${escapeHtml(comment.content)}</p>
                        </div>
                    `;
                        list.appendChild(item);
                    });
                }
            }
        })
        .catch(function (error) {
            console.error('Error loading comments:', error);
        });
}

/**
 * Share a video
 */
function shareVideo(videoId) {
    const url = window.location.origin + '/video/' + videoId;

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () {
            showNotification('Link copied to clipboard!');
        }).catch(function () {
            prompt('Copy this link:', url);
        });
    } else {
        prompt('Copy this link:', url);
    }

    // Record share
    fetch('/api/share/' + videoId, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        }
    })
        .then(function (response) { return response.json(); })
        .then(function (data) {
            if (data.success) {
                const shareCount = document.getElementById('shareCount');
                if (shareCount) {
                    shareCount.textContent = data.share_count;
                }
            }
        })
        .catch(function (error) {
            console.error('Error sharing:', error);
        });
}

/**
 * Gift Modal Functions
 */
let currentGiftReceiver = null;
let currentGiftVideo = null;

function openGiftModal(receiverId, videoId) {
    currentGiftReceiver = receiverId;
    currentGiftVideo = videoId;

    const modal = document.getElementById('giftModal');
    if (modal) {
        modal.classList.add('active');
    }
}

function closeGiftModal() {
    currentGiftReceiver = null;
    currentGiftVideo = null;

    const modal = document.getElementById('giftModal');
    if (modal) {
        modal.classList.remove('active');
    }
}

function sendGift() {
    const amountInput = document.getElementById('giftAmount');
    if (!amountInput) return;

    const amount = parseInt(amountInput.value);
    if (!amount || amount <= 0) {
        alert('Please enter a valid amount.');
        return;
    }

    fetch('/api/gift', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify({
            receiver_id: currentGiftReceiver,
            video_id: currentGiftVideo,
            amount: amount
        })
    })
        .then(function (response) { return response.json(); })
        .then(function (data) {
            if (data.success) {
                const balanceEl = document.getElementById('giftBalance');
                if (balanceEl) {
                    balanceEl.textContent = data.remaining_roses;
                }

                // Update all rose balance displays
                const roseBalances = document.querySelectorAll('.rose-count');
                roseBalances.forEach(function (el) {
                    el.textContent = data.remaining_roses;
                });

                amountInput.max = data.remaining_roses;

                showNotification(data.message);
                closeGiftModal();
            } else {
                alert(data.error || 'Failed to send gift.');
            }
        })
        .catch(function (error) {
            console.error('Error sending gift:', error);
            alert('An error occurred. Please try again.');
        });
}

/**
 * Toggle comments section
 */
function toggleComments() {
    const section = document.getElementById('commentsSection');
    if (section) {
        section.classList.toggle('expanded');
    }
}

/**
 * Utility: Escape HTML to prevent XSS
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Utility: Show notification
 */
function showNotification(message) {
    // Check if there's a flash container
    let container = document.querySelector('.flash-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'flash-container';
        document.body.appendChild(container);
    }

    const flash = document.createElement('div');
    flash.className = 'flash flash-success';
    flash.setAttribute('role', 'alert');
    flash.innerHTML = `
        ${escapeHtml(message)}
        <button class="flash-close" onclick="this.parentElement.remove()" aria-label="Close">&times;</button>
    `;

    container.appendChild(flash);

    // Auto-dismiss
    setTimeout(function () {
        flash.style.opacity = '0';
        flash.style.transform = 'translateX(100%)';
        setTimeout(function () {
            flash.remove();
        }, 300);
    }, 3000);
}

/**
 * Close modal on backdrop click
 */
document.addEventListener('click', function (e) {
    if (e.target.classList.contains('modal-backdrop')) {
        closeGiftModal();
    }
});

/**
 * Keyboard shortcuts
 */
document.addEventListener('keydown', function (e) {
    // Escape to close modals
    if (e.key === 'Escape') {
        closeGiftModal();
    }
});

/**
 * Lazy load images
 */
if ('IntersectionObserver' in window) {
    const lazyImages = document.querySelectorAll('img[loading="lazy"]');
    const imageObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (entry.isIntersecting) {
                const img = entry.target;
                img.src = img.dataset.src || img.src;
                imageObserver.unobserve(img);
            }
        });
    });

    lazyImages.forEach(function (img) {
        imageObserver.observe(img);
    });
}