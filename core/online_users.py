from django.core.cache import cache
from django.utils import timezone


ONLINE_USERS_KEY = 'core.online_users'
ONLINE_WINDOW_SECONDS = 300


def _current_timestamp():
    return timezone.now().timestamp()


def _active_users():
    now = _current_timestamp()
    users = cache.get(ONLINE_USERS_KEY, {})
    active = {
        user_id: last_seen
        for user_id, last_seen in users.items()
        if now - float(last_seen) <= ONLINE_WINDOW_SECONDS
    }
    cache.set(ONLINE_USERS_KEY, active, timeout=ONLINE_WINDOW_SECONDS * 2)
    return active


def mark_user_online(user):
    if not getattr(user, 'is_authenticated', False):
        return

    active = _active_users()
    active[str(user.pk)] = _current_timestamp()
    cache.set(ONLINE_USERS_KEY, active, timeout=ONLINE_WINDOW_SECONDS * 2)


def get_online_user_count():
    return len(_active_users())

