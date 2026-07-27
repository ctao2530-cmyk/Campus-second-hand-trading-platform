from decimal import Decimal
from django.db import migrations, models


def refresh_demo_products(apps, schema_editor):
    Category = apps.get_model("market", "Category")
    Product = apps.get_model("market", "Product")

    category_map = {category.name: category for category in Category.objects.all()}

    demo_products = {
        "1": {
            "title": "高等数学教材一套",
            "description": "上课和期末复习都够用，书页整洁，适合大一同学接手。",
            "price": Decimal("18.00"),
            "original_price": Decimal("86.00"),
            "condition": "7成新",
            "trade_location": "西区宿舍楼下",
            "status": "on_sale",
            "category": "教材资料",
        },
        "Stage7 Bike": {
            "title": "九成新山地自行车",
            "description": "车况稳定，适合校园代步，刹车和变速都正常。",
            "price": Decimal("300.00"),
            "original_price": Decimal("1299.00"),
            "condition": "8成新",
            "trade_location": "南苑宿舍楼下",
            "status": "on_sale",
            "category": "运动用品",
        },
        "Stage7 Laptop": {
            "title": "联想轻薄笔记本",
            "description": "可流畅处理文档、网课和日常学习，电池状态良好。",
            "price": Decimal("520.00"),
            "original_price": Decimal("4299.00"),
            "condition": "9成新",
            "trade_location": "图书馆南门",
            "status": "sold",
            "category": "数码产品",
        },
        "Inquiry Empty 331fe6": {
            "title": "考研数学复习资料",
            "description": "包含高数、线代和概率论笔记，适合备考冲刺。",
            "price": Decimal("45.00"),
            "original_price": Decimal("168.00"),
            "condition": "9成新",
            "trade_location": "教学楼 A 座大厅",
            "status": "on_sale",
            "category": "教材资料",
        },
        "Favorite Test 41c53a": {
            "title": "米家护眼台灯",
            "description": "亮度均匀，宿舍学习很实用，灯罩无明显划痕。",
            "price": Decimal("35.00"),
            "original_price": Decimal("99.00"),
            "condition": "95成新",
            "trade_location": "一食堂门口",
            "status": "on_sale",
            "category": "生活用品",
        },
        "5deb56 Graphic Tablet": {
            "title": "Wacom 数位板",
            "description": "适合绘画、记笔记和网课批注，压感正常。",
            "price": Decimal("199.00"),
            "original_price": Decimal("599.00"),
            "condition": "95成新",
            "trade_location": "北门快递点",
            "status": "sold",
            "category": "数码产品",
        },
        "5deb56 Physics Notes": {
            "title": "大学物理期末笔记",
            "description": "整理清晰，重点题型和公式都有标注。",
            "price": Decimal("25.00"),
            "original_price": Decimal("75.00"),
            "condition": "8成新",
            "trade_location": "图书馆一楼",
            "status": "reserved",
            "category": "教材资料",
        },
        "5deb56 Gaming Mouse": {
            "title": "罗技静音鼠标",
            "description": "按键安静，适合宿舍和图书馆使用，连接稳定。",
            "price": Decimal("99.00"),
            "original_price": Decimal("199.00"),
            "condition": "9成新",
            "trade_location": "东区宿舍",
            "status": "on_sale",
            "category": "数码产品",
        },
        "Demo Headphones": {
            "title": "索尼头戴耳机",
            "description": "音质清晰，适合自习、通勤和宿舍追剧使用。",
            "price": Decimal("129.00"),
            "original_price": Decimal("459.00"),
            "condition": "9成新",
            "trade_location": "主图书馆门口",
            "status": "on_sale",
            "category": "数码产品",
        },
    }

    for original_title, payload in demo_products.items():
        product = Product.objects.filter(title=original_title).first()
        if not product:
            continue
        product.title = payload["title"]
        product.description = payload["description"]
        product.price = payload["price"]
        product.original_price = payload["original_price"]
        product.condition = payload["condition"]
        product.trade_location = payload["trade_location"]
        product.status = payload["status"]
        product.category = category_map.get(payload["category"], product.category)
        product.save()


class Migration(migrations.Migration):

    dependencies = [
        ('market', '0008_userprofile_public_user_id'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='original_price',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True),
        ),
        migrations.RunPython(refresh_demo_products, migrations.RunPython.noop),
    ]
