from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Prefetch, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    FriendRequestForm,
    HiddenModeForm,
    InquiryForm,
    InquiryMessageForm,
    LoginForm,
    ProductForm,
    ProfileForm,
    RegisterForm,
    TradeOrderForm,
)
from .inquiry_utils import ensure_inquiry_participant, inquiry_has_unread_for_user
from .models import Category, Favorite, Friendship, Inquiry, InquiryMessage, InquiryParticipant, Product, TradeOrder, UserProfile


User = get_user_model()


def home(request):
    featured_products = Product.objects.select_related("category", "seller").order_by("-created_at")[:3]
    categories = Category.objects.order_by("sort_order", "id")[:7]
    return render(
        request,
        "market/home.html",
        {
            "featured_products": featured_products,
            "categories": categories,
        },
    )


def register_view(request):
    if request.user.is_authenticated:
        return redirect("profile")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "注册成功，欢迎来到校园二手交易平台。")
            return redirect("profile")
        messages.error(request, "注册失败，请检查表单后重试。")
    else:
        form = RegisterForm()

    return render(request, "market/auth/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("profile")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            login(request, form.get_user())
            messages.success(request, "登录成功。")
            next_url = request.GET.get("next") or request.POST.get("next")
            return redirect(next_url or "profile")
        messages.error(request, "登录失败，用户名或密码不正确。")

    return render(request, "market/auth/login.html", {"form": form})


def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.success(request, "你已退出登录。")
    return redirect("home")


def _sync_product_trade_status(product):
    has_completed = product.trade_orders.filter(status=TradeOrder.STATUS_COMPLETED).exists()
    has_confirmed = product.trade_orders.filter(status=TradeOrder.STATUS_CONFIRMED).exists()

    if has_completed and product.status != Product.STATUS_SOLD:
        product.status = Product.STATUS_SOLD
        product.save(update_fields=["status"])
        return

    if has_confirmed and product.status != Product.STATUS_RESERVED:
        product.status = Product.STATUS_RESERVED
        product.save(update_fields=["status"])
        return

    if product.status == Product.STATUS_RESERVED:
        product.status = Product.STATUS_ON_SALE
        product.save(update_fields=["status"])


def _ensure_inquiry_core_participants(inquiry):
    ensure_inquiry_participant(inquiry, inquiry.buyer)
    ensure_inquiry_participant(inquiry, inquiry.seller)


def _mark_inquiry_read(inquiry, user):
    participant = ensure_inquiry_participant(inquiry, user)
    participant.last_read_at = timezone.now()
    participant.save(update_fields=["last_read_at"])


def _get_participant_users(inquiry):
    _ensure_inquiry_core_participants(inquiry)
    return User.objects.filter(joined_inquiries__inquiry=inquiry).distinct()


def _accepted_friendships_q(user):
    return (
        Q(requester=user, status=Friendship.STATUS_ACCEPTED)
        | Q(addressee=user, status=Friendship.STATUS_ACCEPTED)
    )


def _friend_users_queryset(user):
    friendships = Friendship.objects.filter(_accepted_friendships_q(user)).select_related("requester", "addressee")
    friend_ids = []
    for friendship in friendships:
        friend_ids.append(friendship.addressee_id if friendship.requester_id == user.id else friendship.requester_id)
    return User.objects.filter(pk__in=friend_ids).select_related("profile").order_by("username")


def _pending_received_friendships(user):
    return Friendship.objects.filter(addressee=user, status=Friendship.STATUS_PENDING).select_related("requester")


def _presence_label_for_viewer(user, viewer):
    profile = getattr(user, "profile", None)
    if profile is None:
        return "离线"
    if user == viewer:
        return profile.presence_label
    if profile.is_hidden:
        return "离线"
    return profile.presence_label

def product_list_view(request):
    products = Product.objects.select_related("category", "seller")
    categories = Category.objects.order_by("sort_order", "id")

    keyword = request.GET.get("keyword", "").strip()
    category_id = request.GET.get("category", "").strip()
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    status = request.GET.get("status", "").strip()
    sort = request.GET.get("sort", "latest").strip() or "latest"

    if keyword:
        products = products.filter(
            Q(title__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(trade_location__icontains=keyword)
            | Q(category__name__icontains=keyword)
        )

    if category_id.isdigit():
        products = products.filter(category_id=category_id)

    if min_price:
        try:
            products = products.filter(price__gte=Decimal(min_price))
        except InvalidOperation:
            min_price = ""

    if max_price:
        try:
            products = products.filter(price__lte=Decimal(max_price))
        except InvalidOperation:
            max_price = ""

    if status:
        products = products.filter(status=status)

    sort_options = {
        "latest": "-created_at",
        "price_asc": "price",
        "price_desc": "-price",
    }
    products = products.order_by(sort_options.get(sort, "-created_at"))

    active_filters = []
    if keyword:
        active_filters.append(("关键词", keyword))
    if category_id:
        selected_category = categories.filter(pk=category_id).first()
        if selected_category:
            active_filters.append(("分类", selected_category.name))
    if min_price:
        active_filters.append(("最低价格", f"¥{min_price}"))
    if max_price:
        active_filters.append(("最高价格", f"¥{max_price}"))
    if status:
        status_label = dict(Product.STATUS_CHOICES).get(status, status)
        active_filters.append(("状态", status_label))
    if sort:
        sort_label = {
            "latest": "最新发布",
            "price_asc": "价格升序",
            "price_desc": "价格降序",
        }.get(sort, sort)
        active_filters.append(("排序", sort_label))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    encoded_query = query_params.urlencode()
    page_query = f"&{encoded_query}" if encoded_query else ""

    paginator = Paginator(products, 9)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "market/product/product_list.html",
        {
            "page_obj": page_obj,
            "categories": categories,
            "page_query": page_query,
            "active_filters": active_filters,
            "current_filters": {
                "keyword": keyword,
                "category": category_id,
                "min_price": min_price,
                "max_price": max_price,
                "status": status,
                "sort": sort,
            },
            "status_choices": Product.STATUS_CHOICES,
        },
    )


def product_detail_view(request, product_id):
    product = get_object_or_404(Product.objects.select_related("category", "seller"), pk=product_id)
    Product.objects.filter(pk=product.pk).update(view_count=F("view_count") + 1)
    product.refresh_from_db()
    can_manage = request.user.is_authenticated and request.user == product.seller
    is_favorited = False
    has_inquired = False
    seller_profile = None
    inquiry_form = InquiryForm()
    trade_form = TradeOrderForm()
    buyer_trade_order = None
    seller_trade_orders = []
    can_create_trade = False
    user_inquiry = None

    if request.user.is_authenticated:
        is_favorited = Favorite.objects.filter(user=request.user, product=product).exists()
        if request.user != product.seller:
            user_inquiry = (
                Inquiry.objects.filter(buyer=request.user, product=product)
                .order_by("-updated_at", "-created_at")
                .first()
            )
        has_inquired = user_inquiry is not None
        if has_inquired and request.user != product.seller:
            seller_profile = getattr(product.seller, "profile", None)
        if request.user == product.seller:
            seller_trade_orders = list(
                TradeOrder.objects.filter(product=product).select_related("buyer", "seller").order_by("-created_at")
            )
        else:
            buyer_trade_order = (
                TradeOrder.objects.filter(product=product, buyer=request.user)
                .select_related("seller")
                .order_by("-created_at")
                .first()
            )
            # Trade requests are scoped per product. A user may keep applying for other products.
            active_statuses = {TradeOrder.STATUS_PENDING, TradeOrder.STATUS_CONFIRMED}
            has_active_trade = buyer_trade_order is not None and buyer_trade_order.status in active_statuses
            can_create_trade = product.status == Product.STATUS_ON_SALE and not has_active_trade

    return render(
        request,
        "market/product/product_detail.html",
        {
            "product": product,
            "can_manage": can_manage,
            "is_favorited": is_favorited,
            "has_inquired": has_inquired,
            "seller_profile": seller_profile,
            "inquiry_form": inquiry_form,
            "trade_form": trade_form,
            "buyer_trade_order": buyer_trade_order,
            "seller_trade_orders": seller_trade_orders,
            "can_create_trade": can_create_trade,
            "user_inquiry": user_inquiry,
        },
    )


@login_required
def product_create_view(request):
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.save()
            messages.success(request, "商品发布成功。")
            return redirect("product_detail", product_id=product.pk)
        messages.error(request, "商品发布失败，请检查下方填写内容。")
    else:
        form = ProductForm()

    return render(
        request,
        "market/product/product_form.html",
        {
            "form": form,
            "page_title": "发布商品",
            "submit_text": "立即发布",
        },
    )


def _get_owned_product_or_forbid(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    if product.seller != request.user:
        return None
    return product


@login_required
def product_update_view(request, product_id):
    product = _get_owned_product_or_forbid(request, product_id)
    if product is None:
        return HttpResponseForbidden("你只能编辑自己发布的商品。")

    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, "商品修改成功。")
            return redirect("product_detail", product_id=product.pk)
        messages.error(request, "商品修改失败，请检查下方填写内容。")
    else:
        form = ProductForm(instance=product)

    return render(
        request,
        "market/product/product_form.html",
        {
            "form": form,
            "product": product,
            "page_title": "编辑商品",
            "submit_text": "保存修改",
        },
    )


@login_required
def product_delete_view(request, product_id):
    product = _get_owned_product_or_forbid(request, product_id)
    if product is None:
        return HttpResponseForbidden("你只能删除自己发布的商品。")

    if request.method == "POST":
        product.delete()
        messages.success(request, "商品删除成功。")
        return redirect("my_products")

    return render(request, "market/product/product_confirm_delete.html", {"product": product})


@login_required
def my_products_view(request):
    products = Product.objects.filter(seller=request.user).select_related("category").order_by("-created_at")
    return render(request, "market/product/my_products.html", {"products": products})


@login_required
def toggle_product_listing_view(request, product_id):
    if request.method != "POST":
        messages.error(request, "商品状态变更请求无效。")
        return redirect("my_products")

    product = _get_owned_product_or_forbid(request, product_id)
    if product is None:
        return HttpResponseForbidden("你只能管理自己发布的商品。")

    if product.status == Product.STATUS_SOLD:
        messages.error(request, "已售出的商品不能重新上架。")
        return redirect("my_products")

    product.status = Product.STATUS_OFFLINE if product.status != Product.STATUS_OFFLINE else Product.STATUS_ON_SALE
    product.save(update_fields=["status", "updated_at"])
    if product.status == Product.STATUS_OFFLINE:
        messages.success(request, "商品已下架。")
    else:
        messages.success(request, "商品已重新上架。")
    return redirect("my_products")


@login_required
def toggle_favorite_view(request, product_id):
    if request.method != "POST":
        messages.error(request, "收藏请求无效。")
        return redirect("product_detail", product_id=product_id)

    product = get_object_or_404(Product, pk=product_id)
    if product.seller == request.user:
        messages.error(request, "不能收藏自己发布的商品。")
        return redirect("product_detail", product_id=product.pk)

    if product.status in {Product.STATUS_SOLD, Product.STATUS_OFFLINE}:
        messages.error(request, "当前商品状态不支持收藏操作。")
        return redirect("product_detail", product_id=product.pk)

    favorite, created = Favorite.objects.get_or_create(user=request.user, product=product)
    if created:
        messages.success(request, "已加入收藏。")
    else:
        favorite.delete()
        messages.success(request, "已取消收藏。")
    return redirect("product_detail", product_id=product.pk)


@login_required
def my_favorites_view(request):
    favorites = Favorite.objects.filter(user=request.user).select_related(
        "product",
        "product__category",
        "product__seller",
    )
    return render(request, "market/favorite/my_favorites.html", {"favorites": favorites})


@login_required
def create_inquiry_view(request, product_id):
    if request.method != "POST":
        messages.error(request, "咨询请求无效。")
        return redirect("product_detail", product_id=product_id)

    product = get_object_or_404(Product.objects.select_related("seller"), pk=product_id)
    if product.seller == request.user:
        messages.error(request, "不能咨询自己发布的商品。")
        return redirect("product_detail", product_id=product.pk)

    if product.status in {Product.STATUS_SOLD, Product.STATUS_OFFLINE}:
        messages.error(request, "该商品当前不支持发起新的咨询。")
        return redirect("product_detail", product_id=product.pk)

    form = InquiryForm(request.POST or None)
    if form.is_valid():
        existing_inquiry = (
            Inquiry.objects.filter(
                product=product,
                buyer=request.user,
                seller=product.seller,
                status__in=[Inquiry.STATUS_PENDING, Inquiry.STATUS_REPLIED],
            )
            .order_by("-updated_at", "-created_at")
            .first()
        )
        if existing_inquiry:
            _ensure_inquiry_core_participants(existing_inquiry)
            InquiryMessage.objects.create(
                inquiry=existing_inquiry,
                sender=request.user,
                content=form.cleaned_data["message"],
            )
            existing_inquiry.status = Inquiry.STATUS_PENDING
            existing_inquiry.save(update_fields=["status", "updated_at"])
            _mark_inquiry_read(existing_inquiry, request.user)
            inquiry = existing_inquiry
            messages.success(request, "私信已发送，已进入与卖家的对话。")
        else:
            inquiry = form.save(commit=False)
            inquiry.product = product
            inquiry.buyer = request.user
            inquiry.seller = product.seller
            inquiry.save()
            _ensure_inquiry_core_participants(inquiry)
            _mark_inquiry_read(inquiry, request.user)
            messages.success(request, "已创建对话并发送第一条私信，现已解锁卖家联系方式。")
        return redirect("inquiry_chat", inquiry_id=inquiry.pk)

    messages.error(request, "咨询发送失败，请检查填写内容。")
    return redirect("product_detail", product_id=product.pk)


def _get_inquiry_for_user(inquiry_id, user):
    inquiry = get_object_or_404(
        Inquiry.objects.select_related("product", "buyer", "seller", "seller__profile"),
        pk=inquiry_id,
    )
    _ensure_inquiry_core_participants(inquiry)
    if not InquiryParticipant.objects.filter(inquiry=inquiry, user=user).exists():
        return None
    return inquiry


def _build_conversation_messages(inquiry):
    messages = [
        {
            "sender": inquiry.buyer,
            "content": inquiry.message,
            "created_at": inquiry.created_at,
            "is_initial": True,
        }
    ]
    for message in inquiry.messages.select_related("sender").all():
        messages.append(
            {
                "sender": message.sender,
                "content": message.content,
                "created_at": message.created_at,
                "is_initial": False,
            }
        )
    return messages


@login_required
def inquiry_chat_view(request, inquiry_id):
    inquiry = _get_inquiry_for_user(inquiry_id, request.user)
    if inquiry is None:
        return HttpResponseForbidden("你无权查看这个私信会话。")

    inquiry = Inquiry.objects.prefetch_related(
        Prefetch("messages", queryset=InquiryMessage.objects.select_related("sender")),
        Prefetch("participants", queryset=InquiryParticipant.objects.select_related("user")),
    ).get(pk=inquiry.pk)
    _ensure_inquiry_core_participants(inquiry)
    _mark_inquiry_read(inquiry, request.user)
    conversation_messages = _build_conversation_messages(inquiry)
    seller_profile = getattr(inquiry.seller, "profile", None)
    participants = [participant.user for participant in inquiry.participants.all()]
    if request.user == inquiry.buyer:
        primary_other_user = inquiry.seller
    elif request.user == inquiry.seller:
        primary_other_user = inquiry.buyer
    else:
        primary_other_user = inquiry.buyer
    other_display_names = [user.first_name or user.username for user in participants if user != request.user]
    chat_title = "、".join(other_display_names) if other_display_names else "当前会话"
    form = InquiryMessageForm()
    participant_cards = [
        {
            "user": participant,
            "presence_label": _presence_label_for_viewer(participant, request.user),
        }
        for participant in participants
    ]
    return render(
        request,
        "market/inquiry/inquiry_chat.html",
        {
            "inquiry": inquiry,
            "conversation_messages": conversation_messages,
            "seller_profile": seller_profile,
            "primary_other_user": primary_other_user,
            "participants": participants,
            "participant_cards": participant_cards,
            "chat_title": chat_title,
            "form": form,
        },
    )


@login_required
def send_inquiry_message_view(request, inquiry_id):
    if request.method != "POST":
        messages.error(request, "消息发送请求无效。")
        return redirect("inquiry_chat", inquiry_id=inquiry_id)

    inquiry = _get_inquiry_for_user(inquiry_id, request.user)
    if inquiry is None:
        return HttpResponseForbidden("你无权向这个会话发送消息。")

    if inquiry.product.status == Product.STATUS_OFFLINE:
        messages.error(request, "该商品已下架，当前会话仅可查看历史记录。")
        return redirect("inquiry_chat", inquiry_id=inquiry.pk)

    form = InquiryMessageForm(request.POST or None)
    if form.is_valid():
        InquiryMessage.objects.create(
            inquiry=inquiry,
            sender=request.user,
            content=form.cleaned_data["content"],
        )
        inquiry.status = Inquiry.STATUS_REPLIED if request.user == inquiry.seller else Inquiry.STATUS_PENDING
        inquiry.save(update_fields=["status", "updated_at"])
        _mark_inquiry_read(inquiry, request.user)
        messages.success(request, "私信已发送。")
    else:
        messages.error(request, "发送失败，请检查消息内容。")
    return redirect("inquiry_chat", inquiry_id=inquiry.pk)


@login_required
def my_inquiries_view(request):
    sent_inquiries = (
        Inquiry.objects.filter(buyer=request.user)
        .select_related("product", "seller")
        .prefetch_related(
            Prefetch("messages", queryset=InquiryMessage.objects.select_related("sender")),
            Prefetch("participants", queryset=InquiryParticipant.objects.select_related("user")),
        )
        .order_by("-updated_at", "-created_at")
    )
    received_inquiries = (
        Inquiry.objects.filter(seller=request.user)
        .select_related("product", "buyer")
        .prefetch_related(
            Prefetch("messages", queryset=InquiryMessage.objects.select_related("sender")),
            Prefetch("participants", queryset=InquiryParticipant.objects.select_related("user")),
        )
        .order_by("-updated_at", "-created_at")
    )
    sent_unread_ids = {inquiry.id for inquiry in sent_inquiries if inquiry_has_unread_for_user(inquiry, request.user)}
    received_unread_ids = {
        inquiry.id for inquiry in received_inquiries if inquiry_has_unread_for_user(inquiry, request.user)
    }
    return render(
        request,
        "market/inquiry/my_inquiries.html",
        {
            "sent_inquiries": sent_inquiries,
            "received_inquiries": received_inquiries,
            "sent_unread_ids": sent_unread_ids,
            "received_unread_ids": received_unread_ids,
        },
    )


@login_required
def friends_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    friendships = Friendship.objects.filter(_accepted_friendships_q(request.user)).select_related(
        "requester",
        "requester__profile",
        "addressee",
        "addressee__profile",
    )
    friend_cards = []
    for friendship in friendships:
        friend = friendship.addressee if friendship.requester_id == request.user.id else friendship.requester
        friend_cards.append(
            {
                "user": friend,
                "friendship_id": friendship.id,
                "presence_label": _presence_label_for_viewer(friend, request.user),
            }
        )
    friends = [item["user"] for item in friend_cards]
    pending_received = _pending_received_friendships(request.user)
    pending_sent = Friendship.objects.filter(requester=request.user, status=Friendship.STATUS_PENDING).select_related("addressee")
    request_form = FriendRequestForm()
    hidden_form = HiddenModeForm(instance=profile)
    return render(
        request,
        "market/friend/friends.html",
        {
            "profile": profile,
            "friends": friends,
            "friend_cards": friend_cards,
            "pending_received": pending_received,
            "pending_sent": pending_sent,
            "request_form": request_form,
            "hidden_form": hidden_form,
        },
    )


@login_required
def send_friend_request_view(request):
    if request.method != "POST":
        messages.error(request, "好友申请请求无效。")
        return redirect("friends")

    form = FriendRequestForm(request.POST or None)
    if form.is_valid():
        invited_public_id = form.cleaned_data["public_user_id"]
        invited_profile = UserProfile.objects.filter(public_user_id=invited_public_id).select_related("user").first()
        if invited_profile is None:
            messages.error(request, "未找到该用户 ID 对应的账号。")
            return redirect("friends")
        invited_user = invited_profile.user
        if invited_user == request.user:
            messages.error(request, "不能添加自己为好友。")
            return redirect("friends")
        if invited_user.is_superuser:
            messages.error(request, "不能添加该账号为好友。")
            return redirect("friends")
        existing_friendship = Friendship.objects.filter(
            Q(requester=request.user, addressee=invited_user)
            | Q(requester=invited_user, addressee=request.user)
        ).first()
        if existing_friendship:
            if existing_friendship.status == Friendship.STATUS_ACCEPTED:
                messages.error(request, "你们已经是好友了。")
            elif existing_friendship.status == Friendship.STATUS_PENDING:
                messages.error(request, "好友申请已存在，请等待对方处理。")
            else:
                messages.error(request, "你们之间已有历史好友记录，当前不能重复申请。")
            return redirect("friends")
        Friendship.objects.create(
            requester=request.user,
            addressee=invited_user,
            status=Friendship.STATUS_PENDING,
        )
        messages.success(request, f"已向用户 ID {invited_public_id} 发送好友申请。")
    else:
        messages.error(request, "好友申请发送失败，请输入有效的用户 ID。")
    return redirect("friends")


@login_required
def accept_friend_request_view(request, friendship_id):
    if request.method != "POST":
        messages.error(request, "好友申请处理请求无效。")
        return redirect("friends")

    friendship = get_object_or_404(Friendship, pk=friendship_id, addressee=request.user)
    if friendship.status != Friendship.STATUS_PENDING:
        messages.error(request, "这条好友申请已经处理过了。")
        return redirect("friends")
    friendship.status = Friendship.STATUS_ACCEPTED
    friendship.save(update_fields=["status", "updated_at"])
    messages.success(request, f"你已接受 {friendship.requester.username} 的好友申请。")
    return redirect("friends")


@login_required
def decline_friend_request_view(request, friendship_id):
    if request.method != "POST":
        messages.error(request, "好友申请处理请求无效。")
        return redirect("friends")

    friendship = get_object_or_404(Friendship, pk=friendship_id, addressee=request.user)
    if friendship.status != Friendship.STATUS_PENDING:
        messages.error(request, "这条好友申请已经处理过了。")
        return redirect("friends")
    friendship.status = Friendship.STATUS_DECLINED
    friendship.save(update_fields=["status", "updated_at"])
    messages.success(request, "你已拒绝这条好友申请。")
    return redirect("friends")


@login_required
def remove_friend_view(request, friendship_id):
    if request.method != "POST":
        messages.error(request, "删除好友请求无效。")
        return redirect("friends")

    friendship = get_object_or_404(
        Friendship,
        pk=friendship_id,
    )
    if request.user not in {friendship.requester, friendship.addressee}:
        return HttpResponseForbidden("你无权删除这条好友关系。")
    friendship.delete()
    messages.success(request, "好友已删除。")
    return redirect("friends")


@login_required
def toggle_hidden_mode_view(request):
    if request.method != "POST":
        messages.error(request, "在线状态设置请求无效。")
        return redirect("friends")

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    form = HiddenModeForm(request.POST or None, instance=profile)
    if form.is_valid():
        form.save()
        messages.success(request, "在线状态设置已更新。")
    else:
        messages.error(request, "在线状态更新失败。")
    return redirect("friends")


@login_required
def create_trade_order_view(request, product_id):
    if request.method != "POST":
        messages.error(request, "交易请求无效。")
        return redirect("product_detail", product_id=product_id)

    product = get_object_or_404(Product.objects.select_related("seller"), pk=product_id)
    if product.seller == request.user:
        messages.error(request, "不能对自己发布的商品发起交易。")
        return redirect("product_detail", product_id=product.pk)

    if product.status == Product.STATUS_SOLD:
        messages.error(request, "该商品已售出，无法再发起新的交易请求。")
        return redirect("product_detail", product_id=product.pk)

    if product.status == Product.STATUS_RESERVED:
        messages.error(request, "该商品当前已被预定，请稍后再试。")
        return redirect("product_detail", product_id=product.pk)

    if product.status == Product.STATUS_OFFLINE:
        messages.error(request, "该商品已下架，暂时无法发起交易。")
        return redirect("product_detail", product_id=product.pk)

    existing_order = TradeOrder.objects.filter(
        product=product,
        buyer=request.user,
        status__in=[TradeOrder.STATUS_PENDING, TradeOrder.STATUS_CONFIRMED],
    ).first()
    if existing_order:
        messages.error(request, "你已经对该商品发起过有效交易请求。")
        return redirect("product_detail", product_id=product.pk)

    form = TradeOrderForm(request.POST or None)
    if form.is_valid():
        order = form.save(commit=False)
        order.product = product
        order.buyer = request.user
        order.seller = product.seller
        order.save()
        messages.success(request, "交易请求已发送给卖家。")
    else:
        messages.error(request, "交易请求发送失败，请检查备注内容。")

    return redirect("product_detail", product_id=product.pk)


@login_required
def my_trades_view(request):
    as_buyer = TradeOrder.objects.filter(buyer=request.user).select_related("product", "seller").order_by("-created_at")
    as_seller = TradeOrder.objects.filter(seller=request.user).select_related("product", "buyer").order_by("-created_at")
    return render(
        request,
        "market/trade/my_trades.html",
        {
            "as_buyer": as_buyer,
            "as_seller": as_seller,
        },
    )


@login_required
def reject_trade_order_view(request, order_id):
    if request.method != "POST":
        messages.error(request, "交易状态变更请求无效。")
        return redirect("my_trades")

    order = get_object_or_404(TradeOrder.objects.select_related("product", "buyer", "seller"), pk=order_id)
    if order.seller != request.user:
        return HttpResponseForbidden("只有卖家可以拒绝该交易请求。")

    if order.status != TradeOrder.STATUS_PENDING:
        messages.error(request, "只有待确认的交易请求才能被拒绝。")
        return redirect("my_trades")

    order.status = TradeOrder.STATUS_CANCELLED
    order.save(update_fields=["status", "updated_at"])
    _sync_product_trade_status(order.product)
    messages.success(request, "你已拒绝这笔交易请求。")
    return redirect("my_trades")


@login_required
def confirm_trade_order_view(request, order_id):
    if request.method != "POST":
        messages.error(request, "交易状态变更请求无效。")
        return redirect("my_trades")

    order = get_object_or_404(TradeOrder.objects.select_related("product", "buyer", "seller"), pk=order_id)
    if order.seller != request.user:
        return HttpResponseForbidden("只有卖家可以确认该交易请求。")

    if order.status != TradeOrder.STATUS_PENDING:
        messages.error(request, "只有待确认的交易请求才能被确认。")
        return redirect("my_trades")

    if order.product.status in {Product.STATUS_SOLD, Product.STATUS_OFFLINE}:
        messages.error(request, "该商品当前状态不可再确认交易。")
        return redirect("my_trades")

    order.status = TradeOrder.STATUS_CONFIRMED
    order.save(update_fields=["status", "updated_at"])
    if order.product.status != Product.STATUS_RESERVED:
        order.product.status = Product.STATUS_RESERVED
        order.product.save(update_fields=["status"])
    messages.success(request, "交易已确认，商品状态已更新为已预定。")
    return redirect("my_trades")


@login_required
def complete_trade_order_view(request, order_id):
    if request.method != "POST":
        messages.error(request, "交易状态变更请求无效。")
        return redirect("my_trades")

    order = get_object_or_404(TradeOrder.objects.select_related("product", "buyer", "seller"), pk=order_id)
    if order.seller != request.user:
        return HttpResponseForbidden("只有卖家可以完成该交易。")

    if order.status != TradeOrder.STATUS_CONFIRMED:
        messages.error(request, "只有已确认的交易才能完成。")
        return redirect("my_trades")

    order.status = TradeOrder.STATUS_COMPLETED
    order.save(update_fields=["status", "updated_at"])
    if order.product.status != Product.STATUS_SOLD:
        order.product.status = Product.STATUS_SOLD
        order.product.save(update_fields=["status"])
    messages.success(request, "交易已完成，商品状态已更新为已售出。")
    return redirect("my_trades")


@login_required
def cancel_trade_order_view(request, order_id):
    if request.method != "POST":
        messages.error(request, "交易状态变更请求无效。")
        return redirect("my_trades")

    order = get_object_or_404(TradeOrder.objects.select_related("product", "buyer", "seller"), pk=order_id)
    if request.user not in {order.buyer, order.seller}:
        return HttpResponseForbidden("你无权取消这笔交易。")

    if order.status == TradeOrder.STATUS_COMPLETED:
        messages.error(request, "已完成的交易不能取消。")
        return redirect("my_trades")

    if order.status == TradeOrder.STATUS_CANCELLED:
        messages.error(request, "该交易已经取消。")
        return redirect("my_trades")

    order.status = TradeOrder.STATUS_CANCELLED
    order.save(update_fields=["status", "updated_at"])
    _sync_product_trade_status(order.product)
    messages.success(request, "交易请求已取消。")
    return redirect("my_trades")


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    published_products = Product.objects.filter(seller=request.user)[:5]
    favorite_products = Favorite.objects.filter(user=request.user).select_related("product")[:5]
    sent_inquiries = Inquiry.objects.filter(buyer=request.user).select_related("product", "seller").order_by("-updated_at")[:5]
    received_inquiries = Inquiry.objects.filter(seller=request.user).select_related("product", "buyer").order_by("-updated_at")[:5]
    trade_orders = TradeOrder.objects.filter(Q(buyer=request.user) | Q(seller=request.user)).select_related(
        "product",
        "buyer",
        "seller",
    )

    context = {
        "profile": profile,
        "published_products": published_products,
        "favorite_products": favorite_products,
        "sent_inquiries": sent_inquiries,
        "received_inquiries": received_inquiries,
        "trade_orders": trade_orders.distinct()[:5],
        "published_products_count": Product.objects.filter(seller=request.user).count(),
        "favorite_products_count": Favorite.objects.filter(user=request.user).count(),
        "sent_inquiries_count": Inquiry.objects.filter(buyer=request.user).count(),
        "trade_orders_count": trade_orders.distinct().count(),
        "friend_count": _friend_users_queryset(request.user).count(),
        "presence_label": profile.presence_label,
        "public_user_id": profile.public_user_id,
    }
    return render(request, "market/profile/profile.html", context)


@login_required
def edit_profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "个人资料更新成功。")
            return redirect("profile")
        messages.error(request, "个人资料更新失败，请检查下方填写内容。")
    else:
        form = ProfileForm(instance=profile, user=request.user)

    return render(request, "market/profile/edit_profile.html", {"form": form, "profile": profile})
