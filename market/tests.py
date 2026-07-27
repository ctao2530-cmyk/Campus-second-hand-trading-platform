import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Category, Favorite, Friendship, Inquiry, InquiryMessage, InquiryParticipant, Product, TradeOrder, UserProfile


TEST_MEDIA_ROOT = tempfile.mkdtemp()


def make_test_image(name="test.gif"):
    return SimpleUploadedFile(
        name,
        (
            b"GIF87a\x01\x00\x01\x00\x80\x00\x00"
            b"\x00\x00\x00\xff\xff\xff!\xf9\x04"
            b"\x01\x00\x00\x00\x00,\x00\x00\x00"
            b"\x00\x01\x00\x01\x00\x00\x02\x02D"
            b"\x01\x00;"
        ),
        content_type="image/gif",
    )


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class MarketIntegrationTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.client = Client()
        self.category = Category.objects.order_by("sort_order", "id").first()
        if self.category is None:
            self.category = Category.objects.create(name="数码产品", description="电子设备", sort_order=1)
        self.seller = User.objects.create_user(
            username="seller",
            password="Pass12345!",
            first_name="Seller",
            email="seller@example.com",
        )
        self.buyer = User.objects.create_user(
            username="buyer",
            password="Pass12345!",
            first_name="Buyer",
            email="buyer@example.com",
        )
        self.other_user = User.objects.create_user(
            username="other",
            password="Pass12345!",
            first_name="Other",
            email="other@example.com",
        )
        self.product = Product.objects.create(
            title="Campus Laptop",
            description="A dependable study laptop.",
            category=self.category,
            price="1999.00",
            original_price="3999.00",
            condition="90% new",
            trade_location="Library Lobby",
            seller=self.seller,
            status=Product.STATUS_ON_SALE,
        )
        self.seller.profile.contact_info = "seller-wechat"
        self.seller.profile.campus = "North Campus"
        self.seller.profile.save()

    def login_buyer(self):
        self.client.login(username="buyer", password="Pass12345!")

    def login_seller(self):
        self.client.login(username="seller", password="Pass12345!")

    def test_register_login_logout_and_profile_flow(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newstudent",
                "email": "newstudent@example.com",
                "password1": "Pass12345!",
                "password2": "Pass12345!",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(username="newstudent").exists())
        self.assertTrue(UserProfile.objects.filter(user__username="newstudent").exists())
        self.assertTrue(User.objects.get(username="newstudent").profile.public_user_id)

        self.client.get(reverse("logout"), follow=True)
        response = self.client.post(
            reverse("login"),
            {"username": "newstudent", "password": "Pass12345!"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reverse("edit_profile"),
            {
                "first_name": "New Student",
                "email": "updated@example.com",
                "contact_info": "wechat-123",
                "campus": "East Campus",
                "bio": "Love finding good campus deals.",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        updated_user = User.objects.get(username="newstudent")
        self.assertEqual(updated_user.first_name, "New Student")
        self.assertEqual(updated_user.profile.campus, "East Campus")

    def test_anonymous_access_redirects_for_member_pages(self):
        protected_urls = [
            reverse("profile"),
            reverse("edit_profile"),
            reverse("my_products"),
            reverse("my_favorites"),
            reverse("my_inquiries"),
            reverse("my_trades"),
            reverse("product_create"),
        ]
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response.url)

    def test_product_publish_upload_edit_delete_and_permission_control(self):
        self.login_buyer()
        create_response = self.client.post(
            reverse("product_create"),
            {
                "title": "Desk Lamp",
                "description": "Warm light and stable base.",
                "category": self.category.id,
                "price": "88.00",
                "original_price": "129.00",
                "condition": "80% new",
                "trade_location": "Dormitory Gate",
                "image": make_test_image(),
                "status": Product.STATUS_ON_SALE,
            },
            follow=True,
        )
        self.assertEqual(create_response.status_code, 200)
        created_product = Product.objects.get(title="Desk Lamp")
        self.assertTrue(created_product.image.name.startswith("products/user_"))
        initial_view_count = created_product.view_count

        detail_response = self.client.get(reverse("product_detail", args=[created_product.id]))
        self.assertEqual(detail_response.status_code, 200)
        created_product.refresh_from_db()
        self.assertEqual(created_product.view_count, initial_view_count + 1)

        update_response = self.client.post(
            reverse("product_update", args=[created_product.id]),
            {
                "title": "Desk Lamp Updated",
                "description": "Updated description.",
                "category": self.category.id,
                "price": "99.00",
                "original_price": "129.00",
                "condition": "85% new",
                "trade_location": "Dormitory Gate",
                "status": Product.STATUS_RESERVED,
            },
            follow=True,
        )
        self.assertEqual(update_response.status_code, 200)
        created_product.refresh_from_db()
        self.assertEqual(created_product.title, "Desk Lamp Updated")
        self.assertEqual(created_product.status, Product.STATUS_RESERVED)

        self.client.logout()
        self.login_seller()
        forbidden_response = self.client.get(reverse("product_update", args=[created_product.id]))
        self.assertEqual(forbidden_response.status_code, 403)

        self.client.logout()
        self.login_buyer()
        delete_response = self.client.post(reverse("product_delete", args=[created_product.id]), follow=True)
        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(Product.objects.filter(id=created_product.id).exists())

    def test_product_form_validation_blocks_invalid_price_and_blank_text(self):
        self.login_buyer()
        before_count = Product.objects.count()
        response = self.client.post(
            reverse("product_create"),
            {
                "title": "   ",
                "description": "   ",
                "category": self.category.id,
                "price": "0",
                "condition": "   ",
                "trade_location": "   ",
                "status": Product.STATUS_ON_SALE,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "商品价格必须大于 0")
        self.assertEqual(Product.objects.count(), before_count)

    def test_search_and_filtering(self):
        Product.objects.create(
            title="Math Textbook",
            description="Useful for calculus class.",
            category=self.category,
            price="30.00",
            condition="70% new",
            trade_location="Teaching Building",
            seller=self.other_user,
            status=Product.STATUS_RESERVED,
        )
        Product.objects.create(
            title="Sports Bottle",
            description="For gym sessions.",
            category=self.category,
            price="15.00",
            condition="95% new",
            trade_location="Playground",
            seller=self.other_user,
            status=Product.STATUS_ON_SALE,
        )

        response = self.client.get(
            reverse("product_list"),
            {
                "keyword": "Math",
                "category": str(self.category.id),
                "min_price": "20",
                "max_price": "50",
                "status": Product.STATUS_RESERVED,
                "sort": "price_desc",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Math Textbook")
        self.assertNotContains(response, "Sports Bottle")

    def test_product_list_uses_real_seller_name(self):
        demo_seller = User.objects.create_user(username="demo_seller", password="Pass12345!", first_name="演示卖家")
        Product.objects.create(
            title="Demo Headphones",
            description="demo",
            category=self.category,
            price="99.00",
            condition="90% new",
            trade_location="Main Library",
            seller=demo_seller,
            status=Product.STATUS_ON_SALE,
        )
        response = self.client.get(reverse("product_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "演示卖家")
        self.assertNotContains(response, "user1")

    def test_favorite_flow_and_own_product_protection(self):
        self.login_buyer()
        add_response = self.client.post(reverse("toggle_favorite", args=[self.product.id]), follow=True)
        self.assertEqual(add_response.status_code, 200)
        self.assertTrue(Favorite.objects.filter(user=self.buyer, product=self.product).exists())

        remove_response = self.client.post(reverse("toggle_favorite", args=[self.product.id]), follow=True)
        self.assertEqual(remove_response.status_code, 200)
        self.assertFalse(Favorite.objects.filter(user=self.buyer, product=self.product).exists())

        self.client.logout()
        self.login_seller()
        own_response = self.client.post(reverse("toggle_favorite", args=[self.product.id]), follow=True)
        self.assertEqual(own_response.status_code, 200)
        self.assertFalse(Favorite.objects.filter(user=self.seller, product=self.product).exists())

    def test_inquiry_flow_and_contact_visibility(self):
        self.login_buyer()
        response = self.client.post(
            reverse("create_inquiry", args=[self.product.id]),
            {"message": "Can we meet tomorrow afternoon?"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        inquiry = Inquiry.objects.get(buyer=self.buyer, product=self.product)
        self.assertEqual(inquiry.message, "Can we meet tomorrow afternoon?")
        self.assertEqual(inquiry.messages.count(), 0)
        self.assertEqual(InquiryParticipant.objects.filter(inquiry=inquiry).count(), 2)

        detail_response = self.client.get(reverse("product_detail", args=[self.product.id]))
        self.assertContains(detail_response, "seller-wechat")

        follow_up_response = self.client.post(
            reverse("send_inquiry_message", args=[inquiry.id]),
            {"content": "Could you also bring the charger?"},
            follow=True,
        )
        self.assertEqual(follow_up_response.status_code, 200)
        self.assertTrue(
            InquiryMessage.objects.filter(inquiry=inquiry, sender=self.buyer, content="Could you also bring the charger?").exists()
        )

        self.client.logout()
        self.login_seller()
        seller_chat_response = self.client.get(reverse("inquiry_chat", args=[inquiry.id]))
        self.assertContains(seller_chat_response, "Can we meet tomorrow afternoon?")
        self.assertContains(seller_chat_response, "Could you also bring the charger?")
        reply_response = self.client.post(
            reverse("send_inquiry_message", args=[inquiry.id]),
            {"content": "Sure, I will bring all accessories."},
            follow=True,
        )
        self.assertEqual(reply_response.status_code, 200)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, Inquiry.STATUS_REPLIED)

    def test_inquiry_rejects_blank_message(self):
        self.login_buyer()
        response = self.client.post(
            reverse("create_inquiry", args=[self.product.id]),
            {"message": "   "},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Inquiry.objects.filter(buyer=self.buyer, product=self.product).exists())

    def test_inquiry_unread_reminder_and_read_reset(self):
        inquiry = Inquiry.objects.create(
            product=self.product,
            buyer=self.buyer,
            seller=self.seller,
            message="Is this still available?",
        )
        InquiryParticipant.objects.create(inquiry=inquiry, user=self.buyer)
        InquiryParticipant.objects.create(inquiry=inquiry, user=self.seller)

        self.login_buyer()
        self.client.get(reverse("inquiry_chat", args=[inquiry.id]))
        self.client.post(
            reverse("send_inquiry_message", args=[inquiry.id]),
            {"content": "I can trade this evening."},
            follow=True,
        )
        self.client.logout()

        self.login_seller()
        inquiries_page = self.client.get(reverse("my_inquiries"))
        self.assertContains(inquiries_page, "新消息")

        navbar_page = self.client.get(reverse("home"))
        self.assertContains(navbar_page, "我的咨询")
        self.assertContains(navbar_page, "1")

        self.client.get(reverse("inquiry_chat", args=[inquiry.id]))
        inquiries_page_after_read = self.client.get(reverse("my_inquiries"))
        self.assertNotContains(inquiries_page_after_read, "新消息")

    def test_friendship_presence_and_hidden_mode(self):
        self.login_buyer()
        request_response = self.client.post(
            reverse("send_friend_request"),
            {"public_user_id": self.seller.profile.public_user_id},
            follow=True,
        )
        self.assertEqual(request_response.status_code, 200)
        friendship = Friendship.objects.get(requester=self.buyer, addressee=self.seller)
        self.assertEqual(friendship.status, Friendship.STATUS_PENDING)

        self.client.logout()
        self.login_seller()
        accept_response = self.client.post(reverse("accept_friend_request", args=[friendship.id]), follow=True)
        self.assertEqual(accept_response.status_code, 200)
        friendship.refresh_from_db()
        self.assertEqual(friendship.status, Friendship.STATUS_ACCEPTED)

        hidden_response = self.client.post(reverse("toggle_hidden_mode"), {"is_hidden": "on"}, follow=True)
        self.assertEqual(hidden_response.status_code, 200)
        self.seller.profile.refresh_from_db()
        self.assertTrue(self.seller.profile.is_hidden)

        friends_page = self.client.get(reverse("friends"))
        self.assertContains(friends_page, "隐身中")

        self.client.logout()
        self.login_buyer()
        buyer_friends_page = self.client.get(reverse("friends"))
        self.assertContains(buyer_friends_page, self.seller.username)
        self.assertContains(buyer_friends_page, "离线")

    def test_remove_friendship(self):
        friendship = Friendship.objects.create(
            requester=self.buyer,
            addressee=self.seller,
            status=Friendship.STATUS_ACCEPTED,
        )
        self.login_buyer()
        response = self.client.post(reverse("remove_friend", args=[friendship.id]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Friendship.objects.filter(id=friendship.id).exists())

    def test_friend_request_requires_public_user_id(self):
        self.login_buyer()
        response = self.client.post(
            reverse("send_friend_request"),
            {"public_user_id": 999999998},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Friendship.objects.filter(requester=self.buyer).exists())

        response = self.client.post(
            reverse("send_friend_request"),
            {"public_user_id": self.buyer.profile.public_user_id},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Friendship.objects.filter(requester=self.buyer, addressee=self.buyer).exists())

    def test_trade_order_flow_cancel_and_completion(self):
        self.login_buyer()
        create_response = self.client.post(
            reverse("create_trade_order", args=[self.product.id]),
            {"note": "I can pick it up after class."},
            follow=True,
        )
        self.assertEqual(create_response.status_code, 200)
        order = TradeOrder.objects.get(product=self.product, buyer=self.buyer)
        self.assertEqual(order.status, TradeOrder.STATUS_PENDING)

        duplicate_response = self.client.post(
            reverse("create_trade_order", args=[self.product.id]),
            {"note": "Another request"},
            follow=True,
        )
        self.assertEqual(duplicate_response.status_code, 200)
        self.assertEqual(TradeOrder.objects.filter(product=self.product, buyer=self.buyer).count(), 1)

        parallel_product = Product.objects.create(
            title="Campus Printer",
            description="Good for dorm use.",
            category=self.category,
            price="260.00",
            condition="85% new",
            trade_location="Teaching Building",
            seller=self.other_user,
            status=Product.STATUS_ON_SALE,
        )
        other_product_response = self.client.post(
            reverse("create_trade_order", args=[parallel_product.id]),
            {"note": "I also want this printer."},
            follow=True,
        )
        self.assertEqual(other_product_response.status_code, 200)
        self.assertTrue(
            TradeOrder.objects.filter(product=parallel_product, buyer=self.buyer, status=TradeOrder.STATUS_PENDING).exists()
        )

        self.client.logout()
        self.login_seller()
        confirm_response = self.client.post(reverse("confirm_trade_order", args=[order.id]), follow=True)
        self.assertEqual(confirm_response.status_code, 200)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, TradeOrder.STATUS_CONFIRMED)
        self.assertEqual(self.product.status, Product.STATUS_RESERVED)

        complete_response = self.client.post(reverse("complete_trade_order", args=[order.id]), follow=True)
        self.assertEqual(complete_response.status_code, 200)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, TradeOrder.STATUS_COMPLETED)
        self.assertEqual(self.product.status, Product.STATUS_SOLD)

    def test_trade_permission_rules(self):
        self.login_seller()
        own_trade_response = self.client.post(
            reverse("create_trade_order", args=[self.product.id]),
            {"note": "Self trade"},
            follow=True,
        )
        self.assertEqual(own_trade_response.status_code, 200)
        self.assertFalse(TradeOrder.objects.filter(product=self.product, buyer=self.seller).exists())

        self.client.logout()
        self.login_buyer()
        self.client.post(
            reverse("create_trade_order", args=[self.product.id]),
            {"note": "Need this laptop."},
            follow=True,
        )
        order = TradeOrder.objects.get(product=self.product, buyer=self.buyer)
        forbidden_response = self.client.post(reverse("confirm_trade_order", args=[order.id]))
        self.assertEqual(forbidden_response.status_code, 403)

    def test_seller_can_reject_trade_request(self):
        self.login_buyer()
        self.client.post(
            reverse("create_trade_order", args=[self.product.id]),
            {"note": "Could we meet tonight?"},
            follow=True,
        )
        order = TradeOrder.objects.get(product=self.product, buyer=self.buyer)

        self.client.logout()
        self.login_seller()
        response = self.client.post(reverse("reject_trade_order", args=[order.id]), follow=True)
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, TradeOrder.STATUS_CANCELLED)
        self.assertEqual(self.product.status, Product.STATUS_ON_SALE)

    def test_seller_can_toggle_product_listing(self):
        self.login_seller()
        response = self.client.post(reverse("toggle_product_listing", args=[self.product.id]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.STATUS_OFFLINE)

        response = self.client.post(reverse("toggle_product_listing", args=[self.product.id]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.STATUS_ON_SALE)

    def test_admin_pages_are_available_for_superuser(self):
        admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="Admin12345!",
        )
        self.client.force_login(admin_user)

        admin_urls = [
            reverse("admin:index"),
            reverse("admin:market_userprofile_changelist"),
            reverse("admin:market_category_changelist"),
            reverse("admin:market_product_changelist"),
            reverse("admin:market_favorite_changelist"),
            reverse("admin:market_inquiry_changelist"),
            reverse("admin:market_tradeorder_changelist"),
        ]
        for url in admin_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
