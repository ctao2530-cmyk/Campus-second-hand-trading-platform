from django.contrib import admin

from .models import Category, Favorite, Friendship, Inquiry, InquiryMessage, InquiryParticipant, Product, TradeOrder, UserProfile


class InquiryMessageInline(admin.TabularInline):
    model = InquiryMessage
    extra = 0
    autocomplete_fields = ("sender",)


class InquiryParticipantInline(admin.TabularInline):
    model = InquiryParticipant
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "public_user_id", "campus", "contact_info", "is_hidden", "last_seen_at", "created_at")
    list_filter = ("is_hidden", "campus", "created_at")
    search_fields = ("user__username", "user__first_name", "public_user_id", "contact_info", "campus")
    readonly_fields = ("public_user_id", "created_at", "last_seen_at")
    autocomplete_fields = ("user",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "sort_order", "created_at")
    search_fields = ("name", "description")
    ordering = ("sort_order", "id")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "seller",
        "price",
        "original_price",
        "trade_location",
        "status",
        "view_count",
        "created_at",
    )
    list_filter = ("status", "category", "created_at", "updated_at")
    search_fields = ("title", "description", "seller__username", "seller__first_name", "trade_location")
    autocomplete_fields = ("category", "seller")
    readonly_fields = ("created_at", "updated_at", "view_count")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "product__title")
    autocomplete_fields = ("user", "product")


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ("product", "buyer", "seller", "status", "created_at", "updated_at")
    list_filter = ("status", "created_at", "updated_at")
    search_fields = ("product__title", "buyer__username", "seller__username", "message")
    autocomplete_fields = ("product", "buyer", "seller")
    readonly_fields = ("created_at", "updated_at")
    inlines = [InquiryParticipantInline, InquiryMessageInline]


@admin.register(InquiryParticipant)
class InquiryParticipantAdmin(admin.ModelAdmin):
    list_display = ("inquiry", "user", "joined_at", "last_read_at")
    list_filter = ("joined_at", "last_read_at")
    search_fields = ("inquiry__product__title", "user__username")
    autocomplete_fields = ("inquiry", "user")
    readonly_fields = ("joined_at",)


@admin.register(Friendship)
class FriendshipAdmin(admin.ModelAdmin):
    list_display = ("requester", "addressee", "status", "created_at", "updated_at")
    list_filter = ("status", "created_at", "updated_at")
    search_fields = ("requester__username", "requester__first_name", "addressee__username", "addressee__first_name")
    autocomplete_fields = ("requester", "addressee")
    readonly_fields = ("created_at", "updated_at")


@admin.register(InquiryMessage)
class InquiryMessageAdmin(admin.ModelAdmin):
    list_display = ("inquiry", "sender", "created_at")
    list_filter = ("created_at",)
    search_fields = ("inquiry__product__title", "sender__username", "content")
    autocomplete_fields = ("inquiry", "sender")
    readonly_fields = ("created_at",)


@admin.register(TradeOrder)
class TradeOrderAdmin(admin.ModelAdmin):
    list_display = ("product", "buyer", "seller", "status", "created_at", "updated_at")
    list_filter = ("status", "created_at", "updated_at")
    search_fields = ("product__title", "buyer__username", "seller__username", "note")
    autocomplete_fields = ("product", "buyer", "seller")
    readonly_fields = ("created_at", "updated_at")
