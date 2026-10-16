# دليل النشر والتشغيل واستعادة الكوارث — Ain Motabaq Deployment & Recovery Guide

**المنصة**: Frappe Framework v16 / ERPNext v16  
**الموقع**: `ysmo`  
**التطبيق**: `ain_motabaq`  
**التاريخ**: 2026-10-16  

---

## 1. قائمة التحقق قبل النشر (Pre-Deployment Checklist)

- [x] أخذ نسخة احتياطية كاملة للموقع مع الملفات (`bench --site ysmo backup --with-files`).
- [x] التحقق من سلامة وجود النسخ الاحتياطية في المسار المخصص وحجمها.
- [x] فحص التوافق مع التطبيقات الأخرى المثبتة وعدم تداخل الحقول.
- [x] التأكد من عزل صلاحيات Desk لمستخدمي تطبيق الموبايل (`desk_access = 0`).
- [x] تفعيل قيود رفع الملفات والحجم الأقصى في `Ain Motabaq Settings`.
- [x] اجتياز جميع الاختبارات الآلية (17/17 بنجاح).

---

## 2. أدلة النسخ الاحتياطي الفعلي (Backup Evidence)

تم إجراء النسخ الاحتياطي بنجاح وحفظ الملفات في المسار التالي:
* **مجلد النسخ**: `/home/frappe/frappe-bench/sites/ysmo/private/backups/`
* **ملف قاعدة البيانات**: `20261016_035024-ysmo-database.sql.gz` (الحجم: 3.7 MB)
* **ملف إعدادات الموقع**: `20261016_035024-ysmo-site_config_backup.json` (الحجم: 710 B)
* **ملف الملفات العامة**: `20261016_035024-ysmo-files.tar` (الحجم: 5.7 MB)
* **ملف الملفات الخاصة**: `20261016_035024-ysmo-private-files.tar` (الحجم: 396 MB)

---

## 3. خطوات النشر على بيئة جديدة أو بيئة تجريبية (Staging Deployment Steps)

```bash
# 1. الانتقال إلى مجلد البنش
cd /home/frappe/frappe-bench

# 2. تثبيت التطبيق بنمط Editable في بيئة بايثون
./env/bin/pip install -e ./apps/ain_motabaq

# 3. تثبيت التطبيق على الموقع المستهدف
bench --site ysmo install-app ain_motabaq

# 4. تنفيذ الترحيل وقواعد البيانات
bench --site ysmo migrate

# 5. تشغيل الاختبارات الآلية للتأكد من الجاهزية
bench --site ysmo run-tests --app ain_motabaq

# 6. إعادة تشغيل السيرفرات والخدمات (عند الإذن الرسمي)
# bench restart
```

---

## 4. خطة التراجع واستعادة الكوارث (Rollback & Disaster Recovery)

في حال حدوث أي طارئ أو الرغبة في التراجع إلى الحالة السابقة تماماً:

### أ. استعادة قاعدة البيانات السابقة:
```bash
cd /home/frappe/frappe-bench
bench --site ysmo restore /home/frappe/frappe-bench/sites/ysmo/private/backups/20261016_035024-ysmo-database.sql.gz \
  --with-public-files /home/frappe/frappe-bench/sites/ysmo/private/backups/20261016_035024-ysmo-files.tar \
  --with-private-files /home/frappe/frappe-bench/sites/ysmo/private/backups/20261016_035024-ysmo-private-files.tar
```

### ب. إلغاء تثبيت التطبيق إذا لزم الأمر:
```bash
bench --site ysmo uninstall-app ain_motabaq
```
