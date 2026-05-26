import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='MovieSearchEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('query', models.CharField(max_length=180)),
                ('normalized_query', models.CharField(db_index=True, max_length=180)),
                ('results_count', models.PositiveIntegerField(default=0)),
                ('source', models.CharField(default='tmdb', max_length=30)),
                ('created_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='movie_search_events', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created_at'],
                'indexes': [
                    models.Index(fields=['normalized_query', '-created_at'], name='movies_movi_normali_71a17f_idx'),
                    models.Index(fields=['-created_at'], name='movies_movi_created_5ed6b3_idx'),
                ],
            },
        ),
    ]

