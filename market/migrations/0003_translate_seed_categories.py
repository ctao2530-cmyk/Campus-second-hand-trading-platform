from django.db import migrations


CATEGORY_MAPPING = {
    "Digital": ("数码产品", "手机、电脑、键盘、耳机等数码电子产品。", 1),
    "Books": ("教材资料", "教材、笔记、考试复习资料和参考书。", 2),
    "Daily Use": ("生活用品", "日常用品、台灯、收纳和实用小物。", 3),
    "Fashion": ("服饰鞋包", "衣服、鞋子、包袋和配饰。", 4),
    "Sports": ("运动用品", "健身器材、球拍、球类和户外用品。", 5),
    "Dorm": ("宿舍用品", "宿舍电器、床品和小型家具。", 6),
    "Other": ("其他", "其他适合校园内交易的物品。", 7),
}


def forwards(apps, schema_editor):
    Category = apps.get_model("market", "Category")
    for old_name, (new_name, description, sort_order) in CATEGORY_MAPPING.items():
        category = Category.objects.filter(name=old_name).first()
        if category:
            category.name = new_name
            category.description = description
            category.sort_order = sort_order
            category.save(update_fields=["name", "description", "sort_order"])


def backwards(apps, schema_editor):
    Category = apps.get_model("market", "Category")
    for old_name, (new_name, _, sort_order) in CATEGORY_MAPPING.items():
        category = Category.objects.filter(name=new_name).first()
        if category:
            category.name = old_name
            category.sort_order = sort_order
            category.save(update_fields=["name", "sort_order"])


class Migration(migrations.Migration):
    dependencies = [
        ("market", "0002_seed_categories"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
