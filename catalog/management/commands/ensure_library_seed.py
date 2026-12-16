import json
import os
import re
from pathlib import Path
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from catalog.models import Book, Category, Quiz, User


class Command(BaseCommand):
    help = 'Seed initial library books, medical catalog, categories, quizzes, and default admin.'

    def _ensure_medical_catalog(self):
        med_path = Path(__file__).resolve().parents[2] / 'data' / 'medical_books_seed.json'
        if not med_path.exists():
            return

        med_cat, _ = Category.objects.get_or_create(name='Tibbiyot va anatomiya')
        tabiiy_cat, _ = Category.objects.get_or_create(name='Tabiiy fanlar')
        cat_map = {
            'Tibbiyot va anatomiya': med_cat,
            'Tabiiy fanlar': tabiiy_cat,
        }

        items = json.loads(med_path.read_text(encoding='utf-8'))
        added = 0
        for idx, item in enumerate(items):
            target_cat = cat_map.get(item.get('category'), med_cat)
            existing = Book.objects.filter(title__iexact=item['title']).first()
            if existing:
                changed = False
                if existing.category_id != target_cat.id:
                    existing.category = target_cat
                    changed = True
                if not existing.featured:
                    existing.featured = True
                    changed = True
                if item.get('cover') and not existing.cover:
                    existing.cover.name = item['cover']
                    changed = True
                if changed:
                    existing.save()
                continue

            book = Book(
                title=item['title'],
                author=item['author'],
                subject=item['subject'],
                category=target_cat,
                description=item.get('description', ''),
                language='O‘zbek',
                external_url=item['external_url'],
                approved=True,
                featured=True,
                view_count=max(240, 620 - idx * 24),
                download_count=max(110, 310 - idx * 12),
            )
            if item.get('cover'):
                book.cover.name = item['cover']
            book.save()
            added += 1

        # Bosh sahifada tibbiyot kitoblari birinchi chiqishi uchun badiiy/umumiy kitoblardan featured belgisini tushiramiz
        Book.objects.exclude(category__in=[med_cat, tabiiy_cat]).filter(featured=True).update(featured=False)

        # Bazadagi muqovasiz yoki "Ziyouz Kutubxonasi" muallifli kitoblarni avtomatik to'g'rilash
        covers_dir = Path(settings.MEDIA_ROOT) / 'covers'
        z_path = Path(__file__).resolve().parents[2] / 'data' / 'ziyouz_books.json'
        z_by_title = {}
        if z_path.exists():
            try:
                for it in json.loads(z_path.read_text(encoding='utf-8')):
                    t_l = (it.get('title') or '').lower().strip()
                    if t_l and t_l not in z_by_title:
                        z_by_title[t_l] = it
            except Exception:
                pass

        for b in Book.objects.all():
            changed = False
            if b.author == 'Ziyouz Kutubxonasi':
                m = re.search(r'\s*\(([^()]{3,65})\)\s*$', b.title or '')
                if m:
                    inside = re.sub(r',?\s*\b(19|20)\d{2}\b', '', m.group(1)).strip(' ,.-')
                    inside = re.sub(r'([A-Za-zА-Яа-яЎҚҒҲўқғҳ‘\']\.)([A-Za-zА-Яа-яЎҚҒҲўқғҳ])', r'\1 \2', inside)
                    new_t = b.title[:m.start()].strip(' -–—')
                    if len(new_t) >= 3 and len(inside) >= 3:
                        b.title = new_t
                        b.author = inside
                        changed = True
            if not b.cover:
                zid = None
                m_dl = re.search(r'[?&]download=(\d+)', b.external_url or '')
                if m_dl:
                    zid = m_dl.group(1)
                else:
                    it = z_by_title.get((b.title or '').lower().strip())
                    if it:
                        zid = str(it.get('id', ''))
                if zid:
                    safe_id = ''.join(c for c in zid if c.isalnum())[:24]
                    if (covers_dir / f'z_{safe_id}.jpg').exists():
                        b.cover.name = f'covers/z_{safe_id}.jpg'
                        changed = True
            if changed:
                b.save()

        if added:
            self.stdout.write(f'Added {added} verified medical textbooks to catalog.')

    def handle(self, *args, **options):
        seed_path = Path(__file__).resolve().parents[2] / 'data' / 'initial_library_seed.json'

        if Category.objects.count() == 0 and Book.objects.count() == 0 and Quiz.objects.count() == 0:
            if seed_path.exists():
                self.stdout.write(f'Loading seed data from {seed_path.name}...')
                call_command('loaddata', str(seed_path), verbosity=1)
        else:
            self.stdout.write('Library database already has records; skipping seed loaddata.')

        self._ensure_medical_catalog()

        if User.objects.count() == 0:
            pwd = os.getenv('DJANGO_ADMIN_PASSWORD', '').strip() or 'UrDTI2026!'
            User.objects.create_superuser(
                username='admin',
                password=pwd,
                first_name='Boshqaruvchi',
                role='librarian',
            )
            self.stdout.write('Created initial admin account (@admin).')
