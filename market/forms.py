import os

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from .models import Inquiry, InquiryMessage, Product, TradeOrder, UserProfile


ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024


class StyledFormMixin:
    def _apply_common_styles(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.FileInput):
                widget.attrs["class"] = "form-control"
            elif isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"
            else:
                widget.attrs["class"] = "form-control"

    @staticmethod
    def _strip_required_text(value, field_name):
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValidationError(f"{field_name}不能为空。")
        return cleaned


class RegisterForm(StyledFormMixin, UserCreationForm):
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "用户名"
        self.fields["email"].label = "邮箱"
        self.fields["password1"].label = "密码"
        self.fields["password2"].label = "确认密码"
        self.fields["username"].help_text = "用户名不能超过 150 个字符。"
        self.fields["email"].help_text = "选填，用于后续通知。"
        self.fields["password1"].help_text = "请使用包含字母和数字的较强密码。"
        self.fields["password2"].help_text = "请再次输入相同密码以确认。"
        self._apply_common_styles()


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="用户名")
    password = forms.CharField(label="密码", widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs["placeholder"] = "请输入用户名"
        self.fields["password"].widget.attrs["placeholder"] = "请输入密码"
        self._apply_common_styles()


class ProfileForm(StyledFormMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=False, label="昵称")
    email = forms.EmailField(required=False, label="邮箱")

    class Meta:
        model = UserProfile
        fields = ("contact_info", "campus", "avatar", "bio")
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4}),
        }
        labels = {
            "contact_info": "手机号或微信号",
            "campus": "学校 / 校区",
            "avatar": "头像",
            "bio": "个人简介",
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        self.fields["first_name"].initial = self.user.first_name
        self.fields["email"].initial = self.user.email
        self._apply_common_styles()

    def clean_contact_info(self):
        return (self.cleaned_data.get("contact_info") or "").strip()

    def clean_campus(self):
        campus = (self.cleaned_data.get("campus") or "").strip()
        if len(campus) > 120:
            raise ValidationError("学校 / 校区信息不能超过 120 个字符。")
        return campus

    def clean_bio(self):
        return (self.cleaned_data.get("bio") or "").strip()

    def save(self, commit=True):
        profile = super().save(commit=False)
        self.user.first_name = (self.cleaned_data["first_name"] or "").strip()
        self.user.email = self.cleaned_data["email"]
        if commit:
            self.user.save()
            profile.save()
        return profile


class ProductForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = (
            "title",
            "description",
            "category",
            "price",
            "original_price",
            "condition",
            "trade_location",
            "image",
            "status",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
        }
        labels = {
            "title": "商品标题",
            "description": "商品描述",
            "category": "商品分类",
            "price": "商品价格",
            "original_price": "原价（可选）",
            "condition": "成色说明",
            "trade_location": "交易地点",
            "image": "商品图片",
            "status": "商品状态",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].empty_label = "请选择分类"
        self.fields["description"].help_text = "请清楚描述商品成色、配件情况和交易方式。"
        self.fields["original_price"].help_text = "选填，便于展示折扣力度。"
        self.fields["condition"].help_text = "例如：9 成新、几乎全新、正常使用痕迹。"
        self._apply_common_styles()

    def clean_title(self):
        title = self._strip_required_text(self.cleaned_data.get("title"), "商品标题")
        if len(title) > 120:
            raise ValidationError("商品标题不能超过 120 个字符。")
        return title

    def clean_description(self):
        description = self._strip_required_text(self.cleaned_data.get("description"), "商品描述")
        if len(description) < 6:
            raise ValidationError("商品描述至少填写 6 个字符。")
        return description

    def clean_condition(self):
        condition = self._strip_required_text(self.cleaned_data.get("condition"), "成色说明")
        if len(condition) > 50:
            raise ValidationError("成色说明不能超过 50 个字符。")
        return condition

    def clean_trade_location(self):
        trade_location = self._strip_required_text(self.cleaned_data.get("trade_location"), "交易地点")
        if len(trade_location) > 120:
            raise ValidationError("交易地点不能超过 120 个字符。")
        return trade_location

    def clean_price(self):
        price = self.cleaned_data.get("price")
        if price is None or price <= 0:
            raise ValidationError("商品价格必须大于 0。")
        return price

    def clean_original_price(self):
        original_price = self.cleaned_data.get("original_price")
        if original_price is not None and original_price <= 0:
            raise ValidationError("原价必须大于 0。")
        return original_price

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if not image:
            return image
        ext = os.path.splitext(image.name)[1].lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise ValidationError("仅支持 jpg、jpeg、png、webp、gif 格式的图片。")
        if getattr(image, "size", 0) > MAX_IMAGE_SIZE:
            raise ValidationError("图片大小不能超过 5MB。")
        content_type = getattr(image, "content_type", "")
        if content_type and not content_type.startswith("image/"):
            raise ValidationError("上传文件必须为图片。")
        return image


class InquiryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ("message",)
        widgets = {
            "message": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "可咨询成色、配件、见面时间或交易细节。",
                }
            ),
        }
        labels = {
            "message": "咨询内容",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_common_styles()

    def clean_message(self):
        message = self._strip_required_text(self.cleaned_data.get("message"), "咨询内容")
        if len(message) > 500:
            raise ValidationError("咨询内容不能超过 500 个字符。")
        return message


class TradeOrderForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = TradeOrder
        fields = ("note",)
        widgets = {
            "note": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "填写你希望的见面时间、交易安排或其他备注。",
                }
            ),
        }
        labels = {
            "note": "交易备注",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_common_styles()

    def clean_note(self):
        note = (self.cleaned_data.get("note") or "").strip()
        if note and len(note) > 500:
            raise ValidationError("交易备注不能超过 500 个字符。")
        return note


class InquiryMessageForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = InquiryMessage
        fields = ("content",)
        widgets = {
            "content": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "输入你想和对方沟通的内容，例如见面时间、配件情况或交易细节。",
                }
            ),
        }
        labels = {
            "content": "私信内容",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_common_styles()

    def clean_content(self):
        content = self._strip_required_text(self.cleaned_data.get("content"), "私信内容")
        if len(content) > 1000:
            raise ValidationError("私信内容不能超过 1000 个字符。")
        return content


class FriendRequestForm(StyledFormMixin, forms.Form):
    public_user_id = forms.IntegerField(
        min_value=100000,
        label="好友用户 ID",
        help_text="请输入对方的数字用户 ID。",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["public_user_id"].widget.attrs["placeholder"] = "例如 102345"
        self._apply_common_styles()


class HiddenModeForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ("is_hidden",)
        widgets = {
            "is_hidden": forms.CheckboxInput(),
        }
        labels = {
            "is_hidden": "开启隐身模式",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_common_styles()
