from django.db.models import Prefetch

from .models import Inquiry, InquiryMessage, InquiryParticipant


def ensure_inquiry_participant(inquiry, user):
    participant, _ = InquiryParticipant.objects.get_or_create(inquiry=inquiry, user=user)
    return participant


def inquiry_has_unread_for_user(inquiry, user):
    participant = inquiry.participants.filter(user=user).first()
    if participant is None:
        return False

    last_read_at = participant.last_read_at

    if inquiry.buyer_id != user.id and (last_read_at is None or inquiry.created_at > last_read_at):
        return True

    if last_read_at is None:
        return inquiry.messages.exclude(sender=user).exists()

    return inquiry.messages.exclude(sender=user).filter(created_at__gt=last_read_at).exists()


def get_user_inquiries_with_related(user):
    return Inquiry.objects.filter(
        participants__user=user,
    ).select_related(
        "product",
        "buyer",
        "seller",
    ).prefetch_related(
        Prefetch("messages", queryset=InquiryMessage.objects.select_related("sender")),
        Prefetch("participants", queryset=InquiryParticipant.objects.select_related("user")),
    ).distinct()


def get_unread_inquiry_count(user):
    if not user.is_authenticated:
        return 0
    inquiries = get_user_inquiries_with_related(user)
    return sum(1 for inquiry in inquiries if inquiry_has_unread_for_user(inquiry, user))
