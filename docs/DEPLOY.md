# نشر Collex HR على خادم سحابي

يعمل النظام كله على خادم واحد (VPS) داخل Docker، ويصل إليه الويب وتطبيق الهاتف من أي مكان عبر نطاقك على Cloudflare.
لا يُفتح أي منفذ على الخادم للعامة: نفق Cloudflare (Cloudflare Tunnel) يحمل الاتصال، ويتولى شهادة HTTPS.

```
الهاتف / المتصفح ──HTTPS──▶ Cloudflare ──نفق──▶ الخادم
                                              ├─ app.<النطاق>  → web (Next.js)
                                              └─ api.<النطاق>  → proxy (nginx) → api (Django)
                                                                  db (PostgreSQL) · redis · worker · beat (Celery)
```

## ١. الخادم

- Ubuntu 24.04، معالجان وذاكرة ٤ جيجابايت على الأقل (مثل Hetzner CX22 أو DigitalOcean).
- ثبّت Docker:
  ```sh
  curl -fsSL https://get.docker.com | sh
  ```
- اقصر جدار الحماية على SSH وحده (لا حاجة إلى 80 أو 443 بفضل النفق):
  ```sh
  ufw allow OpenSSH && ufw enable
  ```

## ٢. النفق على Cloudflare

1. Zero Trust ← Networks ← Tunnels ← Create a tunnel ← Cloudflared، وسمِّه `collex-hr`.
2. اختر Docker وانسخ الرمز (token) فقط.
3. في Public Hostnames أضف:
   | Hostname | Service |
   |---|---|
   | `app.<النطاق>` | `http://web:3000` |
   | `api.<النطاق>` | `http://proxy:80` |
4. ينشئ Cloudflare سجلات DNS تلقائيًا.

## ٣. التشغيل

```sh
git clone <المستودع> /opt/collex-hr     # أو انسخ المجلد بـ scp
cd /opt/collex-hr/deploy
cp .env.example .env && nano .env        # النطاقات، المفتاح السري، كلمة مرور قاعدة البيانات، رمز النفق
docker compose up -d --build
docker compose exec api python manage.py createsuperuser
```

تُنشأ الجداول والبيانات الأساسية (الأدوار، الصلاحيات، الدرجات الوظيفية) تلقائيًا عند أول تشغيل.

## ٤. نقل البيانات الحالية (اختياري)

على الجهاز الحالي:
```sh
python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e admin.logentry -e sessions -e django_celery_results -e django_celery_beat --indent 1 -o data.json
```
ثم انقل `data.json` ومجلد `media` إلى الخادم، وعلى الخادم:
```sh
docker compose cp data.json api:/app/data.json
docker compose exec api python manage.py flush --no-input
docker compose exec api python manage.py loaddata /app/data.json
docker compose cp ./media/. api:/app/media/
```
`flush` يمسح ما أنشأه التشغيل الأول فقط (قاعدة الخادم الجديدة)، ثم تحل محله بياناتك كما هي.

## ٥. تطبيق الهاتف

- العنوان الافتراضي في التطبيق: `https://api.<النطاق>`، ويمكن تغييره من شاشة «الخادم» لشركة لها خادمها الخاص.
- يعمل التطبيق عبر الإنترنت من أي شبكة (Wi-Fi أو بيانات الهاتف).

## ٦. التشغيل اليومي

| المهمة | الأمر |
|---|---|
| التحديث بعد تعديل الكود | `git pull && docker compose up -d --build` |
| السجلات | `docker compose logs -f api` |
| نسخة احتياطية يومية | أضف `backup.sh` إلى cron (التعليمات داخل الملف) |
| استرجاع قاعدة البيانات | `docker compose exec -T db pg_restore -U <user> -d <db> --clean < db-….dump` |

## ملاحظات

- **جهاز البصمة:** الخادم السحابي لا يرى الشبكة الداخلية للشركة، فلا يصل إلى جهاز البصمة مباشرة. البصمة من التطبيق (الموقع وشبكة Wi-Fi) تعمل بلا تغيير.
- **الملفات المرفوعة** (المستندات والصور) تُخدم من `/media/` لمن يعرف الرابط الكامل؛ يُستحسن حمايتها بصلاحيات قبل استخدام بيانات عملاء حقيقية.
- **نسخة العرض:** للعرض على العملاء استخدم خادمًا أو نطاقًا منفصلًا ببيانات وهمية، ولا تعرض بيانات موظفين حقيقيين.
