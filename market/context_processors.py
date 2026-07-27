from .inquiry_utils import get_unread_inquiry_count


def inquiry_notifications(request):
    return {
        "unread_inquiry_count": get_unread_inquiry_count(request.user),
    }
