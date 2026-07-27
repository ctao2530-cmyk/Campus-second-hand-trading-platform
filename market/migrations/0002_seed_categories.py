from django.db import migrations


DEFAULT_CATEGORIES = [
    ("Digital", "Phones, laptops, keyboards, headphones and other electronics.", 1),
    ("Books", "Textbooks, notes, exam prep materials and references.", 2),
    ("Daily Use", "Daily essentials, lamps, storage and practical items.", 3),
    ("Fashion", "Clothes, shoes, bags and accessories.", 4),
    ("Sports", "Fitness gear, rackets, balls and outdoor equipment.", 5),
    ("Dorm", "Dormitory appliances, bedding and compact furniture.", 6),
    ("Other", "Anything else suitable for campus trading.", 7),
]


def seed_categories(apps, schema_editor):
    Category = apps.get_model("market", "Category")
    for name, description, sort_order in DEFAULT_CATEGORIES:
        Category.objects.update_or_create(
            name=name,
            defaults={"description": description, "sort_order": sort_order},
        )


def unseed_categories(apps, schema_editor):
    Category = apps.get_model("market", "Category")
    names = [item[0] for item in DEFAULT_CATEGORIES]
    Category.objects.filter(name__in=names).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("market", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_categories, unseed_categories),
    ]
