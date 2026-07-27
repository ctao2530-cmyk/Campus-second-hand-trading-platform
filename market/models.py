from datetime import timedelta
from random import randint

from django.conf import settings
from django.db import IntegrityError, models
from django.utils import timezone


def user_avatar_upload_path(instance, filename):
    return f"avatars/user_{instance.user_id}/{filename}"


def product_image_upload_path(instance, filename):
    return f"products/user_{instance.seller_id}/{filename}"


def generate_public_user_id():
    while True:
        public_id = randint(100000, 999999999)
        if not UserProfile.objects.filter(public_user_id=public_id).exists():
            return public_id


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    contact_info = models.CharField(max_length=50, blank=True)
    campus = models.CharField(max_length=120, blank=True)
    avatar = models.ImageField(upload_to=user_avatar_upload_path, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    public_user_id = models.PositiveBigIntegerField(unique=True, null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    is_hidden = models.BooleanField(default=False)

    class Meta:
        verbose_name = "用户资料"
        verbose_name_plural = "用户资料"

    def __str__(self):
        return f"{self.user.username} profile"

    def save(self, *args, **kwargs):
        if not self.public_user_id:
            self.public_user_id = generate_public_user_id()
        for _ in range(5):
            try:
                return super().save(*args, **kwargs)
            except IntegrityError:
                self.public_user_id = generate_public_user_id()
        return super().save(*args, **kwargs)

    @property
    def presence_label(self):
        if self.is_hidden:
            return "隐身中"
        if self.last_seen_at and self.last_seen_at >= timezone.now() - timedelta(minutes=5):
            return "在线"
        return "离线"

    @property
    def is_online(self):
        return self.presence_label == "在线"


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "商品分类"
        verbose_name_plural = "商品分类"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.name


class Product(models.Model):
    STATUS_ON_SALE = "on_sale"
    STATUS_RESERVED = "reserved"
    STATUS_SOLD = "sold"
    STATUS_OFFLINE = "offline"
    STATUS_CHOICES = [
        (STATUS_ON_SALE, "在售"),
        (STATUS_RESERVED, "已预定"),
        (STATUS_SOLD, "已售出"),
        (STATUS_OFFLINE, "已下架"),
    ]

    title = models.CharField(max_length=120)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    condition = models.CharField(max_length=50)
    trade_location = models.CharField(max_length=120)
    image = models.ImageField(upload_to=product_image_upload_path, blank=True)
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="products",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    view_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ON_SALE)

    class Meta:
        verbose_name = "商品"
        verbose_name_plural = "商品"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.seller.username}"

    @property
    def detail_display_title(self):
        return self.title

    @property
    def card_display_title(self):
        return self.title

    @property
    def detail_display_description(self):
        return self.description

    @property
    def detail_trade_location(self):
        return self.trade_location

    @property
    def card_condition_label(self):
        return self.condition

    @property
    def favorite_count(self):
        return self.favorites.count()

    @property
    def card_seller_name(self):
        return self.seller.first_name or self.seller.username


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="favorites")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "收藏记录"
        verbose_name_plural = "收藏记录"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_user_product_favorite")
        ]

    def __str__(self):
        return f"{self.user.username} favorited {self.product.title}"


class Inquiry(models.Model):
    STATUS_PENDING = "pending"
    STATUS_REPLIED = "replied"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "待处理"),
        (STATUS_REPLIED, "已回复"),
        (STATUS_CLOSED, "已关闭"),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="inquiries")
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_inquiries",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_inquiries",
    )
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    class Meta:
        verbose_name = "咨询留言"
        verbose_name_plural = "咨询留言"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.buyer.username} asked about {self.product.title}"


class InquiryParticipant(models.Model):
    inquiry = models.ForeignKey(Inquiry, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="joined_inquiries",
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "会话参与者"
        verbose_name_plural = "会话参与者"
        ordering = ["joined_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["inquiry", "user"], name="unique_inquiry_participant")
        ]

    def __str__(self):
        return f"{self.user.username} in {self.inquiry.product.title}"


class Friendship(models.Model):
    STATUS_PENDING = "pending"
    STATUS_ACCEPTED = "accepted"
    STATUS_DECLINED = "declined"
    STATUS_CHOICES = [
        (STATUS_PENDING, "待确认"),
        (STATUS_ACCEPTED, "已接受"),
        (STATUS_DECLINED, "已拒绝"),
    ]

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_friendships",
    )
    addressee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_friendships",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "好友关系"
        verbose_name_plural = "好友关系"
        ordering = ["-updated_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["requester", "addressee"], name="unique_friendship_direction")
        ]

    def __str__(self):
        return f"{self.requester.username} -> {self.addressee.username} ({self.status})"


class InquiryMessage(models.Model):
    inquiry = models.ForeignKey(Inquiry, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="inquiry_messages",
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "私信消息"
        verbose_name_plural = "私信消息"
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.sender.username} -> {self.inquiry.product.title}"


class TradeOrder(models.Model):
    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "待确认"),
        (STATUS_CONFIRMED, "已确认"),
        (STATUS_COMPLETED, "已完成"),
        (STATUS_CANCELLED, "已取消"),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="trade_orders")
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="buy_orders",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sell_orders",
    )
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    class Meta:
        verbose_name = "交易记录"
        verbose_name_plural = "交易记录"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product.title} - {self.buyer.username} to {self.seller.username}"
