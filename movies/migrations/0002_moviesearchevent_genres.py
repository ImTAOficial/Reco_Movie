from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('movies', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='moviesearchevent',
            name='genres',
            field=models.JSONField(blank=True, default=list),
        ),
    ]
