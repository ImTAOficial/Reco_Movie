from .online_users import mark_user_online


class OnlineUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        mark_user_online(request.user)
        return self.get_response(request)
